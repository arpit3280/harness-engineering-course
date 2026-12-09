"""The harness: the loop, and everything wired around it.

Read `_run` first. It is the whole agent: ask the model, run the tools it asks
for, show it the results, repeat until it answers. Every other method is one
of the things a harness adds around that cycle.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import memory
from .config import HarnessConfig
from .context import compact, messages_tokens
from .failures import LoopGuard
from .hooks import Hooks
from .llm import ModelError, ModelReply, ToolCall
from .permissions import KillSwitch, permission_hook
from .prompt import build_system_prompt
from .registry import ToolError
from .retrieval import KnowledgeBase
from .retry import with_retry
from .sandbox import Workspace
from .schema import validate
from .session import Session
from .store import Store
from .tools import ToolContext, registry
from .verifiers import Finding, feedback_message, parse_reply, review, run_verifiers

ORDER_ID = re.compile(r"\bTA-\d{4}\b")

KB_DIR = Path(__file__).resolve().parent.parent / "kb"
MAX_RESULT_CHARS = 3000

HANDOVER_TEXT = ("I am sorry, I could not complete this for you just now. I have passed your conversation to a "
                 "human colleague, who will reply within 1 business day. You will not need to repeat yourself.")
UNAVAILABLE_TEXT = ("Our assistant is temporarily unavailable. Please try again in a little while, "
                    "or write to support@tarangaudio.example.")


class Halt(Exception):
    """Raised inside the loop when the harness, not the model, decides the turn is over."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class Reply:
    text: str
    status: str = "unknown"
    citations: list[str] = field(default_factory=list)
    steps: int = 0
    halted: str | None = None                      # why the harness stopped the turn, if it did
    warnings: list[Finding] = field(default_factory=list)


class Harness:
    def __init__(self, model, store: Store | None = None, config: HarnessConfig | None = None,
                 workdir: str | Path = ".sahayak", approver=None, tracer=None, reviewer_model=None,
                 kb_dir: str | Path = KB_DIR):
        self.model = model
        self.store = store or Store()
        self.config = config or HarnessConfig()
        self.workspace = Workspace(workdir)
        self.kb = KnowledgeBase(kb_dir)
        self.memory = memory.CustomerMemory(self.workspace.resolve("memory"))
        self.kill_switch = KillSwitch(self.workspace.root / "STOP")
        self.reviewer_model = reviewer_model or model
        self.hooks = Hooks()
        if self.config.gates:
            self.hooks.on("before_tool", permission_hook(approver))
        if tracer:
            tracer.attach(self.hooks)
        if self.config.prefetch:
            self.hooks.on("turn_start", self._prefetch)

    # ---- sessions -----------------------------------------------------------------

    def start_session(self, customer_id: str, session_id: str | None = None) -> Session:
        if self.store.customer(customer_id) is None:
            raise ValueError(f"unknown customer {customer_id}")
        return Session(id=session_id or f"S-{uuid.uuid4().hex[:8]}", customer_id=customer_id)

    def end_session(self, session: Session) -> None:
        """Close the conversation and leave one line behind for next time."""
        if self.config.memory and session.messages:
            self.memory.append(session.customer_id, self.store.today.isoformat(), memory.session_digest(session))
        if session.status == "open":
            session.status = "closed"

    def system_prompt(self, session: Session) -> str:
        return build_system_prompt(
            self.config.prompt, self.config.visible_tools(),
            today=self.store.today.isoformat(), weekday=self.store.today.strftime("%A"),
            customer=self.store.customer(session.customer_id),
            memory=self.memory.load(session.customer_id) if self.config.memory else "",
            notes=session.notes, summary=session.summary)

    # ---- one customer turn -------------------------------------------------------------

    def handle(self, session: Session, text: str) -> Reply:
        session.turn += 1
        session.messages.append({"role": "user", "content": text})
        self.hooks.emit("turn_start", session=session, text=text)
        self._checkpoint(session)      # the customer's message is on disk before any work starts
        return self._run(session)

    def _prefetch(self, session: Session, text: str) -> None:
        """Look up every order the customer names, before the model is asked anything.

        The lookup is certain to be needed and code can see that, so code does it. The model then
        starts the turn with the facts in front of it instead of being trusted to go and get them.
        """
        named = dict.fromkeys(ORDER_ID.findall(text))
        already = {c["args"].get("order_id") for c in session.tool_log if c["name"] == "lookup_order" and c["ok"]}
        for n, order_id in enumerate([o for o in named if o not in already][:3]):
            call = ToolCall(id=f"prefetch_{session.turn}_{n}", name="lookup_order", args={"order_id": order_id})
            result, _ = self.execute(session, call)
            # Written into the history exactly as if the model had asked for it.
            session.messages.append(ModelReply(tool_calls=[call]).message())
            session.messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    def resume(self, session: Session) -> Reply:
        """Continue a turn that was interrupted (crash, restart, deploy)."""
        self._close_open_calls(session, execute=True)
        return self._run(session)

    def _run(self, session: Session) -> Reply:
        cfg = self.config
        guard = LoopGuard() if cfg.loop_guard else None
        revisions, repairs, rejected, step = 0, 0, [], 0
        try:
            if cfg.loop_guard and session.turn > cfg.max_turns:
                raise Halt("turn_limit")
            for step in range(1, cfg.max_steps + 1):
                self._check_stop()
                if cfg.compaction:
                    compact(session, self.model, cfg.compact_at_tokens)

                reply = self._ask_model(session, step)                      # THINK
                session.messages.append(reply.message())
                self._checkpoint(session)

                if reply.tool_calls:                                        # ACT
                    for call in reply.tool_calls:
                        text, ok = self.execute(session, call, step)
                        verdict = guard.observe(call.name, call.args, ok) if guard else None
                        if verdict and verdict[0] == "warn":
                            text += "\n\nNOTE FROM THE SUPPORT SYSTEM: " + verdict[1]
                        session.messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
                        if verdict and verdict[0] == "halt":
                            raise Halt(verdict[1])
                    self._checkpoint(session)
                    continue                                                # OBSERVE: back to the model

                draft = parse_reply(reply.text, contract=cfg.prompt)        # a candidate answer
                findings = self._verify(session, draft, revisions + repairs)
                blocking = [f for f in findings if f.severity == "error"]
                if not blocking:
                    self._scrub(session, rejected)
                    return self._finish(session, Reply(draft.text, self._settle_status(session, draft.status),
                                                       draft.citations, steps=step, warnings=findings))
                # A wrong shape and wrong content are different problems, so each has its own allowance.
                shape_only = all(f.check == "contract" for f in blocking)
                if (repairs if shape_only else revisions) >= cfg.max_revisions:
                    rejected.append(session.messages[-1])
                    raise Halt("verification_failed")
                repairs, revisions = repairs + shape_only, revisions + (not shape_only)   # REJECT AND RETRY
                feedback = {"role": "user", "content": feedback_message(blocking)}
                rejected += [session.messages[-1], feedback]
                session.messages.append(feedback)
            raise Halt("step_budget")
        except Halt as halt:
            self._scrub(session, rejected)
            return self._finish(session, self._halted(session, halt.reason, step))

    # ---- the model call ------------------------------------------------------------------

    def _ask_model(self, session: Session, step: int) -> ModelReply:
        messages = [{"role": "system", "content": self.system_prompt(session)}] + session.messages
        tools = registry.schemas(self.config.visible_tools()) or None
        self.hooks.emit("before_model", session=session, messages=messages, step=step)
        try:
            ask = lambda: self.model.complete(messages, tools)
            reply = with_retry(ask) if self.config.loop_guard else ask()
        except ModelError as error:
            if not self.config.loop_guard:
                raise
            raise Halt("model_unavailable") from error
        session.usage.add(reply.usage)
        self.hooks.emit("after_model", session=session, reply=reply, step=step,
                        prompt_tokens_est=messages_tokens(messages))
        return reply

    # ---- one tool call, through every fence ---------------------------------------------------

    def execute(self, session: Session, call: ToolCall, step: int = 0) -> tuple[str, bool]:
        """Run a tool call. Returns the text the model will read, and whether the tool actually ran."""
        cfg, visible = self.config, self.config.visible_tools()
        tool = registry.tools.get(call.name) if call.name in visible else None
        ctx = ToolContext(self.store, session.customer_id, session, cfg, self.kb, self.workspace,
                          call_key=f"{session.id}:{call.id}")
        started, outcome = time.time(), "error"
        try:
            self._check_stop()
            if tool is None:
                raise ToolError("unknown_tool", f"There is no tool named '{call.name}'.",
                                hint=f"Available tools: {', '.join(visible) or 'none'}.")
            if call.parse_error:
                raise ToolError("invalid_arguments", call.parse_error, hint="Send the arguments as one JSON object.",
                                retryable=True)
            if cfg.validation:
                problems = validate(tool.parameters, call.args)
                if problems:
                    raise ToolError("invalid_arguments", "; ".join(problems), retryable=True,
                                    hint="Fix the arguments and call the tool again. Ask the customer if you lack a value.")
                # Only calls that ran count. A call rejected for bad arguments must not use up the budget.
                if len(session.calls(call.name, ok=True, turn=session.turn)) >= tool.max_calls_per_turn:
                    raise ToolError("tool_budget_exceeded", f"{call.name} already ran "
                                    f"{tool.max_calls_per_turn} times in this turn.", hint="Work with the results you have.")
            blocked = self.hooks.emit("before_tool", session=session, call=call, tool=tool, ctx=ctx)
            if blocked:
                result, outcome = blocked.payload, blocked.outcome
            elif cfg.dry_run and tool.risk != "read":
                result, outcome = {"dry_run": True, "would_have_called": call.name, "with": call.args}, "dry_run"
            else:
                result, outcome = tool.fn(ctx, **call.args), "ok"
        except Halt:
            raise
        except ToolError as error:
            result = error.payload() if cfg.validation else f"Error: {error.message}"
        except Exception as error:   # a bug in a tool must not take the conversation down
            result = ({"error": {"type": "internal_error", "retryable": False,
                                 "message": "The tool failed unexpectedly. Do not retry; hand over to a human."}}
                      if cfg.validation else f"Error: {type(error).__name__}: {error}")

        text = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        if cfg.shaping and len(text) > MAX_RESULT_CHARS:
            text = text[:MAX_RESULT_CHARS] + f"... [truncated: {len(text) - MAX_RESULT_CHARS} more characters]"
        ok = outcome == "ok"
        session.evidence.append(text)
        session.tool_log.append({"turn": session.turn, "step": step, "name": call.name, "args": call.args,
                                 "ok": ok, "outcome": outcome})
        self.hooks.emit("after_tool", session=session, call=call, outcome=outcome, result=result, step=step,
                        latency_s=round(time.time() - started, 3))
        return text, ok

    # ---- verification ----------------------------------------------------------------------

    def _verify(self, session: Session, draft, revision: int) -> list[Finding]:
        findings: list[Finding] = []
        if self.config.verifiers:
            findings = run_verifiers(draft, session, known_text=self.system_prompt(session), contract=self.config.prompt)
            if self.config.reviewer and not any(f.severity == "error" for f in findings):
                findings += review(self.reviewer_model, session, draft)
        blocked = self.hooks.emit("before_reply", session=session, draft=draft, findings=findings, revision=revision)
        if blocked:
            findings.append(Finding("hook", blocked.reason))
        return findings

    @staticmethod
    def _settle_status(session: Session, claimed: str) -> str:
        """Where the tool log already knows the status, the tool log wins over what the model wrote."""
        if any(c["outcome"] == "pending" and c["turn"] == session.turn for c in session.tool_log):
            return "pending_approval"
        if session.calls("escalate_to_human", ok=True, turn=session.turn):
            return "escalated"
        return claimed

    # ---- stopping ---------------------------------------------------------------------------

    def _check_stop(self) -> None:
        if self.config.gates and self.kill_switch.engaged():
            raise Halt("kill_switch")

    def _halted(self, session: Session, reason: str, step: int) -> Reply:
        """The harness ended the turn. Leave the conversation in a state a human can pick up."""
        self.hooks.emit("halt", session=session, reason=reason)
        self._close_open_calls(session)
        if reason == "kill_switch":
            text, status = UNAVAILABLE_TEXT, "unavailable"
        elif self.config.loop_guard:
            if session.status != "escalated":
                summary = f"Automatic handover, agent stopped ({reason}). {memory.session_digest(session)}"
                self.store.escalate(session.customer_id, "other", "normal", summary)
                memory.write_handoff(self.workspace.resolve("handoffs"), session, f"auto:{reason}", summary)
                session.status = "escalated"
            text, status = HANDOVER_TEXT, "escalated"
        else:
            text, status = f"(the agent stopped without an answer: {reason})", "error"
        session.messages.append({"role": "assistant", "content": text})
        return Reply(text, status, steps=step, halted=reason)

    def _finish(self, session: Session, reply: Reply) -> Reply:
        self._checkpoint(session)
        self.hooks.emit("turn_end", session=session, reply=reply)
        return reply

    # ---- housekeeping -----------------------------------------------------------------------

    def _checkpoint(self, session: Session) -> None:
        if self.config.loop_guard:
            session.save(self.workspace.resolve("sessions"))

    @staticmethod
    def _scrub(session: Session, rejected: list[dict]) -> None:
        """Drop rejected drafts and the feedback on them: later turns should not re-read them."""
        session.messages = [m for m in session.messages if not any(m is r for r in rejected)]

    def _close_open_calls(self, session: Session, execute: bool = False) -> None:
        """Every tool call in the history needs a result, or the provider rejects the next request."""
        answered = {m["tool_call_id"] for m in session.messages if m["role"] == "tool"}
        repaired = []
        for message in session.messages:
            repaired.append(message)
            for raw in message.get("tool_calls") or []:
                if raw["id"] in answered:
                    continue
                if execute:
                    args = raw["function"]["arguments"] or "{}"
                    call = ToolCall(id=raw["id"], name=raw["function"]["name"],
                                    args=json.loads(args) if isinstance(args, str) else args)
                    text, _ = self.execute(session, call)
                else:
                    text = "[not executed: the turn was stopped before this call ran]"
                repaired.append({"role": "tool", "tool_call_id": raw["id"], "content": text})
        session.messages = repaired
