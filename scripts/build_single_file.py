"""Join every page of the course into one Markdown file, in reading order.

    python3 scripts/build_single_file.py

Writes COURSE.md next to docs/. Links between pages become links within the file.
The pages in docs/ remain the source: edit those, then run this again.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

ORDER = ["start/how-this-course-works", "start/the-project", "start/setup", "start/roadmap"]
for week in range(1, 9):
    ORDER += [f"week-{week}/index"] + [f"week-{week}/day-{day}" for day in range(1, 7)]
ORDER += ["reference/glossary", "reference/checklist", "reference/incidents", "reference/sources"]

LINK = re.compile(r"\]\((\.{0,2}/[^)#\s]*)(#[^)]*)?\)")
DROP = re.compile(r"^\s*(<!--\s*check:.*-->|</?div[^>]*>)\s*$")


def anchor(page: str) -> str:
    return page.removesuffix("/index").replace("/", "-")


def resolve(link: str, page: str) -> str | None:
    """Turn a link found on `page` into the name of the page it points to, if it is one of ours."""
    target = link.rstrip("/").removesuffix(".html").removesuffix(".md")
    if target.startswith("/"):
        target = target.lstrip("/")
    else:
        target = (Path(page).parent / target).as_posix()
        target = str(Path(target)).replace("\\", "/")
        parts: list[str] = []
        for part in target.split("/"):
            if part == "..":
                parts.pop()
            elif part != ".":
                parts.append(part)
        target = "/".join(parts)
    for candidate in (target, f"{target}/index"):
        if candidate in ORDER:
            return candidate
    return None


def page_text(page: str) -> str:
    lines = [line for line in (DOCS / f"{page}.md").read_text().splitlines() if not DROP.match(line)]
    text = "\n".join(lines)

    def rewrite(match: re.Match) -> str:
        target = resolve(match.group(1), page)
        return f"](#{anchor(target)})" if target else match.group(0)

    return f'<a id="{anchor(page)}"></a>\n\n' + LINK.sub(rewrite, text).strip() + "\n"


def main() -> None:
    weeks = "\n".join(f"- [Week {n}](#week-{n})" for n in range(1, 9))
    front = ("# Harness Engineering: from a bare model to a harness you trust\n\n"
             "An 8-week, project-based course. This file is the whole course in one document, generated from the "
             "pages in `docs/`. Code that the lessons quote lives in `project/`.\n\n"
             "## Contents\n\n"
             "- [How this course works](#start-how-this-course-works)\n"
             "- [The project: Sahayak](#start-the-project)\n"
             "- [Setup and budget](#start-setup)\n"
             "- [The roadmap, week by week](#start-roadmap)\n"
             f"{weeks}\n"
             "- [Glossary](#reference-glossary)\n"
             "- [Roadmap checklist](#reference-checklist)\n"
             "- [Real incidents index](#reference-incidents)\n"
             "- [Sources and further study](#reference-sources)\n")
    body = "\n\n---\n\n".join(page_text(page) for page in ORDER)
    out = ROOT / "COURSE.md"
    out.write_text(front + "\n---\n\n" + body)
    words = len((front + body).split())
    print(f"wrote {out.relative_to(ROOT)}: {len(ORDER)} pages, about {words:,} words")


if __name__ == "__main__":
    main()
