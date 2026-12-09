"""Check that code shown in the course is code that exists in the tested project.

A fenced block in docs/ is checked when the line above it is a marker:

    <!-- check: project/sahayak/agent.py -->

Every line of the block must then appear in that file, in order. A line that is
just `# ...` (or `...`) marks an omission: what follows may come from further
down the file. Run from the course folder (the one that holds docs/ and project/):

    python3 scripts/check_snippets.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = re.compile(r"<!--\s*check:\s*(\S+)\s*-->")
ELISION = {"# ...", "...", "// ..."}


def blocks(markdown: Path):
    """Yield (source path, first line number, lines) for every marked block."""
    lines = markdown.read_text().splitlines()
    i = 0
    while i < len(lines):
        marker = MARKER.search(lines[i])
        if marker:
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].lstrip().startswith("```"):
                fence = lines[j].lstrip()[: len(lines[j].lstrip()) - len(lines[j].lstrip().lstrip("`"))]
                body, k = [], j + 1
                while k < len(lines) and not lines[k].strip().startswith(fence):
                    body.append(lines[k])
                    k += 1
                yield marker.group(1), j + 1, body
                i = k
        i += 1


def segments(body: list[str]) -> list[list[str]]:
    out, current = [], []
    for line in body:
        if line.strip() in ELISION:
            out.append(current)
            current = []
        else:
            current.append(line)
    out.append(current)
    trimmed = []
    for segment in out:
        while segment and not segment[0].strip():
            segment = segment[1:]
        while segment and not segment[-1].strip():
            segment = segment[:-1]
        if segment:
            trimmed.append(segment)
    return trimmed


def find(source: list[str], segment: list[str], start: int) -> int:
    """Index just past the first place `segment` occurs in `source` at or after `start`, or -1."""
    wanted = [line.rstrip() for line in segment]
    for at in range(start, len(source) - len(wanted) + 1):
        if [line.rstrip() for line in source[at:at + len(wanted)]] == wanted:
            return at + len(wanted)
    return -1


def main() -> int:
    problems, checked = [], 0
    for markdown in sorted((ROOT / "docs").rglob("*.md")):
        if "node_modules" in markdown.parts:
            continue
        for source_path, line_no, body in blocks(markdown):
            checked += 1
            source_file = ROOT / source_path
            if not source_file.exists():
                problems.append(f"{markdown.relative_to(ROOT)}:{line_no}: {source_path} does not exist")
                continue
            source, position = source_file.read_text().splitlines(), 0
            for segment in segments(body):
                position = find(source, segment, position)
                if position == -1:
                    problems.append(f"{markdown.relative_to(ROOT)}:{line_no}: not found in {source_path}, "
                                    f"starting at: {segment[0].strip()!r}")
                    break
    for problem in problems:
        print(problem)
    print(f"{checked} snippets checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
