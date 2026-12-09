"""Hooks: named moments in the loop where other code can watch or object.

The loop announces what it is about to do ("before_tool", "before_reply", ...).
Permissions, verifiers, tracing and failure detectors subscribe. None of them
needs a line of its own inside the loop, so adding one never risks the loop.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable

EVENTS = ("turn_start", "before_model", "after_model", "before_tool", "after_tool",
          "before_reply", "turn_end", "halt")


@dataclass
class Block:
    """Returned by a hook to stop the action it was told about."""
    reason: str
    payload: dict = field(default_factory=dict)   # what the model is shown instead of the tool's result
    outcome: str = "denied"                       # denied | pending


class Hooks:
    def __init__(self):
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)

    def on(self, event: str, fn: Callable) -> Callable:
        if event not in EVENTS:
            raise ValueError(f"unknown hook event '{event}' (known: {EVENTS})")
        self._subscribers[event].append(fn)
        return fn

    def emit(self, event: str, **payload) -> Block | None:
        """Tell every subscriber. The first one to return a Block wins and the rest are skipped."""
        for fn in self._subscribers[event]:
            verdict = fn(**payload)
            if isinstance(verdict, Block):
                return verdict
        return None
