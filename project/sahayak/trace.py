"""Tracing: one JSON line for everything the agent does, written as it happens.

A trace answers "what did it do, in what order, what did that cost, and why
did it stop?" without rerunning anything. It attaches through hooks, so the
loop has no tracing code in it.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .llm import ModelReply, ToolCall, Usage


class Tracer:
    def __init__(self, path: str | Path, price_in: float = 0.10, price_out: float = 0.40):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.price_in, self.price_out = price_in, price_out   # US dollars per million tokens

    def write(self, kind: str, session, **data) -> None:
        event = {"ts": round(time.time(), 3), "kind": kind, "session": session.id, "turn": session.turn, **data}
        with self.path.open("a") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def attach(self, hooks) -> "Tracer":
        hooks.on("turn_start", lambda session, text: self.write("turn_start", session, text=text))
        hooks.on("after_model", self._model)
        hooks.on("after_tool", self._tool)
        hooks.on("before_reply", self._verify)
        hooks.on("halt", lambda session, reason: self.write("halt", session, reason=reason))
        hooks.on("turn_end", lambda session, reply: self.write(
            "turn_end", session, status=reply.status, reply=reply.text, steps=reply.steps, halted=reply.halted))
        return self

    def _model(self, session, reply: ModelReply, step: int, prompt_tokens_est: int) -> None:
        cost = (reply.usage.input_tokens * self.price_in + reply.usage.output_tokens * self.price_out) / 1e6
        self.write("model", session, step=step, input_tokens=reply.usage.input_tokens,
                   output_tokens=reply.usage.output_tokens, prompt_tokens_est=prompt_tokens_est,
                   latency_s=reply.latency_s, cost_usd=round(cost, 6), text=reply.text,
                   tool_calls=[{"id": c.id, "name": c.name, "args": c.args} for c in reply.tool_calls])

    def _tool(self, session, call, outcome: str, result, step: int, latency_s: float) -> None:
        error = result.get("error", {}).get("type") if isinstance(result, dict) and isinstance(result.get("error"), dict) else None
        self.write("tool", session, step=step, name=call.name, args=call.args, outcome=outcome, error=error,
                   latency_s=latency_s, result=json.dumps(result, ensure_ascii=False)[:2000])

    def _verify(self, session, draft, findings, revision: int) -> None:
        self.write("verify", session, revision=revision, draft=draft.text,
                   findings=[{"check": f.check, "severity": f.severity, "message": f.message} for f in findings])


def load(path: str | Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def summarize(events: list[dict]) -> dict:
    """Roll one run's events up into the numbers you watch."""
    models = [e for e in events if e["kind"] == "model"]
    tools = [e for e in events if e["kind"] == "tool"]
    ends = [e for e in events if e["kind"] == "turn_end"]
    return {
        "turns": len(ends),
        "steps": len(models),
        "tool_calls": len(tools),
        "tool_errors": sum(1 for t in tools if t["outcome"] == "error"),
        "input_tokens": sum(m["input_tokens"] for m in models),
        "output_tokens": sum(m["output_tokens"] for m in models),
        "cost_usd": round(sum(m["cost_usd"] for m in models), 6),
        "model_seconds": round(sum(m["latency_s"] for m in models), 2),
        "wall_seconds": round(events[-1]["ts"] - events[0]["ts"], 2) if events else 0,
        "rejected_drafts": sum(1 for e in events if e["kind"] == "verify"
                               and any(f["severity"] == "error" for f in e["findings"])),
        "halts": [e["reason"] for e in events if e["kind"] == "halt"],
        "final_status": ends[-1]["status"] if ends else None,
    }


def render(events: list[dict]) -> str:
    """A trace as a readable step log, one line per event."""
    lines = []
    for e in events:
        head = f"t{e['turn']}" + (f".{e['step']}" if "step" in e else "")
        if e["kind"] == "turn_start":
            lines.append(f"{head:>5}  CUSTOMER  {e['text'][:100]}")
        elif e["kind"] == "model":
            did = ", ".join(f"{c['name']}({json.dumps(c['args'], ensure_ascii=False)})" for c in e["tool_calls"]) \
                  or f"says: {e['text'][:80]}"
            lines.append(f"{head:>5}  MODEL     {did}   [{e['input_tokens']}+{e['output_tokens']} tok, {e['latency_s']}s]")
        elif e["kind"] == "tool":
            who = "TOOL    " if e["step"] else "PREFETCH"       # step 0: the harness ran it before asking the model
            lines.append(f"{head:>5}  {who}  {e['name']} -> {e['outcome']}{' (' + e['error'] + ')' if e['error'] else ''}  {e['result'][:70]}")
        elif e["kind"] == "verify":
            bad = [f["check"] for f in e["findings"] if f["severity"] == "error"]
            lines.append(f"{head:>5}  VERIFY    {'REJECTED: ' + ', '.join(bad) if bad else 'passed'}")
        elif e["kind"] == "halt":
            lines.append(f"{head:>5}  HALT      {e['reason']}")
        elif e["kind"] == "turn_end":
            lines.append(f"{head:>5}  REPLY     [{e['status']}] {e['reply'][:100]}")
    return "\n".join(lines)


class ReplayModel:
    """Feeds a harness the exact model replies recorded in a trace.

    Rerun yesterday's failure against today's harness, for free and without
    randomness: did the new gate catch it?
    """

    def __init__(self, events: list[dict]):
        self.recorded = [e for e in events if e["kind"] == "model"]

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> ModelReply:
        if not self.recorded:
            raise RuntimeError("replay ran past the end of the recording: the harness now takes a different path")
        e = self.recorded.pop(0)
        return ModelReply(text=e["text"], usage=Usage(e["input_tokens"], e["output_tokens"]),
                          tool_calls=[ToolCall(id=c["id"], name=c["name"], args=c["args"]) for c in e["tool_calls"]])


def to_otel_spans(events: list[dict], model_name: str = "unknown") -> list[dict]:
    """The same events as OpenTelemetry-style spans, named after the GenAI semantic conventions."""
    spans = []
    for e in events:
        base = {"trace_id": e["session"], "start_time": e["ts"]}
        if e["kind"] == "model":
            spans.append({**base, "name": f"chat {model_name}", "attributes": {
                "gen_ai.operation.name": "chat", "gen_ai.request.model": model_name,
                "gen_ai.usage.input_tokens": e["input_tokens"], "gen_ai.usage.output_tokens": e["output_tokens"]}})
        elif e["kind"] == "tool":
            spans.append({**base, "name": f"execute_tool {e['name']}", "attributes": {
                "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": e["name"],
                "error.type": e["error"] or ""}})
    return spans
