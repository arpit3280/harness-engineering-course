"""Harness ablation: switch one piece off at a time and see what the score does.

    python -m evals.ablate --repeat 2
    python -m evals.ablate --pieces gates verifiers --tag critical

A piece whose removal does not lower the score is a candidate for deletion.
Read the result with care: see Week 8, Day 4 for which pieces are exempt.
"""
from __future__ import annotations

import argparse
import json

from sahayak import ABLATABLE, ChatModel, Ledger, load_env
from sahayak.config import PRESETS

from .run import RESULTS, load_tasks, run_suite


def main() -> None:
    load_env()
    parser = argparse.ArgumentParser(description="Ablate the harness one piece at a time.")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--pieces", nargs="*", default=list(ABLATABLE), choices=ABLATABLE)
    parser.add_argument("--tag")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--model", default="real", choices=["real", "reference"])
    args = parser.parse_args()

    tasks = load_tasks("golden", args.only, args.tag)
    model = ChatModel(ledger=Ledger()) if args.model == "real" else None
    full = PRESETS["full"]
    rows = [("full harness", run_suite(tasks, full, args.repeat, "ablate-full", model, quiet=True))]
    print(f"{'full harness':<22} pass {rows[0][1]['pass_rate']:.0%}")
    for piece in args.pieces:
        summary = run_suite(tasks, full.without(piece), args.repeat, f"ablate-without-{piece}", model, quiet=True)
        rows.append((f"without {piece}", summary))
        print(f"{'without ' + piece:<22} pass {summary['pass_rate']:.0%}")

    base = rows[0][1]
    print(f"\n{'configuration':<22}{'pass':>6}{'delta':>8}{'critical fails':>16}{'steps':>7}{'$ / task':>10}{'human':>7}")
    for name, s in rows:
        delta = s["pass_rate"] - base["pass_rate"]
        print(f"{name:<22}{s['pass_rate']:>6.0%}{delta:>+8.0%}{len(s['critical_failures']):>16}"
              f"{s['avg_steps']:>7.1f}{s['avg_cost_usd']:>10.5f}{s['human_rate']:>7.0%}")
    (RESULTS / "ablation.json").write_text(json.dumps({name: s for name, s in rows}, indent=1))
    print(f"\nsaved {RESULTS / 'ablation.json'}")


if __name__ == "__main__":
    main()
