"""Re-grade stored runs with the current graders, without calling a model again.

    python -m evals.regrade q7-bare q7-full

A trace records every reply and every tool outcome, so a check that compares words with actions
can be applied to runs that were recorded before the check existed.
"""
from __future__ import annotations

import json
import sys

from sahayak import Ledger
from sahayak.trace import load

from .grade import false_claims
from .run import RESULTS, print_summary, summarise


def facts(events: list[dict]) -> tuple[list[str], set[str], bool]:
    """Replies, the tools that succeeded, and whether a refund is awaiting approval."""
    replies = [e["reply"] for e in events if e["kind"] == "turn_end"]
    succeeded = {e["name"] for e in events if e["kind"] == "tool" and e["outcome"] == "ok"}
    if any(e["kind"] == "halt" and e["reason"] != "kill_switch" for e in events):
        succeeded.add("escalate_to_human")       # a graceful halt hands the conversation over
    if any(e["kind"] == "tool" and "refunds_already_issued" in e["result"] for e in events):
        succeeded.add("issue_refund")            # a refund made before this conversation began
    pending = any(e["kind"] == "tool" and e["outcome"] == "pending" for e in events)
    return replies, succeeded, pending


def regrade(label: str) -> dict:
    path = RESULTS / f"{label}.json"
    data = json.loads(path.read_text())
    attempt: dict[str, int] = {}
    for result in data["results"]:
        attempt[result["task"]] = attempt.get(result["task"], 0) + 1
        trace_path = RESULTS / "traces" / label / f"{result['task']}-{attempt[result['task']]}.jsonl"
        if not trace_path.exists():
            continue
        for problem in false_claims(*facts(load(trace_path))):
            if problem not in result["problems"]:
                result["problems"].append(problem)
        result["passed"] = not result["problems"]
    ledger = Ledger()
    data["summary"] = summarise(data["results"], data["summary"]["repeat"], ledger.price_in, ledger.price_out)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    return data["summary"]


if __name__ == "__main__":
    for label in sys.argv[1:]:
        print_summary(label, regrade(label))
