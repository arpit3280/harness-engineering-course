"""The tool registry: a dictionary from tool name to function, plus the schema the model sees.

The loop never mentions a tool by name. Adding a tool means adding a function
here, never editing the loop.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


class ToolError(Exception):
    """An error the model is meant to read and act on."""

    def __init__(self, type: str, message: str, hint: str | None = None, retryable: bool = False):
        super().__init__(message)
        self.type, self.message, self.hint, self.retryable = type, message, hint, retryable

    def payload(self) -> dict:
        error = {"type": self.type, "message": self.message, "retryable": self.retryable}
        if self.hint:
            error["hint"] = self.hint
        return {"error": error}


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict           # JSON Schema for the arguments
    fn: Callable
    risk: str = "read"         # read | write | money
    max_calls_per_turn: int = 6

    def schema(self) -> dict:
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": self.parameters}}


class Registry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def tool(self, name: str, description: str, properties: dict | None = None, required: list[str] | None = None,
             risk: str = "read", max_calls_per_turn: int = 6):
        parameters = {"type": "object", "properties": properties or {}, "required": required or [],
                      "additionalProperties": False}

        def register(fn: Callable) -> Callable:
            self.tools[name] = Tool(name, " ".join(description.split()), parameters, fn, risk, max_calls_per_turn)
            return fn
        return register

    def schemas(self, names) -> list[dict]:
        return [self.tools[n].schema() for n in names if n in self.tools]
