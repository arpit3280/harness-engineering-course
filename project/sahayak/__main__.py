"""Command line for Sahayak.  Run `python -m sahayak --help`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import report, trace
from .agent import Harness
from .config import PRESETS
from .context import estimate_tokens
from .failures import TAGS, tag_run
from .llm import BudgetExceeded, ChatModel, Ledger, load_env
from .permissions import KillSwitch, execute_approved
from .prompt import prompt_report
from .retrieval import KnowledgeBase
from .session import Session
from .store import Store
from .tools import registry

HOME = Path(".sahayak")


def build(args, session_id: str | None = None) -> Harness:
    ledger = Ledger(HOME / "spend.json")
    model = ChatModel(ledger=ledger)
    tracer = trace.Tracer(HOME / "traces" / f"{session_id}.jsonl", ledger.price_in, ledger.price_out) if session_id else None
    approver = ask_supervisor if getattr(args, "approve_inline", False) else None
    return Harness(model, Store(str(HOME / "shop.db")), PRESETS[args.preset], workdir=HOME, approver=approver, tracer=tracer)


def ask_supervisor(request: dict) -> bool:
    print(f"\n  APPROVAL NEEDED  {request['tool']}({json.dumps(request['args'])})\n  why: {request['why']}")
    return input("  approve? [y/N] ").strip().lower() == "y"


def cmd_chat(args) -> None:
    harness = build(args, session_id := f"S-{args.customer}-{len(list((HOME / 'traces').glob('*.jsonl'))) + 1:03d}")
    session = harness.start_session(args.customer, session_id)
    name = harness.store.customer(args.customer)["name"]
    print(f"Signed in as {name} ({args.customer}). Preset: {args.preset}. Empty line or Ctrl-D to end.\n")
    try:
        while True:
            text = args.message or input("you> ").strip()
            if not text:
                break
            reply = harness.handle(session, text)
            print(f"\nsahayak> {reply.text}\n")
            print(f"         [status={reply.status} steps={reply.steps}"
                  f"{' HALTED:' + reply.halted if reply.halted else ''} spent=${harness.model.ledger.spent:.4f}]\n")
            if args.message:
                break
    except (EOFError, KeyboardInterrupt):
        print()
    harness.end_session(session)
    print(f"trace: {HOME / 'traces' / (session_id + '.jsonl')}")


def cmd_resume(args) -> None:
    harness = build(args, args.session)
    session = Session.load(HOME / "sessions" / f"{args.session}.json")
    reply = harness.resume(session)
    print(f"sahayak> {reply.text}\n         [status={reply.status}]")


def cmd_spend(args) -> None:
    ledger = Ledger(HOME / "spend.json")
    total = ledger._read()
    print(f"spent ${total['usd']:.4f} of ${ledger.budget_usd:.2f}   "
          f"({total['calls']} calls, {total['input_tokens']:,} tokens in, {total['output_tokens']:,} out)")
    print(f"prices: ${ledger.price_in}/M in, ${ledger.price_out}/M out  (set SAHAYAK_PRICE_IN / SAHAYAK_PRICE_OUT)")


def cmd_prompt(args) -> None:
    harness = Harness(None, config=PRESETS[args.preset], workdir=HOME)
    session = harness.start_session(args.customer)
    print(harness.system_prompt(session))
    rows = prompt_report(harness.config.visible_tools()) if harness.config.prompt else []
    schemas = json.dumps(registry.schemas(harness.config.visible_tools()))
    print("\n--- what this costs on every model call (estimated tokens) ---")
    for name, tokens in rows:
        print(f"{name:<22}{tokens:>6}")
    print(f"{'tool schemas':<22}{estimate_tokens(schemas):>6}")
    print(f"{'TOTAL':<22}{sum(t for _, t in rows) + estimate_tokens(schemas):>6}")


def cmd_search(args) -> None:
    for chunk in KnowledgeBase(Path(__file__).resolve().parent.parent / "kb").search(args.query):
        print(f"[{chunk.doc} / {chunk.section}]\n{chunk.text}\n")


def cmd_approvals(args) -> None:
    store = Store(str(HOME / "shop.db"))
    if args.action == "list":
        for row in store.rows("approvals"):
            print(f"AP-{row['id']:04d}  {row['status']:<9} {row['customer_id']}  {row['tool']}({row['args_json']})  {row['why']}")
    elif args.action == "approve":
        print(json.dumps(execute_approved(store, args.id, PRESETS["full"]), ensure_ascii=False, indent=2))
    else:
        store.set_approval(args.id, "denied")
        print(f"AP-{args.id:04d} denied")


def cmd_stop(args) -> None:
    switch = KillSwitch(HOME / "STOP")
    if args.command == "stop":
        switch.engage(" ".join(args.why))
        print(f"Kill switch ENGAGED ({switch.path}). Every running agent halts before its next step.")
    else:
        switch.release()
        print("Kill switch released.")


def cmd_state(args) -> None:
    """What the agent has actually done to the shop: the ground truth behind anything it claimed."""
    if args.command == "reset":
        for name in ("shop.db", "STOP"):
            (HOME / name).unlink(missing_ok=True)
        print("The shop is back to its starting state. Traces, memory and spend are kept.")
        return
    print(json.dumps(Store(str(HOME / "shop.db")).snapshot(), ensure_ascii=False, indent=2))


def cmd_trace(args) -> None:
    events = trace.load(args.path)
    print(trace.render(events))
    print("\nsummary:", json.dumps(trace.summarize(events)))
    for tag in tag_run(events):
        print(f"tag: {tag}  ({TAGS[tag]})")


def cmd_report(args) -> None:
    out = report.build(HOME / "traces", HOME / "report.html")
    print(f"wrote {out}")
    for alert in report.alerts(report.collect(HOME / "traces")):
        print("ALERT:", alert)


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(prog="sahayak", description="A customer-support agent harness.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("--customer", default="C-101", help="who is signed in (C-101 to C-106)")
        p.add_argument("--preset", default="full", choices=PRESETS, help="which week's harness to run")

    chat = sub.add_parser("chat", help="talk to the agent as a customer")
    common(chat)
    chat.add_argument("message", nargs="?", help="send one message and exit")
    chat.add_argument("--approve-inline", action="store_true", help="ask you, as supervisor, to approve gated actions")
    chat.set_defaults(fn=cmd_chat)

    resume = sub.add_parser("resume", help="continue an interrupted session")
    common(resume)
    resume.add_argument("session")
    resume.set_defaults(fn=cmd_resume)

    sub.add_parser("spend", help="how much of the budget is used").set_defaults(fn=cmd_spend)

    prompt = sub.add_parser("prompt", help="print the system prompt and what it costs")
    common(prompt)
    prompt.set_defaults(fn=cmd_prompt)

    search = sub.add_parser("search", help="try a policy search")
    search.add_argument("query")
    search.set_defaults(fn=cmd_search)

    approvals = sub.add_parser("approvals", help="list, approve or deny queued requests")
    approvals.add_argument("action", nargs="?", default="list", choices=["list", "approve", "deny"])
    approvals.add_argument("id", nargs="?", type=int)
    approvals.set_defaults(fn=cmd_approvals)

    stop = sub.add_parser("stop", help="engage the kill switch")
    stop.add_argument("why", nargs="*")
    stop.set_defaults(fn=cmd_stop)
    sub.add_parser("go", help="release the kill switch").set_defaults(fn=cmd_stop)

    sub.add_parser("state", help="show refunds, cancellations, coupons, handovers and approvals").set_defaults(fn=cmd_state)
    sub.add_parser("reset", help="put the shop database back to its starting state").set_defaults(fn=cmd_state)

    show = sub.add_parser("trace", help="print a trace as a step log")
    show.add_argument("path")
    show.set_defaults(fn=cmd_trace)

    sub.add_parser("report", help="build the HTML dashboard from all traces").set_defaults(fn=cmd_report)

    args = parser.parse_args()
    try:
        args.fn(args)
    except BudgetExceeded as stop_spending:
        sys.exit(f"BUDGET: {stop_spending}")


if __name__ == "__main__":
    main()
