"""A dashboard in one HTML file, and alerts as plain rules over the same numbers."""
from __future__ import annotations

import html
from collections import Counter
from pathlib import Path

from . import trace
from .failures import tag_run


def collect(trace_dir: str | Path) -> list[dict]:
    """One row per trace file: the summary numbers plus failure tags."""
    rows = []
    for path in sorted(Path(trace_dir).glob("*.jsonl")):
        events = trace.load(path)
        if events:
            rows.append({"run": path.stem, **trace.summarize(events), "tags": tag_run(events)})
    return rows


def alerts(rows: list[dict], max_cost_usd: float = 0.02, max_steps: int = 12, max_halt_rate: float = 0.2) -> list[str]:
    """Each alert is a threshold someone chose on purpose. Start with few, and make each one actionable."""
    if not rows:
        return []
    fired = []
    for row in rows:
        if row["cost_usd"] > max_cost_usd:
            fired.append(f"{row['run']}: cost ${row['cost_usd']:.4f} is above ${max_cost_usd}")
        if row["steps"] > max_steps:
            fired.append(f"{row['run']}: {row['steps']} model calls is above {max_steps}")
    halted = sum(1 for r in rows if r["halts"]) / len(rows)
    if halted > max_halt_rate:
        fired.append(f"{halted:.0%} of runs were halted by the harness (threshold {max_halt_rate:.0%})")
    return fired


def build(trace_dir: str | Path, out: str | Path) -> Path:
    rows = collect(trace_dir)
    tags = Counter(tag for r in rows for tag in r["tags"])
    total_cost = sum(r["cost_usd"] for r in rows)
    cards = [("Runs", len(rows)), ("Total cost", f"${total_cost:.4f}"),
             ("Avg steps", f"{sum(r['steps'] for r in rows) / max(len(rows), 1):.1f}"),
             ("Halted by harness", sum(1 for r in rows if r["halts"])),
             ("Rejected drafts", sum(r["rejected_drafts"] for r in rows))]
    body = ["<h1>Sahayak runs</h1>", "<div class=cards>"]
    body += [f"<div class=card><b>{html.escape(str(v))}</b><span>{k}</span></div>" for k, v in cards]
    body += ["</div>", "<h2>Alerts</h2>", "<ul>"]
    body += [f"<li class=alert>{html.escape(a)}</li>" for a in alerts(rows)] or ["<li>none</li>"]
    body += ["</ul>", "<h2>Failure tags</h2>", "<ul>"]
    body += [f"<li>{html.escape(t)}: {n}</li>" for t, n in tags.most_common()] or ["<li>none</li>"]
    body += ["</ul>", "<h2>Runs</h2>", "<table><tr><th>run<th>status<th>steps<th>tools<th>tokens in<th>tokens out"
             "<th>cost<th>seconds<th>tags</tr>"]
    for r in rows:
        body.append(f"<tr><td>{html.escape(r['run'])}<td>{r['final_status']}<td>{r['steps']}<td>{r['tool_calls']}"
                    f"<td>{r['input_tokens']}<td>{r['output_tokens']}<td>${r['cost_usd']:.4f}<td>{r['wall_seconds']}"
                    f"<td>{html.escape(', '.join(r['tags'] + r['halts']))}</tr>")
    body.append("</table>")
    style = ("body{font:15px system-ui;margin:2rem;color:#222}table{border-collapse:collapse}"
             "td,th{border-bottom:1px solid #ddd;padding:.35rem .7rem;text-align:left}"
             ".cards{display:flex;gap:1rem;flex-wrap:wrap}.card{border:1px solid #ddd;border-radius:8px;padding:.8rem 1.2rem}"
             ".card b{display:block;font-size:1.5rem}.alert{color:#b00020}")
    out = Path(out)
    out.write_text(f"<!doctype html><meta charset=utf-8><title>Sahayak runs</title><style>{style}</style>{''.join(body)}")
    return out
