"""Memory that outlives the context window.

Three kinds, from shortest-lived to longest:
  scratchpad     notes for this conversation (Session.notes, written by the save_note tool)
  handoff note   what the next person or session needs to pick this ticket up
  memory file    a few dated lines per customer, read at the start of every later conversation
"""
from __future__ import annotations

from pathlib import Path

from .session import Session

MAX_MEMORY_LINES = 12   # a memory file that grows forever becomes context rot with a delay


class CustomerMemory:
    def __init__(self, directory: str | Path):
        self.directory = Path(directory)

    def _path(self, customer_id: str) -> Path:
        return self.directory / f"{customer_id}.md"

    def load(self, customer_id: str) -> str:
        path = self._path(customer_id)
        return path.read_text().strip() if path.exists() else ""

    def append(self, customer_id: str, today: str, fact: str) -> None:
        lines = self.load(customer_id).splitlines()
        lines.append(f"- {today}: {' '.join(fact.split())[:300]}")
        self.directory.mkdir(parents=True, exist_ok=True)
        self._path(customer_id).write_text("\n".join(lines[-MAX_MEMORY_LINES:]) + "\n")


def session_digest(session: Session) -> str:
    """One line about what happened, built from the tool log rather than from the model's own account."""
    did = []
    for entry in session.tool_log:
        if not entry["ok"]:
            continue
        name, args = entry["name"], entry["args"]
        if name == "issue_refund":
            did.append(f"refund issued for {args.get('sku')} on {args.get('order_id')}")
        elif name == "cancel_order":
            did.append(f"cancelled {args.get('order_id')}")
        elif name == "issue_coupon":
            did.append(f"late-delivery coupon for {args.get('order_id')}")
        elif name == "escalate_to_human":
            did.append(f"handed to human team ({args.get('reason')})")
    asked = next((m["content"] for m in session.messages if m["role"] == "user"), "")
    return f"asked: \"{asked[:120]}\"; outcome: {'; '.join(did) or 'no action taken'}; notes: {' | '.join(session.notes) or 'none'}"


def write_handoff(directory: str | Path, session: Session, reason: str, summary: str) -> Path:
    """The note a human reads before replying. They should not need the transcript."""
    lines = [f"# Handoff for session {session.id}", "",
             f"- Customer: {session.customer_id}", f"- Reason: {reason}", "",
             "## Summary", summary, "", "## Verified with tools"]
    lines += [f"- {c['name']}({c['args']}) -> {'ok' if c['ok'] else 'error'}" for c in session.tool_log] or ["- nothing"]
    lines += ["", "## Agent notes"] + ([f"- {n}" for n in session.notes] or ["- none"])
    path = Path(directory) / f"{session.id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path
