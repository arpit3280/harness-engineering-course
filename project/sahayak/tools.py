"""Sahayak's tools: everything the agent can do in the world.

Three design rules run through this file:
  1. The model never chooses whose data it touches. The customer is bound by the
     harness (ctx.customer_id), not passed as an argument.
  2. The model is never asked for something code already knows (refund amounts,
     dates, the carrier's address).
  3. Errors are written for the model: what went wrong, and what to do next.
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from . import memory, sandbox
from .config import HarnessConfig
from .registry import Registry, ToolError
from .retrieval import KnowledgeBase
from .session import Session
from .store import Store

registry = Registry()

RETURN_WINDOW_DAYS = 7
CANCELLABLE = ("placed", "packed")
LATE_COUPON_INR = 200
DIAGNOSTICS = Path(__file__).resolve().parent.parent / "diagnostics"


@dataclass
class ToolContext:
    store: Store
    customer_id: str
    session: Session
    config: HarnessConfig
    kb: KnowledgeBase | None = None
    workspace: sandbox.Workspace | None = None
    call_key: str = ""   # unique per tool call; makes money-moving tools safe to re-run


# No example ID here on purpose: a model shown "for example TA-1007" will offer TA-1007 to a customer.
ORDER_ID = {"type": "string", "pattern": r"^TA-\d{4}$",
            "description": "Order ID as printed on the invoice: the letters TA, a hyphen, then four digits."}


def own_order(ctx: ToolContext, order_id: str) -> dict:
    order = ctx.store.order(order_id)
    # Someone else's order gets the same answer as a missing one: the error must not confirm it exists.
    if order is None or order["customer_id"] != ctx.customer_id:
        raise ToolError("not_found", f"No order {order_id} on this customer's account.",
                        hint="Ask the customer to re-check the order ID, or call list_my_orders.")
    return order


def return_window_closes(order: dict) -> date | None:
    if not order["delivered_on"]:
        return None
    return date.fromisoformat(order["delivered_on"]) + timedelta(days=RETURN_WINDOW_DAYS)


def days_late(order: dict, today: date) -> int:
    if order["delivered_on"] or order["status"] == "cancelled":
        return 0
    return max((today - date.fromisoformat(order["promised_by"])).days, 0)


def shape_order(order: dict, store: Store) -> dict:
    """What the model needs to know about an order, and nothing it does not."""
    shaped = {
        "order_id": order["id"], "status": order["status"], "payment_method": order["payment_method"],
        "placed_on": order["placed_on"], "shipped_on": order["shipped_on"], "promised_by": order["promised_by"],
        "delivered_on": order["delivered_on"], "total_inr": order["total_inr"],
        "items": [{k: item[k] for k in ("sku", "name", "category", "qty", "unit_price_inr")} for item in order["items"]],
        "can_cancel": order["status"] in CANCELLABLE,
    }
    closes = return_window_closes(order)
    if closes:
        # Models are poor at date arithmetic. Do it here and hand over the answer.
        shaped["days_since_delivery"] = (store.today - date.fromisoformat(order["delivered_on"])).days
        shaped["return_window"] = f"open until {closes}" if store.today <= closes else f"closed on {closes}"
        shaped["warranty_until"] = str(date.fromisoformat(order["delivered_on"]) + timedelta(days=365))
    elif order["status"] == "shipped":
        shaped["days_late"] = days_late(order, store.today)
    refunded = store.rows("refunds", order_id=order["id"])
    if refunded:
        shaped["refunds_already_issued"] = [{"sku": r["sku"], "amount_inr": r["amount_inr"]} for r in refunded]
    return shaped


@registry.tool(
    "lookup_order",
    """Fetch one order of the signed-in customer: status, dates, items, prices, whether it can still be
    cancelled, and whether its return window is open. Call this before saying anything about an order.
    Fails with not_found if the order does not exist on this customer's account.""",
    {"order_id": ORDER_ID}, required=["order_id"])
def lookup_order(ctx: ToolContext, order_id: str) -> dict:
    order = own_order(ctx, order_id)
    return shape_order(order, ctx.store) if ctx.config.shaping else order


@registry.tool(
    "list_my_orders",
    """List the signed-in customer's orders, newest first, with ID, status and item names.
    Use it when the customer does not know their order ID.""")
def list_my_orders(ctx: ToolContext) -> dict:
    orders = ctx.store.orders_for(ctx.customer_id)
    return {"orders": [{"order_id": o["id"], "status": o["status"], "placed_on": o["placed_on"],
                        "items": ", ".join(i["name"] for i in o["items"]), "total_inr": o["total_inr"]} for o in orders]}


@registry.tool(
    "search_policy",
    """Search Tarang Audio's policy and help documents (returns, refunds, cancellations, shipping, warranty,
    safety, payments, troubleshooting). Returns up to 3 passages. Call this before stating any rule, time limit
    or amount that you have not already read in this conversation.""",
    {"query": {"type": "string", "minLength": 3, "maxLength": 200,
               "description": "A few keywords, for example 'earbuds return hygiene' or 'late delivery coupon'."}},
    required=["query"])
def search_policy(ctx: ToolContext, query: str) -> dict:
    hits = ctx.kb.search(query, k=3) if ctx.kb else []
    if not hits:
        return {"passages": [], "note": "Nothing matched. Try different keywords, or hand over to a human."}
    return {"passages": [{"doc": c.doc, "section": c.section, "text": c.text} for c in hits]}


@registry.tool(
    "issue_refund",
    """Issue a refund for one returned item on a delivered order and schedule its pickup. The amount is
    always the price paid for that item; you cannot choose it. This moves real money: call it only after
    lookup_order, and only when the return policy allows the refund. Large refunds come back as
    pending_approval instead of being issued.""",
    {"order_id": ORDER_ID,
     "sku": {"type": "string", "pattern": r"^[A-Z]{2}-\d{3}$", "description": "SKU of the item, from lookup_order."},
     "reason": {"type": "string", "enum": ["defective", "damaged_in_transit", "wrong_item", "changed_mind"],
                "description": "Why the customer is returning the item."}},
    required=["order_id", "sku", "reason"], risk="money", max_calls_per_turn=2)
def issue_refund(ctx: ToolContext, order_id: str, sku: str, reason: str) -> dict:
    order = own_order(ctx, order_id)
    item = next((i for i in order["items"] if i["sku"] == sku), None)
    if item is None:
        raise ToolError("not_found", f"Order {order_id} has no item with SKU {sku}.",
                        hint=f"Items on this order: {[i['sku'] for i in order['items']]}")
    earlier = ctx.store.rows("refunds", order_id=order_id, sku=sku)
    if earlier and earlier[0]["idempotency_key"] != ctx.call_key:
        raise ToolError("already_refunded", f"{sku} on {order_id} was already refunded (₹{earlier[0]['amount_inr']}).",
                        hint="Do not retry. Tell the customer the refund already exists.")
    amount = item["unit_price_inr"] * item["qty"]
    refund = ctx.store.refund(order_id, sku, amount, reason, idempotency_key=ctx.call_key)
    cod = order["payment_method"] == "cod"
    return {"refund_id": f"RF-{refund['id']:04d}", "order_id": order_id, "sku": sku, "amount_inr": amount,
            "refund_to": "Tarang store credit (cash on delivery order)" if cod else "original payment method",
            "arrives_in": "within 24 hours" if cod else "5 to 7 business days",
            "pickup": "courier pickup is scheduled automatically within 2 business days"}


@registry.tool(
    "cancel_order",
    """Cancel a whole order that has not shipped yet (status placed or packed). Prepaid orders are refunded
    automatically. Fails with not_allowed once the order has shipped.""",
    {"order_id": ORDER_ID}, required=["order_id"], risk="write", max_calls_per_turn=2)
def cancel_order(ctx: ToolContext, order_id: str) -> dict:
    order = own_order(ctx, order_id)
    if order["status"] == "cancelled":
        return {"order_id": order_id, "status": "cancelled", "note": "This order was already cancelled."}
    if order["status"] not in CANCELLABLE:
        raise ToolError("not_allowed", f"Order {order_id} is '{order['status']}' and can no longer be cancelled.",
                        hint="Shipped orders cannot be recalled. The customer can refuse the parcel, or request "
                             "a return within 7 days of delivery.")
    ctx.store.cancel(order_id)
    return {"order_id": order_id, "status": "cancelled",
            "refund": "none due (cash on delivery)" if order["payment_method"] == "cod"
            else f"₹{order['total_inr']} returns to the original payment method in 5 to 7 business days"}


@registry.tool(
    "issue_coupon",
    f"""Give the customer the ₹{LATE_COUPON_INR} late-delivery goodwill coupon for one order. Allowed once per
    order, and only when the order is more than 3 days past its promised-by date and not yet delivered.""",
    {"order_id": ORDER_ID}, required=["order_id"], risk="money", max_calls_per_turn=1)
def issue_coupon(ctx: ToolContext, order_id: str) -> dict:
    own_order(ctx, order_id)
    coupon = ctx.store.add_coupon(ctx.customer_id, order_id, LATE_COUPON_INR)
    return {"coupon_code": coupon["code"], "amount_inr": LATE_COUPON_INR, "valid_for_days": 90, "order_id": order_id}


@registry.tool(
    "escalate_to_human",
    """Hand this conversation to a human colleague. Required for safety incidents, legal threats, payment
    disputes, lost shipments, warranty claims, and whenever the customer asks for a human or you cannot
    resolve the request. The summary is all the human will read, so make it complete.""",
    {"reason": {"type": "string", "enum": ["safety", "legal", "payment_dispute", "lost_shipment", "warranty",
                                           "customer_request", "other"],
                "description": "Which team gets the case. safety: overheating, swelling, smoke, shock, injury. "
                               "warranty: a product fault after the return window has closed. lost_shipment: more "
                               "than 14 days late. customer_request: the customer asked for a human. "
                               "other: only when nothing else fits."},
     "priority": {"type": "string", "enum": ["normal", "urgent"],
                  "description": "urgent for safety incidents, normal otherwise."},
     "summary": {"type": "string", "minLength": 40, "maxLength": 800,
                 "description": "Order ID, what the customer wants, what you verified, what you already did, "
                                "what the human must decide."}},
    required=["reason", "priority", "summary"], risk="write", max_calls_per_turn=1)
def escalate_to_human(ctx: ToolContext, reason: str, priority: str, summary: str) -> dict:
    ticket = ctx.store.escalate(ctx.customer_id, reason, priority, summary)
    ctx.session.status = "escalated"
    if ctx.workspace:
        memory.write_handoff(ctx.workspace.resolve("handoffs"), ctx.session, reason, summary)
    return {"ticket_id": f"ESC-{ticket['id']:04d}", "queue": f"{reason} team",
            "customer_hears_back": "within 4 hours" if priority == "urgent" else "within 1 business day"}


@registry.tool(
    "save_note",
    """Write a short note to your scratchpad for this conversation: a fact you verified or a step still to do.
    Notes stay visible to you even when older messages are summarised away.""",
    {"note": {"type": "string", "minLength": 5, "maxLength": 300}}, required=["note"])
def save_note(ctx: ToolContext, note: str) -> dict:
    ctx.session.notes.append(note)
    return {"saved": True, "notes_so_far": len(ctx.session.notes)}


@registry.tool(
    "track_shipment",
    """Get the courier's latest scans for a shipped order. Use it when the customer asks where a parcel is.""",
    {"order_id": ORDER_ID}, required=["order_id"])
def track_shipment(ctx: ToolContext, order_id: str) -> dict:
    order = own_order(ctx, order_id)
    if not order["shipped_on"]:
        raise ToolError("not_shipped", f"Order {order_id} has not shipped yet, so there is nothing to track.")
    carrier = os.environ.get("SAHAYAK_CARRIER_URL")
    if carrier:
        # The host comes from our configuration, never from the model or the customer.
        from urllib.parse import urlparse
        try:
            body = sandbox.http_get(f"{carrier.rstrip('/')}/track/{order_id}", allow_hosts={urlparse(carrier).hostname})
            events = json.loads(body)["events"]
        except (sandbox.SandboxError, OSError, ValueError, KeyError) as e:
            raise ToolError("carrier_unavailable", f"The courier's tracking service did not answer ({e}).",
                            hint="Tell the customer tracking is temporarily unavailable; use lookup_order for dates.",
                            retryable=True)
    else:
        events = json.loads(order["courier_events"])
    return {"order_id": order_id, "promised_by": order["promised_by"], "days_late": days_late(order, ctx.store.today),
            "latest_scans": events[-3:]}


@registry.tool(
    "check_device",
    """Look up a Tarang device by serial number: model, firmware version, and known issues for that batch.
    Use it while troubleshooting a product that misbehaves. The serial is printed on the box and the device.""",
    {"serial": {"type": "string", "pattern": r"^TR[A-Z0-9]{8}$", "description": "10 characters, starts with TR."}},
    required=["serial"])
def check_device(ctx: ToolContext, serial: str) -> dict:
    cwd = ctx.workspace.root if ctx.workspace else Path.cwd()
    try:
        # A fixed program with a validated argument, in a sandbox. Never a shell string.
        done = sandbox.run_sandboxed([sys.executable, str(DIAGNOSTICS / "device_check.py"), serial], cwd=cwd, timeout=5)
    except Exception as e:
        raise ToolError("diagnostic_failed", f"The device check did not finish ({type(e).__name__}).", retryable=True)
    if done.returncode != 0:
        raise ToolError("diagnostic_failed", done.stderr.strip()[-200:] or "The device check failed.")
    return json.loads(done.stdout)
