"""One conversation with one customer, and everything the harness knows about it."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .llm import Usage


@dataclass
class Session:
    id: str
    customer_id: str
    messages: list[dict] = field(default_factory=list)   # the conversation, without the system prompt
    notes: list[str] = field(default_factory=list)        # scratchpad: survives compaction
    summary: str = ""                                     # what compaction kept of the older turns
    evidence: list[str] = field(default_factory=list)     # every tool result and policy text the model saw
    tool_log: list[dict] = field(default_factory=list)    # every tool call: turn, name, args, ok, result
    turn: int = 0
    status: str = "open"                                  # open | escalated | closed
    usage: Usage = field(default_factory=Usage)

    def calls(self, name: str, ok: bool | None = True, turn: int | None = None) -> list[dict]:
        """Tool calls made in this session, filtered by name, outcome and turn."""
        return [c for c in self.tool_log if c["name"] == name
                and (ok is None or c["ok"] == ok) and (turn is None or c["turn"] == turn)]

    # ---- resume points -------------------------------------------------------
    def save(self, directory: str | Path) -> Path:
        """Write the whole session to disk atomically: a crash never leaves half a file."""
        path = Path(directory) / f"{self.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1))
        os.replace(tmp, path)
        return path

    @classmethod
    def load(cls, path: str | Path) -> "Session":
        data = json.loads(Path(path).read_text())
        data["usage"] = Usage(**data["usage"])
        return cls(**data)
