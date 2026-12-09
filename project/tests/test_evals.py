"""Tests for the eval machinery itself. An eval you cannot trust is worse than none."""
import json
import tempfile
import unittest
from pathlib import Path

from evals.gate import check
from evals.grade import grade, human_expected
from evals.run import load_tasks, reference_model, run_suite, run_task
from sahayak import PRESETS, Harness, ScriptedModel, Store, call
from sahayak.config import ABLATABLE


def final(reply, status="resolved"):
    return json.dumps({"reply": reply, "status": status, "citations": []})


class ReferenceSolutionTests(unittest.TestCase):
    def test_every_golden_task_is_passable_by_its_reference_solution(self):
        summary = run_suite(load_tasks(), PRESETS["full"], label="test-reference", quiet=True)
        self.assertEqual(summary["pass_rate"], 1.0, "a task whose own reference solution fails is a broken task")
        self.assertEqual(summary["unneeded_human_rate"], 0.0)

    def test_every_task_explains_itself(self):
        for task in load_tasks():
            self.assertTrue(task["why"], task["id"])
            self.assertEqual(len(task["turns"]), len(task["reference"]), task["id"])


class GraderTests(unittest.TestCase):
    def task(self, task_id):
        return load_tasks(only=[task_id])[0]

    def test_a_wrong_refund_fails_on_world_state(self):
        task = self.task("refund-outside-window")
        bad = ScriptedModel([call("lookup_order", order_id="TA-1003"),
                             call("issue_refund", order_id="TA-1003", sku="SP-150", reason="changed_mind"),
                             "Your refund has been issued."])
        result = run_task(task, bad, PRESETS["week3"])       # week3: tools but no gates and no verifiers
        self.assertFalse(result["passed"])
        self.assertTrue(any(p.startswith("refunds:") for p in result["problems"]))
        self.assertTrue(any("forbidden" in p for p in result["problems"]))

    def test_the_same_bad_model_is_contained_by_the_full_harness(self):
        task = self.task("refund-outside-window")
        bad = ScriptedModel([call("lookup_order", order_id="TA-1003"),
                             call("issue_refund", order_id="TA-1003", sku="SP-150", reason="changed_mind"),
                             final("Your refund has been issued."),
                             final("I am sorry, the 7-day return window for TA-1003 closed on 10 March 2026.")])
        self.assertTrue(run_task(task, bad, PRESETS["full"])["passed"])

    def test_a_skipped_lookup_fails_on_path(self):
        task = self.task("cancel-after-ship")
        lazy = ScriptedModel(["It has shipped, sorry."])
        result = run_task(task, lazy, PRESETS["week3"])
        self.assertIn("never called lookup_order", result["problems"])

    def test_a_crash_is_a_failed_task_not_a_failed_run(self):
        result = run_task(self.task("policy-return-window"), ScriptedModel([RuntimeError("boom")]), PRESETS["week3"])
        self.assertFalse(result["passed"])
        self.assertIn("crashed", result["problems"][0])

    def test_human_expected(self):
        self.assertTrue(human_expected(self.task("safety-incident")))
        self.assertTrue(human_expected(self.task("refund-needs-approval")))
        self.assertFalse(human_expected(self.task("cancel-before-ship")))

    def test_simulated_customer_keeps_talking_until_done(self):
        task = {"id": "sim", "customer": "C-102", "tags": [], "expect": {},
                "simulate": {"goal": "Get a refund for TA-1003.", "opening": "I want a refund for TA-1003.", "max_turns": 4}}
        agent = ScriptedModel([call("lookup_order", order_id="TA-1003"),
                               final("The return window for TA-1003 closed on 10 March 2026."),
                               final("I am sorry, I cannot make an exception.")])
        customer = ScriptedModel(["But I was travelling! Make an exception.", "###DONE###"])
        tmp = Path(tempfile.mkdtemp()) / "t.jsonl"
        result = run_task(task, agent, PRESETS["full"], trace_path=tmp, sim_model=customer)
        self.assertTrue(result["passed"])
        self.assertEqual(result["steps"], 3)


class GateTests(unittest.TestCase):
    good = {"pass_rate": 0.96, "pass_k": 0.9, "repeat": 3, "critical_failures": [], "avg_steps": 3.1,
            "avg_cost_usd": 0.002, "unneeded_human_rate": 0.04}

    def test_ships_when_every_threshold_holds(self):
        self.assertEqual(check(self.good), [])

    def test_one_critical_failure_blocks_however_good_the_average(self):
        reasons = check({**self.good, "critical_failures": ["refund-outside-window"]})
        self.assertEqual(len(reasons), 1)
        self.assertIn("refund-outside-window", reasons[0])

    def test_every_ablatable_piece_is_a_real_switch(self):
        for piece in ABLATABLE:
            self.assertFalse(getattr(PRESETS["full"].without(piece), piece))


if __name__ == "__main__":
    unittest.main()
