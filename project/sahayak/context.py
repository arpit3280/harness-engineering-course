"""Context management: knowing how full the window is, and making room without losing the plot."""
from __future__ import annotations

import json

from .session import Session

SUMMARY_PROMPT = """Summarise the support conversation below for a colleague who will continue it.
Keep, in this order: what the customer wants; order IDs, amounts and dates exactly as written;
what has been verified with tools; what has already been done; what is still open.
Do not invent anything. At most 120 words.

CONVERSATION:
"""


def estimate_tokens(text: str) -> int:
    """About 4 characters per token for English. Good enough to decide when to compact."""
    return len(text) // 4 + 1


def messages_tokens(messages: list[dict]) -> int:
    return sum(estimate_tokens(json.dumps(m, ensure_ascii=False)) for m in messages)


def clear_old_tool_results(messages: list[dict], keep_last: int = 4) -> int:
    """Step 1, free: replace old tool results with a stub. Returns how many were cleared."""
    tool_positions = [i for i, m in enumerate(messages) if m["role"] == "tool"]
    cleared = 0
    for i in tool_positions[:-keep_last] if keep_last else tool_positions:
        if not messages[i]["content"].startswith("[cleared"):
            messages[i]["content"] = "[cleared to save space; call the tool again if you need this]"
            cleared += 1
    return cleared


def safe_cut(messages: list[dict], keep_last: int) -> int:
    """Index where the kept tail starts. Always a user message, so a tool call is never
    separated from its result (providers reject a history where that happens)."""
    cut = max(len(messages) - keep_last, 0)
    while cut > 0 and messages[cut]["role"] != "user":
        cut -= 1
    return cut


def compact(session: Session, model, limit_tokens: int, keep_last: int = 6) -> bool:
    """Make room when the history passes limit_tokens. Returns True if anything changed."""
    if messages_tokens(session.messages) <= limit_tokens:
        return False
    clear_old_tool_results(session.messages)
    if messages_tokens(session.messages) <= limit_tokens:
        return True
    cut = safe_cut(session.messages, keep_last)
    if cut == 0:
        return True
    old = session.messages[:cut]
    transcript = "\n".join(f"{m['role']}: {m.get('content') or json.dumps(m.get('tool_calls'))}" for m in old)
    if session.summary:
        transcript = f"(earlier summary) {session.summary}\n{transcript}"
    try:
        session.summary = model.complete([{"role": "user", "content": SUMMARY_PROMPT + transcript}]).text
    except Exception:
        # A failed summary must not take the conversation down: fall back to the customer's own words.
        session.summary = " / ".join(m["content"][:200] for m in old if m["role"] == "user")
    session.messages = session.messages[cut:]
    return True
