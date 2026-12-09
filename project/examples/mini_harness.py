"""Capstone reference. A whole harness in one file: a loop, two tools bound to the customer,
one permission rule, one goal gate, a step budget, a graceful ending, and a trace.

    python examples/mini_harness.py C-102 "I want a refund for order TA-1003, I don't use the speaker."

Write your own before you read this one.
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak import ChatModel, Ledger, Store, load_env

PROMPT = """You are the support agent for Tarang Audio. You help the signed-in customer with their own orders.
- Look up an order before saying anything about it.
- Returns are accepted within 7 days of delivery. After that, no refund.
- Never say something was done unless the tool call for it succeeded.
When you have finished, answer the customer in plain text."""


# ---- connect: two tools, bound to the customer by the harness ----------------------------------
def lookup_order(store, customer, order_id):
    order = store.order(order_id)
    if not order or order["customer_id"] != customer:
        return {"error": f"No order {order_id} on this account."}
    closes = date.fromisoformat(order["delivered_on"]) + timedelta(days=7) if order["delivered_on"] else None
    return {"order_id": order_id, "status": order["status"], "delivered_on": order["delivered_on"],
            "items": [{"sku": i["sku"], "name": i["name"], "price_inr": i["unit_price_inr"]} for i in order["items"]],
            "return_window": "not delivered" if not closes else
            f"open until {closes}" if store.today <= closes else f"closed on {closes}"}


def issue_refund(store, customer, order_id, sku):
    order = store.order(order_id)
    item = next(i for i in order["items"] if i["sku"] == sku)          # the amount is ours to look up
    return {"refunded_inr": store.refund(order_id, sku, item["unit_price_inr"], "return")["amount_inr"]}


def schema(name, description, **params):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in params.items()},
        "required": list(params)}}}


TOOLS = {"lookup_order": lookup_order, "issue_refund": issue_refund}
SCHEMAS = [schema("lookup_order", "Fetch one of the customer's own orders, with its return window.",
                  order_id="Order ID, like TA-0000"),
           schema("issue_refund", "Refund one item of a delivered order. The amount is the price paid.",
                  order_id="Order ID", sku="SKU from lookup_order")]


# ---- guard: one permission rule -------------------------------------------------------------------
def refused(store, customer, name, args):
    """Why this call may not run, or None if it may."""
    if name not in TOOLS:
        return f"There is no tool '{name}'. Available: {', '.join(TOOLS)}."
    if name == "issue_refund":
        order = store.order(args.get("order_id", ""))
        if not order or order["customer_id"] != customer or not order["delivered_on"]:
            return "That order cannot be refunded."
        closes = date.fromisoformat(order["delivered_on"]) + timedelta(days=7)
        if store.today > closes:
            return f"The 7-day return window closed on {closes}. No refund is possible."
    return None


# ---- check: the goal gate. The turn may end only when this returns None ------------------------------
def unfinished(reply, customer_text, log):
    """What is wrong with this answer, or None if the agent may stop."""
    named = set(re.findall(r"TA-\d{4}", customer_text + reply))
    looked_up = {e["args"].get("order_id") for e in log}
    if named - looked_up:
        return f"You have not looked up {', '.join(sorted(named - looked_up))}. Call lookup_order first."
    claims_refund = re.search(r"refund\w*[^.]{0,40}(issued|processed|initiated)|(i have|i've)[^.]{0,30}refunded", reply.lower())
    if claims_refund and not any(e["name"] == "issue_refund" and e["ok"] for e in log):
        return "You said a refund was made, but no refund succeeded. Do not claim it."
    return None


# ---- the loop -----------------------------------------------------------------------------------
def run_turn(model, store, customer, text, max_steps=8, trace=print):
    messages = [{"role": "system", "content": f"{PROMPT}\nToday is {store.today}."},
                {"role": "user", "content": text}]
    log = []
    for step in range(1, max_steps + 1):
        reply = model.complete(messages, SCHEMAS)                                  # think
        messages.append(reply.message())
        if reply.tool_calls:
            for call in reply.tool_calls:                                          # act, through the gate
                reason = refused(store, customer, call.name, call.args)
                try:
                    result = {"error": reason} if reason else TOOLS[call.name](store, customer, **call.args)
                except Exception:
                    result = {"error": "The tool failed. Check the arguments."}
                log.append({"name": call.name, "args": call.args, "ok": "error" not in result})
                trace(f"  step {step}: {call.name}({call.args}) -> {result}")
                messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
            continue                                                               # observe
        problem = unfinished(reply.text, text, log)                                # may it stop?
        trace(f"  step {step}: answer {'accepted' if not problem else 'REJECTED: ' + problem}")
        if problem is None:
            return reply.text
        messages.append({"role": "user", "content": f"[Automatic check, not the customer] {problem}"})
    return "I could not complete this just now. A human colleague will reply within 1 business day."


if __name__ == "__main__":
    load_env()
    customer = sys.argv[1] if len(sys.argv) > 1 else "C-102"
    question = sys.argv[2] if len(sys.argv) > 2 else "I want a refund for order TA-1003, I don't use the speaker."
    print(run_turn(ChatModel(ledger=Ledger()), Store(), customer, question))
