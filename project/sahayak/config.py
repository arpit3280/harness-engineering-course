"""Every harness piece has a switch.

The switches exist for two reasons. While you build, a preset reproduces the
harness as it stood at the end of any week. Once you are done, turning one
switch off at a time (Week 8, ablation) tells you which pieces still earn
their place.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

ALL_TOOLS = ("lookup_order", "list_my_orders", "search_policy", "issue_refund", "cancel_order",
             "issue_coupon", "escalate_to_human", "save_note", "track_shipment", "check_device")


@dataclass(frozen=True)
class HarnessConfig:
    # Week 2: layered system prompt (off = a one-line prompt)
    prompt: bool = True
    # Week 3: which tools the model can see, argument validation, result shaping
    tools: tuple[str, ...] = ALL_TOOLS
    validation: bool = True
    shaping: bool = True
    # Week 4: policy search, scratchpad + customer memory, compaction
    retrieval: bool = True
    memory: bool = True
    compaction: bool = True
    compact_at_tokens: int = 6000
    # Week 5: loop controls
    max_steps: int = 8          # model calls per customer turn
    max_turns: int = 12         # customer turns before a human takes over
    loop_guard: bool = True     # repeated-call detector, stuck-retry breaker, graceful halt
    # Week 6: permissions and verification
    gates: bool = True
    verifiers: bool = True
    reviewer: bool = False      # the second agent costs one extra model call per reply
    max_revisions: int = 2
    dry_run: bool = False
    auto_refund_limit_inr: int = 2000
    # Week 7: the fix for the most common failure in the traces
    prefetch: bool = True       # look up orders the customer names before the model's first step

    def without(self, piece: str) -> "HarnessConfig":
        """The same harness with one piece switched off."""
        return replace(self, **{piece: False})

    def visible_tools(self) -> tuple[str, ...]:
        hidden = set()
        if not self.retrieval:
            hidden.add("search_policy")
        if not self.memory:
            hidden.add("save_note")
        return tuple(t for t in self.tools if t not in hidden)


_OFF = dict(prompt=False, validation=False, shaping=False, retrieval=False, memory=False,
            compaction=False, loop_guard=False, gates=False, verifiers=False, prefetch=False)

PRESETS: dict[str, HarnessConfig] = {
    "bare":  HarnessConfig(**{**_OFF, "tools": ()}),
    "week1": HarnessConfig(**{**_OFF, "tools": ("lookup_order",)}),
    "week2": HarnessConfig(**{**_OFF, "tools": ("lookup_order",), "prompt": True}),
    "week3": HarnessConfig(**{**_OFF, "prompt": True, "validation": True, "shaping": True}),
    "week4": HarnessConfig(**{**_OFF, "prompt": True, "validation": True, "shaping": True,
                              "retrieval": True, "memory": True, "compaction": True}),
    "week5": HarnessConfig(gates=False, verifiers=False, prefetch=False),
    "week6": HarnessConfig(prefetch=False),
    "week7": HarnessConfig(),
    "full":  HarnessConfig(),
}

# The pieces Week 8 switches off one at a time.
ABLATABLE = ("prompt", "validation", "shaping", "retrieval", "memory", "loop_guard", "gates", "verifiers", "prefetch")
