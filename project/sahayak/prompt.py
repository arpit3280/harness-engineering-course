"""The system prompt, assembled from layers.

Static layers are files in prompts/, numbered so their order is obvious and
each one can be reviewed, versioned and switched off on its own. The dynamic
layer is built here, per conversation.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from .context import estimate_tokens

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
ONE_LINER = "You are a customer support agent for Tarang Audio, an online audio store."
_CONDITION = re.compile(r"\s*<!--\s*(needs|lacks):\s*([a-z_]+)\s*-->\s*$")


@lru_cache(maxsize=None)
def static_layers(visible_tools: tuple[str, ...], only: tuple[str, ...] = ()) -> dict[str, str]:
    """Every prompts/*.md file, minus lines whose tool condition is not met.

    `only` keeps just the layers whose file name starts with one of the given prefixes,
    e.g. ("10", "20"). It exists so that you can test what a single layer contributes.
    """
    layers = {}
    for path in sorted(PROMPTS.glob("*.md")):
        if only and not path.stem.startswith(only):
            continue
        kept = []
        for line in path.read_text().splitlines():
            condition = _CONDITION.search(line)
            if condition:
                kind, tool = condition.groups()
                if (kind == "needs") != (tool in visible_tools):
                    continue   # the rule mentions a tool this harness does not offer
                line = _CONDITION.sub("", line)
            kept.append(line)
        layers[path.stem] = "\n".join(kept).strip()
    return layers


def dynamic_layer(today: str, weekday: str, customer: dict, memory: str = "", notes: list[str] | None = None,
                  summary: str = "") -> str:
    lines = ["# This conversation", "",
             f"Today's date: {today} ({weekday})",
             f"Signed-in customer: {customer['name']} (customer ID {customer['id']})"]
    if memory:
        lines += ["", "What we noted about this customer in earlier conversations (may be out of date; verify with tools):",
                  memory]
    if summary:
        lines += ["", "Summary of the earlier part of this conversation:", summary]
    if notes:
        lines += ["", "Your scratchpad notes:"] + [f"- {n}" for n in notes]
    return "\n".join(lines)


def build_system_prompt(layered: bool, visible_tools: tuple[str, ...], **dynamic) -> str:
    if not layered:
        return ONE_LINER
    only = tuple(os.environ.get("SAHAYAK_PROMPT_LAYERS", "").replace(",", " ").split())
    return "\n\n".join(list(static_layers(visible_tools, only).values()) + [dynamic_layer(**dynamic)])


def prompt_report(visible_tools: tuple[str, ...]) -> list[tuple[str, int]]:
    """Token estimate per layer. You pay for every one of these on every model call."""
    return [(name, estimate_tokens(text)) for name, text in static_layers(visible_tools).items()]
