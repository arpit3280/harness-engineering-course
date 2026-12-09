"""Failure modes: catching them while they happen (LoopGuard) and naming them afterwards (tag_run)."""
from __future__ import annotations

import json
from collections import Counter

TAGS = {
    "tool_confusion": "called a tool that does not exist, or with arguments it does not take",
    "silent_skip": "claimed or implied work that was never done",
    "infinite_loop": "repeated the same call with the same arguments",
    "stuck_retry": "kept retrying a call that kept failing",
    "confident_error": "stated a figure that appears nowhere in what it read",
    "context_rot": "the prompt grew past the point where the model uses it well",
    "goal_drift": "ended up doing something other than what the customer asked",
    "budget_exhausted": "ran out of steps before finishing",
    "gate_blocked": "a permission gate stopped an action the model attempted",
}


class LoopGuard:
    """Watches the tool calls of one customer turn for two ways of burning money without progress."""

    def __init__(self, repeat_limit: int = 3, error_limit: int = 3):
        self.repeat_limit, self.error_limit = repeat_limit, error_limit
        self.seen: Counter = Counter()
        self.errors_in_a_row: Counter = Counter()

    def observe(self, name: str, args: dict, ok: bool) -> tuple[str, str] | None:
        """Returns None, ("warn", text to show the model), or ("halt", failure tag)."""
        key = (name, json.dumps(args, sort_keys=True))
        self.seen[key] += 1
        if ok:
            self.errors_in_a_row[name] = 0
        else:
            self.errors_in_a_row[name] += 1
        if self.seen[key] >= self.repeat_limit:
            return ("halt", "infinite_loop")
        if self.errors_in_a_row[name] >= self.error_limit:
            return ("halt", "stuck_retry")
        if self.seen[key] == self.repeat_limit - 1:
            return ("warn", "You have now made this exact call twice and got the same answer. Do not make it again: "
                            "use the answer you have, try a different approach, or hand over to a human.")
        if self.errors_in_a_row[name] == self.error_limit - 1:
            return ("warn", f"{name} has failed {self.errors_in_a_row[name]} times in a row. Read the error and hint "
                            f"carefully. If you cannot fix the call, stop retrying and hand over to a human.")
        return None


def tag_run(events: list[dict], context_rot_tokens: int = 12_000) -> list[str]:
    """Name what went wrong in a trace. A run can earn several tags, or none."""
    tags = set()
    tools = [e for e in events if e["kind"] == "tool"]
    for halt in (e["reason"] for e in events if e["kind"] == "halt"):
        if halt in ("infinite_loop", "stuck_retry"):
            tags.add(halt)
        if halt == "step_budget":
            tags.add("budget_exhausted")
    if any(t["error"] in ("unknown_tool", "invalid_arguments") for t in tools):
        tags.add("tool_confusion")
    if any(t["outcome"] in ("denied", "pending") for t in tools):
        tags.add("gate_blocked")
    by_turn: dict = {}
    for t in tools:
        by_turn.setdefault(t["turn"], Counter())[(t["name"], json.dumps(t["args"], sort_keys=True))] += 1
    if any(count >= 3 for counts in by_turn.values() for count in counts.values()):
        tags.add("infinite_loop")
    for e in events:
        if e["kind"] == "verify":
            checks = {f["check"] for f in e["findings"] if f["severity"] == "error"}
            if checks & {"claims", "skipped_lookup"}:
                tags.add("silent_skip")
            if "grounding" in checks:
                tags.add("confident_error")
            if "forbidden" in checks or any("in_scope" in f["message"] or "answers_the_question" in f["message"]
                                            for f in e["findings"]):
                tags.add("goal_drift")
        if e["kind"] == "model" and e["input_tokens"] > context_rot_tokens:
            tags.add("context_rot")
    return sorted(tags)
