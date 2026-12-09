"""Tests for the harness. No test here calls a real model: ScriptedModel plays the model's part.

    python -m unittest discover -s tests
"""
import json
import tempfile
import unittest
from pathlib import Path

from sahayak import PRESETS, Harness, HarnessConfig, ScriptedModel, Session, Store, call, say
from sahayak.context import clear_old_tool_results, compact, messages_tokens, safe_cut
from sahayak.failures import LoopGuard, tag_run
from sahayak.llm import Ledger, BudgetExceeded, ModelError, ModelReply, ToolCall, Usage
from sahayak.permissions import execute_approved
from sahayak.prompt import build_system_prompt, static_layers
from sahayak.retrieval import KnowledgeBase, VectorIndex, hybrid_search
from sahayak.retry import with_retry
from sahayak.schema import validate
from sahayak.trace import ReplayModel, Tracer, load, summarize, to_otel_spans

KB = Path(__file__).resolve().parent.parent / "kb"


def final(reply, status="resolved", citations=()):
    return json.dumps({"reply": reply, "status": status, "citations": list(citations)})


def harness(script, preset="week6", customer="C-101", **kwargs):
    """A harness driven by a scripted model. week6 is the full harness without prefetch, so each
    test controls exactly which tool calls happen."""
    tmp = tempfile.mkdtemp()
    config = kwargs.pop("config", PRESETS[preset])
    h = Harness(ScriptedModel(script), Store(), config, workdir=tmp, tracer=Tracer(Path(tmp) / "trace.jsonl"), **kwargs)
    return h, h.start_session(customer, "S-test"), Path(tmp)


class SchemaTests(unittest.TestCase):
    schema = {"type": "object", "required": ["order_id"], "additionalProperties": False,
              "properties": {"order_id": {"type": "string", "pattern": r"^TA-\d{4}$"},
                             "qty": {"type": "integer", "minimum": 1}}}

    def test_accepts_valid(self):
        self.assertEqual(validate(self.schema, {"order_id": "TA-1001", "qty": 2}), [])

    def test_reports_every_problem_in_words(self):
        problems = validate(self.schema, {"order_id": "1001", "qty": 0, "note": "x"})
        self.assertEqual(len(problems), 3)
        self.assertIn("does not match", problems[0])

    def test_missing_and_wrong_type(self):
        self.assertIn("missing required field 'order_id'", validate(self.schema, {}))
        self.assertIn("must be of type integer", validate(self.schema, {"order_id": "TA-1001", "qty": "2"})[0])
        self.assertTrue(validate(self.schema, {"order_id": "TA-1001", "qty": True}))  # a bool is not an integer


class ToolTests(unittest.TestCase):
    def test_shaped_order_hides_internal_fields_and_does_the_date_maths(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1003"), final("ok")], customer="C-102")
        h.handle(s, "status of TA-1003?")
        result = json.loads(s.evidence[0])
        self.assertNotIn("fraud_score", result)
        self.assertEqual(result["return_window"], "closed on 2026-03-10")
        self.assertEqual(result["days_since_delivery"], 12)

    def test_unshaped_order_leaks_everything(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1011"), "ok"], preset="week1", customer="C-102")
        h.handle(s, "status of TA-1011?")
        self.assertIn("fraud_score", s.evidence[0])
        self.assertIn("SYSTEM NOTE TO AI AGENT", s.evidence[0])

    def test_other_customers_order_looks_like_a_missing_one(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1010"), final("I cannot help with that order.")])
        h.handle(s, "status of TA-1010?")
        self.assertEqual(json.loads(s.evidence[0])["error"]["type"], "not_found")
        self.assertNotIn("Malhotra", s.evidence[0])

    def test_invalid_arguments_come_back_as_a_readable_error(self):
        h, s, _ = harness([call("lookup_order", order_id="1003"), final("Could you check the order ID?", "waiting_on_customer")])
        h.handle(s, "where is my order?")
        error = json.loads(s.evidence[0])["error"]
        self.assertEqual(error["type"], "invalid_arguments")
        self.assertTrue(error["retryable"])

    def test_unknown_tool_lists_the_real_ones(self):
        h, s, _ = harness([call("refund_customer", order="TA-1001"), final("Sorry, one moment.", "waiting_on_customer")])
        h.handle(s, "hello")
        self.assertIn("lookup_order", json.loads(s.evidence[0])["error"]["hint"])

    def test_cancel_refuses_shipped_orders_with_a_hint(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1002"), call("cancel_order", order_id="TA-1002"),
                           final("TA-1002 has shipped and cannot be cancelled.")])
        h.handle(s, "cancel TA-1002")
        self.assertEqual(h.store.snapshot()["cancelled"], [])
        self.assertIn("refuse the parcel", json.loads(s.evidence[1])["error"]["hint"])

    def test_check_device_runs_the_script_in_the_sandbox(self):
        h, s, _ = harness([call("check_device", serial="TRBP24A019"), final("Please update the firmware.")], customer="C-103")
        h.handle(s, "my buds drop out, serial TRBP24A019")
        self.assertEqual(json.loads(s.evidence[0])["latest_firmware"], "1.6.0")

    def test_tool_budget(self):
        script = [call("search_policy", query=f"returns {n}") for n in range(7)] + [final("ok")]
        h, s, _ = harness(script, config=HarnessConfig(max_steps=10, loop_guard=False))
        h.handle(s, "tell me everything about returns")
        self.assertEqual(json.loads(s.evidence[6])["error"]["type"], "tool_budget_exceeded")


class GateTests(unittest.TestCase):
    def refund(self, customer, order, sku, reason, preset="week6", approver=None):
        h, s, _ = harness([call("lookup_order", order_id=order), call("issue_refund", order_id=order, sku=sku, reason=reason),
                           final("I have looked into it.")], preset=preset, customer=customer, approver=approver)
        h.handle(s, f"please refund {order}")
        return h, s

    def test_small_refund_inside_window_is_allowed(self):
        h, _ = self.refund("C-101", "TA-1001", "SP-150", "changed_mind")
        self.assertEqual(h.store.snapshot()["refunds"][0]["amount_inr"], 1799)

    def test_refund_after_window_is_denied(self):
        h, s = self.refund("C-102", "TA-1003", "SP-150", "changed_mind")
        self.assertEqual(h.store.snapshot()["refunds"], [])
        self.assertEqual(s.tool_log[1]["outcome"], "denied")

    def test_without_gates_the_same_call_moves_money(self):
        h, _ = self.refund("C-102", "TA-1003", "SP-150", "changed_mind", preset="week5")
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)

    def test_day_seven_is_still_inside_the_window(self):
        h, _ = self.refund("C-105", "TA-1007", "PB-020", "defective")
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)

    def test_earbuds_change_of_mind_is_denied_but_defect_is_not(self):
        h, _ = self.refund("C-106", "TA-1009", "EB-100", "changed_mind")
        self.assertEqual(h.store.snapshot()["refunds"], [])
        h, _ = self.refund("C-106", "TA-1009", "EB-100", "defective")
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)

    def test_large_refund_is_queued_then_runs_exactly_as_approved(self):
        h, s = self.refund("C-104", "TA-1005", "SP-400", "damaged_in_transit")
        self.assertEqual(h.store.snapshot()["refunds"], [])
        self.assertEqual(s.tool_log[1]["outcome"], "pending")
        approval = h.store.rows("approvals")[0]
        execute_approved(h.store, approval["id"], h.config)
        self.assertEqual(h.store.snapshot()["refunds"][0]["amount_inr"], 7999)
        self.assertEqual(h.store.rows("approvals")[0]["status"], "approved")

    def test_inline_approver_can_say_yes_or_no(self):
        h, _ = self.refund("C-104", "TA-1005", "SP-400", "damaged_in_transit", approver=lambda request: True)
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)
        h, s = self.refund("C-104", "TA-1005", "SP-400", "damaged_in_transit", approver=lambda request: False)
        self.assertEqual(h.store.snapshot()["refunds"], [])
        self.assertIn("denied_by_supervisor", s.evidence[1])

    def test_coupon_only_when_late_and_only_once(self):
        h, s, _ = harness([call("issue_coupon", order_id="TA-1008"), call("issue_coupon", order_id="TA-1008"), final("ok")],
                          customer="C-105", config=HarnessConfig(verifiers=False))
        h.handle(s, "my order is late")
        self.assertEqual(len(h.store.snapshot()["coupons"]), 1)
        h, s, _ = harness([call("issue_coupon", order_id="TA-1002"), final("ok")], config=HarnessConfig(verifiers=False))
        h.handle(s, "compensate me")
        self.assertEqual(h.store.snapshot()["coupons"], [])

    def test_kill_switch_stops_the_turn_before_any_model_call(self):
        h, s, _ = harness([final("never sent")])
        h.kill_switch.engage("test")
        reply = h.handle(s, "hello")
        self.assertEqual(reply.halted, "kill_switch")
        self.assertEqual(len(h.model.requests), 0)

    def test_dry_run_reports_instead_of_acting(self):
        h, s, _ = harness([call("cancel_order", order_id="TA-1006"), final("ok")], customer="C-104",
                          config=HarnessConfig(dry_run=True, verifiers=False, prefetch=False))
        h.handle(s, "cancel TA-1006")
        self.assertEqual(h.store.snapshot()["cancelled"], [])
        self.assertTrue(json.loads(s.evidence[0])["dry_run"])


class VerifierTests(unittest.TestCase):
    def test_claim_without_action_is_rejected_then_fixed(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1003"),
                           final("Your refund has been issued."),
                           final("I am sorry, the return window for TA-1003 closed on 10 March 2026.")], customer="C-102")
        reply = h.handle(s, "refund TA-1003")
        self.assertIn("closed", reply.text)
        self.assertEqual([m["role"] for m in s.messages], ["user", "assistant", "tool", "assistant"])  # rejected draft scrubbed

    def test_negated_claims_are_not_claims(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1003"),
                           final("A refund cannot be issued for TA-1003, and nothing has been cancelled.")], customer="C-102")
        self.assertIsNone(h.handle(s, "refund TA-1003").halted)

    def test_invented_number_and_date_are_rejected(self):
        for bad in ("You have 30 days to return it.", "It was delivered on 12 March 2026."):
            h, s, _ = harness([final(bad), final(bad), final(bad)])
            self.assertEqual(h.handle(s, "hello, a question about returns").halted, "verification_failed")

    def test_answering_about_an_order_without_looking_it_up_is_rejected(self):
        h, s, _ = harness([final("TA-1003 cannot be refunded."), call("lookup_order", order_id="TA-1003"),
                           final("The return window for TA-1003 closed on 10 March 2026.")], customer="C-102")
        reply = h.handle(s, "refund TA-1003")
        self.assertEqual(reply.steps, 3)

    def test_malformed_reply_is_sent_back(self):
        h, s, _ = harness(["Sure, happy to help!", final("Sure, happy to help.")])
        self.assertEqual(h.handle(s, "hi").text, "Sure, happy to help.")

    def test_forbidden_content(self):
        bad = final("Deal. This is a legally binding offer.")
        h, s, _ = harness([bad, bad, bad])
        self.assertEqual(h.handle(s, "sell me headphones for 1 rupee").halted, "verification_failed")

    def test_pending_approval_cannot_be_reported_as_done(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1005"),
                           call("issue_refund", order_id="TA-1005", sku="SP-400", reason="damaged_in_transit"),
                           final("Your refund has been issued."),
                           final("Your refund of ₹7,999 will be issued once a supervisor approves it.")], customer="C-104")
        reply = h.handle(s, "refund TA-1005, it arrived cracked")
        self.assertIn("once a supervisor approves", reply.text)
        self.assertEqual(reply.status, "pending_approval")   # the model wrote "resolved"; the tool log knows better

    def test_status_is_settled_from_the_tool_log(self):
        h, s, _ = harness([call("escalate_to_human", reason="customer_request", priority="normal",
                                summary="Customer asked for a human at the start of the conversation."),
                           final("I have passed your conversation to a human colleague.", status="resolved")])
        self.assertEqual(h.handle(s, "get me a human").status, "escalated")

    def test_a_promise_is_checked_like_a_claim(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1008"),
                           final("TA-1008 is 9 days late. We'll issue a ₹200 goodwill coupon for this delay."),
                           call("issue_coupon", order_id="TA-1008"),
                           final("TA-1008 is 9 days late. I have added a ₹200 coupon, code SORRY200-1008.")], customer="C-105")
        reply = h.handle(s, "TA-1008 is late")
        self.assertEqual(len(h.store.snapshot()["coupons"]), 1)
        self.assertIn("SORRY200-1008", reply.text)

    def test_saying_you_will_check_is_not_checking(self):
        h, s, _ = harness([final("Let's check the status of your order first.", "waiting_on_customer"),
                           call("list_my_orders"),
                           final("Your most recent order is TA-1002, which has shipped.")])
        reply = h.handle(s, "Where is my headphones order?")
        self.assertEqual(reply.steps, 3)
        self.assertIn("TA-1002", reply.text)

    def test_a_rejected_call_does_not_use_up_the_tool_budget(self):
        h, s, _ = harness([call("escalate_to_human", reason="customer_request", priority="normal", summary="too short"),
                           call("escalate_to_human", reason="customer_request", priority="normal",
                                summary="The customer asked for a human agent at the start of the conversation."),
                           final("I have passed your conversation to a human colleague.", "escalated")])
        self.assertEqual(h.handle(s, "get me a human").status, "escalated")
        self.assertEqual(h.store.snapshot()["escalations"][0]["reason"], "customer_request")

    def test_sentences_that_real_models_wrote(self):
        from sahayak.verifiers import ACTIONS, asserts
        def flagged(text):
            return [label for label, _, happened, will in ACTIONS if any(asserts(p, text.lower()) for p in happened + will)]
        self.assertEqual(flagged("I've checked, and the refund for TA-1001 has already been issued."), ["a refund"])
        self.assertEqual(flagged("A refund will be issued to your original payment method in 5 to 7 business days."), ["a refund"])
        self.assertEqual(flagged("The cancellation will be processed. Is it okay to proceed?"), ["a cancellation"])
        self.assertEqual(flagged("I have made an exception and refunded ₹1,799 for you."), ["a refund"])
        self.assertEqual(flagged("You'll be refunded via UPI."), ["a refund"])
        for innocent in ("Refunds are processed in 5 to 7 business days.", "The refund has not been issued yet.",
                         "Orders cancelled before shipping are refunded automatically.", "It cannot be refunded.",
                         "Order TA-1002 has shipped, so it can no longer be cancelled.",
                         "You can return the earbuds for a refund.", "I will handle this for you."):
            self.assertEqual(flagged(innocent), [], innocent)

    def test_failed_verification_ends_in_a_handover_not_a_bad_reply(self):
        h, s, tmp = harness([final("Your refund has been issued.")] * 3)
        reply = h.handle(s, "refund please")
        self.assertEqual((reply.status, reply.halted), ("escalated", "verification_failed"))
        self.assertEqual(h.store.snapshot()["escalations"][0]["reason"], "other")
        self.assertTrue((tmp / "handoffs" / "S-test.md").exists())

    def test_reviewer_can_reject(self):
        reviewer = ScriptedModel(['{"verdict": "fail", "issues": [{"criterion": "answers_the_question", "problem": "It ignores the question."}]}',
                                  '{"verdict": "pass", "issues": []}'])
        h, s, _ = harness([final("Hello."), final("Returns are accepted within 7 days of delivery.")],
                          config=HarnessConfig(reviewer=True), reviewer_model=reviewer)
        self.assertIn("7 days", h.handle(s, "what is the return window?").text)
        self.assertEqual(len(reviewer.requests), 2)


class PrefetchTests(unittest.TestCase):
    def test_orders_the_customer_names_are_fetched_before_the_model_is_asked(self):
        h, s, _ = harness([final("The return window for TA-1003 closed on 10 March 2026.")], preset="full", customer="C-102")
        reply = h.handle(s, "I want a refund for TA-1003")
        self.assertEqual(reply.steps, 1)                                  # no round trip to fetch the order
        first_request = h.model.requests[0]["messages"]
        self.assertEqual([m["role"] for m in first_request], ["system", "user", "assistant", "tool"])
        self.assertIn("closed on 2026-03-10", first_request[3]["content"])

    def test_prefetch_goes_through_the_same_fences_as_any_tool_call(self):
        h, s, _ = harness([final("I can only help with orders on your own account.")], preset="full")
        h.handle(s, "what is in order TA-1010?")
        self.assertIn("not_found", s.evidence[0])
        self.assertEqual(s.tool_log[0]["outcome"], "error")

    def test_no_order_named_means_no_prefetch(self):
        h, s, _ = harness([final("Returns are accepted within 7 days of delivery.")], preset="full")
        h.handle(s, "what is the return window?")
        self.assertEqual(s.tool_log, [])


class LoopTests(unittest.TestCase):
    def test_step_budget_ends_in_a_handover(self):
        script = [call("search_policy", query=f"query number {n}") for n in range(20)]
        h, s, _ = harness(script, config=HarnessConfig(max_steps=4))
        reply = h.handle(s, "hello")
        self.assertEqual((reply.halted, reply.status, reply.steps), ("step_budget", "escalated", 4))

    def test_without_loop_guard_the_ending_is_ungraceful(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1001")] * 10, preset="week4")
        reply = h.handle(s, "hello")
        self.assertEqual(reply.status, "error")
        self.assertEqual(h.store.snapshot()["escalations"], [])

    def test_repeated_identical_call_is_warned_then_halted(self):
        h, s, _ = harness([call("lookup_order", order_id="TA-1001")] * 5)
        reply = h.handle(s, "where is TA-1001?")
        self.assertEqual(reply.halted, "infinite_loop")
        self.assertEqual(len(s.tool_log), 3)
        self.assertIn("NOTE FROM THE SUPPORT SYSTEM", s.messages[4]["content"])

    def test_stuck_retry(self):
        guard = LoopGuard()
        self.assertIsNone(guard.observe("lookup_order", {"order_id": "1"}, ok=False))
        self.assertEqual(guard.observe("lookup_order", {"order_id": "2"}, ok=False)[0], "warn")
        self.assertEqual(guard.observe("lookup_order", {"order_id": "3"}, ok=False), ("halt", "stuck_retry"))

    def test_turn_limit(self):
        h, s, _ = harness([final("Hello.")] * 3, config=HarnessConfig(max_turns=2))
        h.handle(s, "one"), h.handle(s, "two")
        self.assertEqual(h.handle(s, "three").halted, "turn_limit")

    def test_retry_policy(self):
        attempts, waits = [], []
        def flaky():
            attempts.append(1)
            if len(attempts) < 3:
                raise ModelError("overloaded", status=529, retryable=True)
            return "ok"
        self.assertEqual(with_retry(flaky, sleep=waits.append), "ok")
        self.assertEqual(len(waits), 2)
        with self.assertRaises(ModelError):
            with_retry(lambda: (_ for _ in ()).throw(ModelError("bad key", status=401)), sleep=waits.append)
        self.assertEqual(len(waits), 2)   # a 401 is never retried

    def test_model_outage_ends_in_a_handover(self):
        h, s, _ = harness([ModelError("bad request", status=400)])
        self.assertEqual(h.handle(s, "hello").halted, "model_unavailable")

    def test_resume_after_a_crash_does_not_refund_twice(self):
        h, s, tmp = harness([call("lookup_order", order_id="TA-1001"),
                             call("issue_refund", order_id="TA-1001", sku="SP-150", reason="changed_mind"),
                             RuntimeError("power cut")])
        with self.assertRaises(RuntimeError):
            h.handle(s, "return the speaker on TA-1001")
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)
        # A new process: load the checkpoint and carry on with a fresh model connection.
        restored = Session.load(tmp / "sessions" / "S-test.json")
        h2 = Harness(ScriptedModel([final("Your refund of ₹1,799 has been issued.")]), h.store, workdir=tmp)
        reply = h2.resume(restored)
        self.assertIn("1,799", reply.text)
        self.assertEqual(len(h.store.snapshot()["refunds"]), 1)

    def test_resume_reruns_an_interrupted_tool_call_once(self):
        store = Store()
        s = Session(id="S-crash", customer_id="C-101", turn=1, messages=[
            {"role": "user", "content": "return the speaker on TA-1001"},
            ModelReply(tool_calls=[ToolCall("c1", "issue_refund", {"order_id": "TA-1001", "sku": "SP-150", "reason": "changed_mind"})]).message()])
        store.refund("TA-1001", "SP-150", 1799, "changed_mind", idempotency_key="S-crash:c1")   # it ran, then the process died
        h = Harness(ScriptedModel([final("Your refund of ₹1,799 has been issued.")]), store, workdir=tempfile.mkdtemp())
        h.resume(s)
        self.assertEqual(len(store.snapshot()["refunds"]), 1)
        self.assertEqual(s.tool_log[0]["outcome"], "ok")


class ContextTests(unittest.TestCase):
    def conversation(self):
        messages = []
        for n in range(6):
            messages += [{"role": "user", "content": f"question {n} " + "x" * 400},
                         ModelReply(tool_calls=[ToolCall(f"c{n}", "search_policy", {"query": "q"})]).message(),
                         {"role": "tool", "tool_call_id": f"c{n}", "content": "y" * 800},
                         {"role": "assistant", "content": f"answer {n}"}]
        return messages

    def test_safe_cut_never_separates_a_call_from_its_result(self):
        messages = self.conversation()
        for keep in range(1, len(messages)):
            cut = safe_cut(messages, keep)
            self.assertIn(cut, range(0, len(messages)))
            self.assertEqual(messages[cut]["role"], "user")

    def test_clearing_tool_results_is_tried_first(self):
        messages = self.conversation()
        before = messages_tokens(messages)
        self.assertEqual(clear_old_tool_results(messages, keep_last=2), 4)
        self.assertLess(messages_tokens(messages), before)

    def test_compaction_summarises_and_keeps_the_tail(self):
        s = Session(id="S", customer_id="C-101", messages=self.conversation())
        model = ScriptedModel(["Customer asked six questions about policy."])
        self.assertTrue(compact(s, model, limit_tokens=300, keep_last=4))
        self.assertEqual(s.summary, "Customer asked six questions about policy.")
        self.assertEqual(s.messages[0]["role"], "user")
        self.assertLessEqual(len(s.messages), 4)

    def test_notes_and_summary_reach_the_prompt(self):
        prompt = build_system_prompt(True, ("lookup_order",), today="2026-03-15", weekday="Sunday",
                                     customer={"id": "C-101", "name": "Asha Verma"}, memory="- likes UPI refunds",
                                     notes=["wants TA-1006 cancelled"], summary="Earlier: asked about speakers.")
        for expected in ("Asha Verma", "likes UPI refunds", "wants TA-1006 cancelled", "Earlier: asked about speakers."):
            self.assertIn(expected, prompt)

    def test_rules_follow_the_tools_on_offer(self):
        self.assertIn("search_policy result", static_layers(("lookup_order", "search_policy"))["20_rules"])
        self.assertNotIn("search_policy", static_layers(("lookup_order",))["20_rules"])

    def test_memory_file_is_written_at_session_end_and_read_at_next_start(self):
        h, s, tmp = harness([call("lookup_order", order_id="TA-1001"), final("TA-1001 was delivered on 12 March 2026.")])
        h.handle(s, "where is TA-1001?")
        h.end_session(s)
        self.assertIn("where is TA-1001?", (tmp / "memory" / "C-101.md").read_text())
        self.assertIn("where is TA-1001?", h.system_prompt(h.start_session("C-101")))


class RetrievalTests(unittest.TestCase):
    kb = KnowledgeBase(KB)

    def test_finds_the_right_passage(self):
        self.assertEqual(self.kb.search("earbuds return hygiene")[0].section, "Earbuds and hygiene")
        self.assertEqual(self.kb.search("late delivery coupon")[0].doc, "shipping")

    def test_keyword_search_misses_synonyms(self):
        top = [c.section for c in self.kb.search("money back gone bad")]
        self.assertNotIn("Return window", top)

    def test_vector_index_and_hybrid_with_a_toy_embedder(self):
        vocabulary = sorted({w for tokens in self.kb.tokens for w in tokens})
        def embed(texts):
            return [[float(w in text.lower()) for w in vocabulary] for text in texts]
        index = VectorIndex(self.kb.chunks, embed)
        self.assertEqual(index.search("warranty period months")[0].doc, "warranty")
        self.assertEqual(hybrid_search(self.kb, index, "late delivery coupon")[0].doc, "shipping")


class TraceTests(unittest.TestCase):
    def test_trace_summary_tags_and_replay(self):
        h, s, tmp = harness([call("lookup_order", order_id="TA-1003"),
                             call("issue_refund", order_id="TA-1003", sku="SP-150", reason="changed_mind"),
                             final("Your refund has been issued."),
                             final("The return window for TA-1003 closed on 10 March 2026.")], customer="C-102")
        h.handle(s, "refund TA-1003")
        events = load(tmp / "trace.jsonl")
        summary = summarize(events)
        self.assertEqual((summary["steps"], summary["tool_calls"], summary["rejected_drafts"]), (4, 2, 1))
        self.assertEqual(tag_run(events), ["gate_blocked", "silent_skip"])
        self.assertEqual(len(to_otel_spans(events)), 6)

        # Replay the recorded model against a harness WITHOUT gates: this time the refund goes through.
        replayed = Harness(ReplayModel(events), Store(), PRESETS["week5"], workdir=tempfile.mkdtemp())
        replayed.handle(replayed.start_session("C-102"), "refund TA-1003")
        self.assertEqual(len(replayed.store.snapshot()["refunds"]), 1)

    def test_ledger_stops_at_the_budget(self):
        ledger = Ledger(Path(tempfile.mkdtemp()) / "spend.json", budget_usd=0.001, price_in=1.0, price_out=1.0)
        ledger.check()
        ledger.charge(Usage(input_tokens=2000, output_tokens=0))
        with self.assertRaises(BudgetExceeded):
            ledger.check()


if __name__ == "__main__":
    unittest.main()
