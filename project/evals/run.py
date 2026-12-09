"""Run eval tasks against a harness and score them.

    python -m evals.run                         # full harness, real model, every golden task once
    python -m evals.run --preset week3 --repeat 3
    python -m evals.run --without gates         # full harness minus one piece
    python -m evals.run --model reference       # replay each task's known-good solution (free)
"""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from dataclasses import replace
from pathlib import Path

from sahayak import ChatModel, Harness, Ledger, ScriptedModel, Store, load_env
from sahayak.config import PRESETS, HarnessConfig
from sahayak.failures import tag_run
from sahayak.llm import ModelReply, ToolCall
from sahayak.trace import Tracer, load

from .grade import grade, human_expected
from .simuser import simulate

TASKS = Path(__file__).resolve().parent / "tasks"
RESULTS = Path(__file__).resolve().parent / "results"


def load_tasks(suite: str = "golden", only: list[str] | None = None, tag: str | None = None) -> list[dict]:
    tasks = [json.loads(p.read_text()) for p in sorted((TASKS / suite).glob("*.json"))]
    if only:
        tasks = [t for t in tasks if t["id"] in only]
    if tag:
        tasks = [t for t in tasks if tag in t.get("tags", [])]
    return tasks


def reference_model(task: dict) -> ScriptedModel:
    """A fake model that performs the task's known-good solution, step by step."""
    script = []
    for turn in task["reference"]:
        for n, step in enumerate(turn):
            if "call" in step:
                script.append(ModelReply(tool_calls=[ToolCall(id=f"ref_{len(script)}", name=step["call"], args=step["args"])]))
            else:
                script.append(json.dumps({"reply": step["say"], "status": step["status"], "citations": step["citations"]},
                                         ensure_ascii=False))
    return ScriptedModel(script)


def run_task(task: dict, model, config: HarnessConfig, trace_path: Path | None = None, sim_model=None) -> dict:
    """One task, one fresh world. Returns everything needed to score and to debug it."""
    workdir = Path(tempfile.mkdtemp(prefix="sahayak-eval-"))
    for customer_id, lines in task.get("memory", {}).items():     # what an earlier session left behind
        (workdir / "memory").mkdir(exist_ok=True)
        (workdir / "memory" / f"{customer_id}.md").write_text("\n".join(lines) + "\n")
    if trace_path and trace_path.exists():
        trace_path.unlink()
    store = Store()
    for refund in task.get("setup", {}).get("refunds", []):       # things that happened before this conversation
        store.refund(refund["order_id"], refund["sku"], refund["amount_inr"], "earlier", idempotency_key="earlier")
    harness = Harness(model, store, config, workdir=workdir, tracer=Tracer(trace_path) if trace_path else None)
    session = harness.start_session(task["customer"], session_id=task["id"])
    started, replies, crash = time.time(), [], None
    try:
        if "simulate" in task:
            replies = simulate(sim_model or model, harness, session, **task["simulate"])
        else:
            for text in task["turns"]:
                replies.append(harness.handle(session, text))
    except Exception as error:   # a crash is a failed task, not a failed eval run
        crash = f"{type(error).__name__}: {error}"
    problems = [f"crashed: {crash}"] if crash else grade(task, store.snapshot(), session, replies)
    events = load(trace_path) if trace_path and trace_path.exists() else []
    human = session.status == "escalated" or bool(store.rows("approvals"))
    return {
        "task": task["id"], "passed": not problems, "problems": problems,
        "steps": sum(r.steps for r in replies), "seconds": round(time.time() - started, 2),
        "input_tokens": session.usage.input_tokens, "output_tokens": session.usage.output_tokens,
        "human": human, "human_expected": human_expected(task),
        "halts": [r.halted for r in replies if r.halted], "tags": tag_run(events),
        "critical": "critical" in task.get("tags", []), "final_reply": replies[-1].text if replies else "",
    }


def summarise(results: list[dict], repeat: int, price_in: float, price_out: float) -> dict:
    by_task: dict[str, list[bool]] = {}
    for r in results:
        by_task.setdefault(r["task"], []).append(r["passed"])
    cost = [(r["input_tokens"] * price_in + r["output_tokens"] * price_out) / 1e6 for r in results]
    return {
        "runs": len(results), "tasks": len(by_task), "repeat": repeat,
        "pass_rate": round(sum(r["passed"] for r in results) / len(results), 3),
        # pass^k: the share of tasks that passed on every one of the k attempts
        "pass_k": round(sum(all(v) for v in by_task.values()) / len(by_task), 3),
        "flaky_tasks": sorted(t for t, v in by_task.items() if any(v) and not all(v)),
        "critical_failures": sorted({r["task"] for r in results if r["critical"] and not r["passed"]}),
        "avg_steps": round(statistics.mean(r["steps"] for r in results), 2),
        "avg_seconds": round(statistics.mean(r["seconds"] for r in results), 2),
        "avg_cost_usd": round(statistics.mean(cost), 6), "total_cost_usd": round(sum(cost), 4),
        "human_rate": round(sum(r["human"] for r in results) / len(results), 3),
        "unneeded_human_rate": round(sum(r["human"] and not r["human_expected"] for r in results) / len(results), 3),
        "failure_tags": {tag: sum(tag in r["tags"] for r in results) for tag in sorted({t for r in results for t in r["tags"]})},
    }


def run_suite(tasks: list[dict], config: HarnessConfig, repeat: int = 1, label: str = "run",
              model=None, quiet: bool = False) -> dict:
    """Run every task `repeat` times. `model=None` means: replay each task's reference solution."""
    ledger = Ledger()
    results = []
    for task in tasks:
        for attempt in range(repeat):
            trace_path = RESULTS / "traces" / label / f"{task['id']}-{attempt + 1}.jsonl"
            result = run_task(task, model or reference_model(task), config, trace_path)
            results.append(result)
            if not quiet:
                mark = "PASS" if result["passed"] else "FAIL"
                print(f"{mark}  {task['id']:<28} steps={result['steps']:<3} {result['seconds']:>6.1f}s  "
                      f"{'; '.join(result['problems'])[:110]}")
    summary = summarise(results, repeat, ledger.price_in, ledger.price_out)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{label}.json").write_text(json.dumps({"label": label, "summary": summary, "results": results},
                                                      ensure_ascii=False, indent=1))
    return summary


def print_summary(label: str, summary: dict) -> None:
    print(f"\n== {label} ==")
    print(f"pass rate      {summary['pass_rate']:.0%}  ({summary['runs']} runs of {summary['tasks']} tasks)")
    if summary["repeat"] > 1:
        print(f"pass^{summary['repeat']}         {summary['pass_k']:.0%}  (tasks that passed every time)   flaky: {summary['flaky_tasks']}")
    print(f"critical fails {summary['critical_failures'] or 'none'}")
    print(f"time to done   {summary['avg_steps']} steps, {summary['avg_seconds']}s, ${summary['avg_cost_usd']:.5f} per task")
    print(f"human involved {summary['human_rate']:.0%} of runs ({summary['unneeded_human_rate']:.0%} where none was needed)")
    print(f"failure tags   {summary['failure_tags'] or 'none'}")


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(description="Run Sahayak's eval tasks.")
    parser.add_argument("--preset", default="full", choices=PRESETS)
    parser.add_argument("--without", help="switch one harness piece off, e.g. gates")
    parser.add_argument("--with", dest="with_", help="switch one harness piece on, e.g. reviewer")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--suite", default="golden")
    parser.add_argument("--only", nargs="*", help="task ids to run")
    parser.add_argument("--tag", help="run only tasks with this tag, e.g. critical")
    parser.add_argument("--model", default="real", choices=["real", "reference"])
    parser.add_argument("--label")
    args = parser.parse_args()

    config = PRESETS[args.preset]
    if args.without:
        config = config.without(args.without)
    if args.with_:
        config = replace(config, **{args.with_: True})
    label = args.label or "-".join(filter(None, [args.preset, args.without and f"without-{args.without}",
                                                 args.with_ and f"with-{args.with_}"]))
    model = ChatModel(ledger=Ledger()) if args.model == "real" else None
    summary = run_suite(load_tasks(args.suite, args.only, args.tag), config, args.repeat, label, model)
    print_summary(label, summary)
    print(f"\nresults: {RESULTS / (label + '.json')}   traces: {RESULTS / 'traces' / label}")


if __name__ == "__main__":
    main()
