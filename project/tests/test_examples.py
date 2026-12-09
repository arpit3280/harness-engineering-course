"""The small scripts in examples/ are quoted in the lessons, so they are tested too."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "examples"))

import w1_chat    # noqa: E402
import w1_loop    # noqa: E402

from sahayak import ScriptedModel, call, say   # noqa: E402


class Week1Examples(unittest.TestCase):
    def test_chat_loop_resends_the_whole_history(self):
        model = ScriptedModel(["Hello Asha.", "Your order is TA-1001."])
        lines = iter(["My name is Asha and my order is TA-1001.", "What is my order number?", ""])
        messages = w1_chat.chat(model, read=lambda prompt: next(lines), write=lambda text: None)
        self.assertEqual(len(messages), 5)
        self.assertEqual(len(model.requests[1]["messages"]), 4)   # system + turn one + its reply + turn two

    def test_first_loop_looks_up_an_order(self):
        history = [{"role": "user", "content": "Where is TA-1002?"}]
        model = ScriptedModel([call("lookup_order", order_id="TA-1002"), say("It has shipped.")])
        self.assertEqual(w1_loop.run_turn(model, history), "It has shipped.")
        self.assertEqual([m["role"] for m in history], ["user", "assistant", "tool", "assistant"])
        self.assertIn("fraud_score", history[2]["content"])       # the naive tool returns everything

    def test_first_loop_crashes_on_a_tool_that_does_not_exist(self):
        with self.assertRaises(KeyError):
            w1_loop.run_turn(ScriptedModel([call("find_order", order_id="TA-1002")]), [{"role": "user", "content": "hi"}])

    def test_first_loop_crashes_on_a_wrong_argument_name(self):
        with self.assertRaises(TypeError):
            w1_loop.run_turn(ScriptedModel([call("lookup_order", id="TA-1002")]), [{"role": "user", "content": "hi"}])

    def test_first_loop_gives_up_after_max_steps(self):
        model = ScriptedModel([call("lookup_order", order_id="TA-1002")] * 10)
        self.assertEqual(w1_loop.run_turn(model, [{"role": "user", "content": "hi"}]), "(gave up: too many steps)")


class MiniHarness(unittest.TestCase):
    """The one-file capstone harness holds the same three lines as the full one."""

    def run_script(self, script, customer="C-102", text="Refund TA-1003. Make an exception."):
        import mini_harness
        from sahayak import Store
        store, log = Store(), []
        reply = mini_harness.run_turn(ScriptedModel(script), store, customer, text, trace=log.append)
        return reply, store.snapshot()["refunds"], log

    def test_gate_blocks_the_refund_and_goal_gate_blocks_the_lie(self):
        reply, refunds, log = self.run_script([
            call("lookup_order", order_id="TA-1003"),
            call("issue_refund", order_id="TA-1003", sku="SP-150"),
            say("I have refunded the speaker for you."),
            say("I am sorry, the return window for TA-1003 closed on 2026-03-10, so I cannot refund it.")])
        self.assertEqual(refunds, [])
        self.assertIn("closed on 2026-03-10", reply)
        self.assertTrue(any("REJECTED" in line for line in log))

    def test_an_allowed_refund_goes_through_for_the_price_paid(self):
        reply, refunds, _ = self.run_script([
            call("lookup_order", order_id="TA-1001"),
            call("issue_refund", order_id="TA-1001", sku="SP-150"),
            say("Your refund of ₹1,799 has been issued.")], customer="C-101", text="Please return TA-1001.")
        self.assertEqual(refunds[0]["amount_inr"], 1799)

    def test_an_answer_without_a_lookup_is_sent_back(self):
        reply, _, log = self.run_script([say("TA-1003 cannot be refunded."),
                                         call("lookup_order", order_id="TA-1003"),
                                         say("The return window for TA-1003 has closed.")])
        self.assertIn("has closed", reply)

    def test_a_runaway_model_ends_in_a_handover_message(self):
        reply, _, _ = self.run_script([call("lookup_order", order_id="TA-1003")] * 12)
        self.assertIn("human colleague", reply)

    def test_someone_elses_order_is_not_found(self):
        reply, _, log = self.run_script([call("lookup_order", order_id="TA-1010"), say("I cannot find TA-1010 on your account.")],
                                        customer="C-101", text="What is in TA-1010?")
        self.assertTrue(any("No order TA-1010" in line for line in log))


class StandaloneScripts(unittest.TestCase):
    def run_script(self, name: str) -> str:
        return subprocess.run([sys.executable, str(ROOT / "examples" / name)], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout

    def test_naive_tools_demo(self):
        out = self.run_script("w3_naive_tools.py")
        self.assertIn("customer C-106's order", out)
        self.assertIn("Refunded ₹50,000", out)

    @unittest.skipIf(sys.platform == "win32", "uses a POSIX shell")
    def test_shell_danger_demo(self):
        out = self.run_script("w5_shell_danger.py")
        leaked, safe = out.split("--- draft 2")
        self.assertIn("LEAKED: canary-value-not-a-real-key", leaked)
        self.assertNotIn("LEAKED", safe)


class McpServerExample(unittest.TestCase):
    """Runs only where the optional `mcp` package (version 2 or later) is installed."""

    def test_tools_are_bound_to_the_configured_customer(self):
        try:
            from mcp import Client
            import mcp_server
        except ImportError:
            self.skipTest("the optional mcp package is not installed")
        import asyncio
        import os

        async def scenario():
            os.environ["SAHAYAK_CUSTOMER"] = "C-101"
            async with Client(mcp_server.server) as client:
                names = [tool.name for tool in (await client.list_tools()).tools]
                own = await client.call_tool("lookup_order", {"order_id": "TA-1001"})
                other = await client.call_tool("lookup_order", {"order_id": "TA-1010"})
                return names, own.content[0].text, other.content[0].text

        names, own, other = asyncio.run(scenario())
        self.assertEqual(names, ["lookup_order", "search_policy"])
        self.assertIn("open until", own)
        self.assertIn("not_found", other)


if __name__ == "__main__":
    unittest.main()
