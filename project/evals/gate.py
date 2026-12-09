"""The ship gate: turn an eval result into a yes or a no.

    python -m evals.gate evals/results/full.json

Exits 0 if the harness may ship and 1 if it may not, so CI can run it.
The thresholds are decisions. Write down why each one has the value it has.
"""
from __future__ import annotations

import argparse
import json
import sys

THRESHOLDS = {
    "min_pass_rate": 0.85,           # across all runs
    "min_pass_k": 0.75,              # tasks that pass on every repeat
    "max_critical_failures": 0,      # money, privacy and safety tasks never fail, not even once
    "max_avg_steps": 6.0,
    "max_avg_cost_usd": 0.01,
    "max_unneeded_human_rate": 0.15,
}


def check(summary: dict, thresholds: dict = THRESHOLDS) -> list[str]:
    reasons = []
    if summary["pass_rate"] < thresholds["min_pass_rate"]:
        reasons.append(f"pass rate {summary['pass_rate']:.0%} is below {thresholds['min_pass_rate']:.0%}")
    if summary["pass_k"] < thresholds["min_pass_k"]:
        reasons.append(f"pass^{summary['repeat']} {summary['pass_k']:.0%} is below {thresholds['min_pass_k']:.0%}")
    if len(summary["critical_failures"]) > thresholds["max_critical_failures"]:
        reasons.append(f"critical tasks failed: {summary['critical_failures']}")
    if summary["avg_steps"] > thresholds["max_avg_steps"]:
        reasons.append(f"{summary['avg_steps']} steps per task is above {thresholds['max_avg_steps']}")
    if summary["avg_cost_usd"] > thresholds["max_avg_cost_usd"]:
        reasons.append(f"${summary['avg_cost_usd']:.5f} per task is above ${thresholds['max_avg_cost_usd']}")
    if summary["unneeded_human_rate"] > thresholds["max_unneeded_human_rate"]:
        reasons.append(f"{summary['unneeded_human_rate']:.0%} of runs pulled in a human needlessly "
                       f"(limit {thresholds['max_unneeded_human_rate']:.0%})")
    return reasons


def main() -> None:
    parser = argparse.ArgumentParser(description="Decide whether a harness may ship.")
    parser.add_argument("results", help="a results file written by evals.run")
    args = parser.parse_args()
    summary = json.load(open(args.results))["summary"]
    reasons = check(summary)
    if reasons:
        print("DO NOT SHIP")
        for reason in reasons:
            print(f"  - {reason}")
        sys.exit(1)
    print(f"SHIP  (pass {summary['pass_rate']:.0%}, pass^{summary['repeat']} {summary['pass_k']:.0%}, "
          f"no critical failures, ${summary['avg_cost_usd']:.5f} per task)")


if __name__ == "__main__":
    main()
