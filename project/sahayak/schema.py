"""A small JSON Schema validator: just the keywords our tools use.

Real projects use the `jsonschema` package. Writing the 60 lines yourself once
shows there is no magic in "the model follows the schema": the model produces
text, and this code decides whether that text is acceptable.
"""
from __future__ import annotations

import re

_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}


def validate(schema: dict, value, path: str = "") -> list[str]:
    """Return a list of human-readable problems. An empty list means valid."""
    where = path or "arguments"
    expected = schema.get("type")
    if expected:
        ok = isinstance(value, _TYPES[expected])
        if expected in ("integer", "number") and isinstance(value, bool):
            ok = False  # in Python, True is an int; in JSON Schema it is not
        if not ok:
            return [f"{where} must be of type {expected}, got {type(value).__name__} ({value!r})"]

    problems: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{where} must be one of {schema['enum']}, got {value!r}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            problems.append(f"{where} {value!r} does not match the required format {schema['pattern']}")
        if len(value) < schema.get("minLength", 0):
            problems.append(f"{where} is too short: at least {schema['minLength']} characters needed, got {len(value)}")
        if len(value) > schema.get("maxLength", 10**9):
            problems.append(f"{where} is too long: at most {schema['maxLength']} characters allowed")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            problems.append(f"{where} must be >= {schema['minimum']}, got {value}")
        if "maximum" in schema and value > schema["maximum"]:
            problems.append(f"{where} must be <= {schema['maximum']}, got {value}")
    if isinstance(value, list) and "items" in schema:
        for n, item in enumerate(value):
            problems += validate(schema["items"], item, f"{where}[{n}]")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                problems.append(f"missing required field '{name}'")
        for name, item in value.items():
            if name in properties:
                problems += validate(properties[name], item, name if not path else f"{path}.{name}")
            elif schema.get("additionalProperties") is False:
                problems.append(f"unknown field '{name}' (allowed: {sorted(properties)})")
    return problems
