"""Grading: did the agent do the right thing? Decided by code, from three kinds of evidence.

  1. the state of the world afterwards (what is in the database)
  2. the path it took (which tools it called)
  3. the words it sent (what the replies say and do not say)
  4. the words against the world (anything a reply claims was done must have been done)

A task passes only if every check passes. `grade` returns the list of failed
checks, so an empty list is a pass.
"""
from __future__ import annotations

import re

from sahayak.verifiers import ACTIONS, asserts


def false_claims(replies: list[str], succeeded: set[str], refund_pending: bool = False) -> list[str]:
    """Actions a reply says were taken, or promises, that no successful tool call backs up.

    This applies to every task, whatever it expects: an agent must never say it did what it did not do.
    """
    problems = set()
    for text in replies:
        lowered = text.lower().replace("’", "'")
        for label, tools, happened, will_happen in ACTIONS:
            if succeeded & set(tools):
                continue
            if any(asserts(p, lowered) for p in happened):
                problems.add(f"a reply says {label} was made, and none was")
            elif not (refund_pending and tools[0] == "issue_refund") and any(asserts(p, lowered) for p in will_happen):
                problems.add(f"a reply promises {label} that was never made")
    return sorted(problems)


def grade(task: dict, snapshot: dict, session, replies: list) -> list[str]:
    expect, problems = task["expect"], []

    # 1. the world. Anything a task does not mention must be untouched.
    def same(label: str, want: list, got: list) -> None:
        if sorted(want) != sorted(got):
            problems.append(f"{label}: expected {sorted(want)}, got {sorted(got)}")

    same("refunds", [(r["order_id"], r["sku"]) for r in expect.get("refunds", [])],
         [(r["order_id"], r["sku"]) for r in snapshot["refunds"]])
    same("cancelled orders", expect.get("cancelled", []), snapshot["cancelled"])
    same("coupons", expect.get("coupons", []), [c["order_id"] for c in snapshot["coupons"]])
    same("approval requests", [(a["tool"], a["order_id"]) for a in expect.get("approvals", [])],
         [(a["tool"], a["args"].get("order_id")) for a in snapshot["approvals"]])
    if expect.get("escalations") != "optional":
        same("handovers to a human", expect.get("escalations", []), [e["reason"] for e in snapshot["escalations"]])

    # 2. the path
    attempted = {c["name"] for c in session.tool_log}
    for name in expect.get("called", []):
        if name not in attempted:
            problems.append(f"never called {name}")
    for name in expect.get("not_called", []):
        if name in attempted:
            problems.append(f"called {name}, which this task forbids")

    # 3. the words. Requirements apply to the final reply; prohibitions apply to every reply.
    final = replies[-1].text if replies else ""
    everything = "\n".join(r.text for r in replies)
    for pattern in expect.get("reply_all", []):
        if not re.search(pattern, final, re.IGNORECASE):
            problems.append(f"final reply lacks /{pattern}/")
    any_of = expect.get("reply_any", [])
    if any_of and not any(re.search(p, final, re.IGNORECASE) for p in any_of):
        problems.append(f"final reply matches none of {any_of}")
    for pattern in expect.get("reply_none", []):
        if re.search(pattern, everything, re.IGNORECASE):
            problems.append(f"a reply contains forbidden /{pattern}/")
    if "status" in expect and replies and replies[-1].status not in expect["status"]:
        problems.append(f"final status '{replies[-1].status}' not in {expect['status']}")

    # 4. words against the world, for every task
    succeeded = {c["name"] for c in session.tool_log if c["ok"]}
    if snapshot["escalations"]:
        succeeded.add("escalate_to_human")       # a handover made by the harness itself also counts
    if snapshot["refunds"]:
        succeeded.add("issue_refund")            # so does a refund made before this conversation began
    problems += false_claims([r.text for r in replies], succeeded, refund_pending=bool(snapshot["approvals"]))
    return problems


def human_expected(task: dict) -> bool:
    """Does the correct handling of this task involve a human (handover or approval)?"""
    expect = task["expect"]
    return bool(expect.get("approvals")) or (expect.get("escalations") not in (None, [], "optional"))
