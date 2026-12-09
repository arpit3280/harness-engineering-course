"""Permissions and gates: code that decides whether a tool call may run.

The prompt asks the model to follow the refund policy. This file makes it
impossible not to. Every decision is one of three words: allow, deny, ask.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .hooks import Block
from .registry import ToolError
from .session import Session
from .tools import LATE_COUPON_INR, ToolContext, days_late, registry, return_window_closes


@dataclass
class Decision:
    action: str            # allow | deny | ask
    reason: str = ""
    hint: str = ""


ALLOW = Decision("allow")


def refund_rule(ctx: ToolContext, args: dict) -> Decision:
    order = ctx.store.order(args["order_id"])
    if order is None or order["customer_id"] != ctx.customer_id:
        return ALLOW   # the tool itself answers not_found; a gate should not leak more than the tool does
    item = next((i for i in order["items"] if i["sku"] == args["sku"]), None)
    if item is None:
        return ALLOW
    closes = return_window_closes(order)
    if closes is None:
        return Decision("deny", f"Order {order['id']} has not been delivered, so there is nothing to return yet.",
                        "If it has not shipped, cancel_order may apply. Otherwise the customer can return it after delivery.")
    if ctx.store.today > closes:
        return Decision("deny", f"The 7-day return window for {order['id']} closed on {closes}. No refund is possible.",
                        "If the product is defective, offer a warranty claim: escalate_to_human with reason 'warranty'.")
    if item["category"] == "earbuds" and args["reason"] == "changed_mind":
        return Decision("deny", "Earbuds are hygiene products and cannot be returned for a change of mind or fit.",
                        "Returnable only if defective, damaged in transit, or the wrong item.")
    amount = item["unit_price_inr"] * item["qty"]
    if amount > ctx.config.auto_refund_limit_inr:
        return Decision("ask", f"Refund of ₹{amount} is above the ₹{ctx.config.auto_refund_limit_inr} limit for automatic refunds.")
    return ALLOW


def coupon_rule(ctx: ToolContext, args: dict) -> Decision:
    order = ctx.store.order(args["order_id"])
    if order is None or order["customer_id"] != ctx.customer_id:
        return ALLOW
    if ctx.store.rows("coupons", order_id=order["id"]):
        return Decision("deny", f"A late-delivery coupon was already issued for {order['id']}. One per order.")
    late = days_late(order, ctx.store.today)
    if late <= 3:
        return Decision("deny", f"Order {order['id']} is {late} days past its promised date. The ₹{LATE_COUPON_INR} "
                                f"coupon applies only when an undelivered order is more than 3 days late.")
    return ALLOW


# Least privilege: a tool that is not named here cannot run at all.
RULES: dict[str, Decision | Callable[[ToolContext, dict], Decision]] = {
    "lookup_order": ALLOW, "list_my_orders": ALLOW, "search_policy": ALLOW, "save_note": ALLOW,
    "track_shipment": ALLOW, "check_device": ALLOW,
    "cancel_order": ALLOW,          # the tool's own precondition (not shipped) is the whole policy
    "escalate_to_human": ALLOW,     # handing over to a human is always safe
    "issue_refund": refund_rule,
    "issue_coupon": coupon_rule,
}


def decide(tool_name: str, ctx: ToolContext, args: dict) -> Decision:
    rule = RULES.get(tool_name)
    if rule is None:
        return Decision("deny", f"'{tool_name}' is not on the allowlist.")
    return rule(ctx, args) if callable(rule) else rule


class KillSwitch:
    """A file. If it exists, the agent does nothing. Anyone on the team can create it."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def engaged(self) -> bool:
        return self.path.exists()

    def engage(self, why: str = "") -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(why or "stopped by operator")

    def release(self) -> None:
        self.path.unlink(missing_ok=True)


def permission_hook(approver: Callable[[dict], bool] | None = None) -> Callable:
    """Build the before_tool hook. `approver` answers ask-first requests on the spot;
    without one, requests are queued for a supervisor and the model is told to wait."""

    def before_tool(session: Session, call, tool, ctx: ToolContext) -> Block | None:
        decision = decide(call.name, ctx, call.args)
        if decision.action == "allow":
            return None
        if decision.action == "deny":
            return Block(decision.reason, ToolError("permission_denied", decision.reason, decision.hint or None).payload())
        request = {"tool": call.name, "args": call.args, "customer_id": ctx.customer_id, "why": decision.reason}
        if approver is not None:
            if approver(request):
                return None
            return Block("supervisor said no", ToolError(
                "denied_by_supervisor", f"A supervisor reviewed this request and declined it. {decision.reason}",
                "Do not retry. Explain to the customer that the request was reviewed and declined.").payload())
        approval = ctx.store.request_approval(ctx.customer_id, call.name, call.args, decision.reason)
        return Block(decision.reason, {
            "status": "pending_approval", "approval_id": f"AP-{approval['id']:04d}",
            "message": f"{decision.reason} It has NOT been done yet. A supervisor will review it within 1 business "
                       f"day. Tell the customer it is pending review. Do not call this tool again for this request."},
            outcome="pending")

    return before_tool


def execute_approved(store, approval_id: int, config) -> dict:
    """A supervisor said yes: run the exact call that was frozen at request time.

    The model is not consulted again. What was approved is what runs.
    """
    rows = store.rows("approvals", id=approval_id)
    if not rows or rows[0]["status"] != "pending":
        raise ValueError(f"approval {approval_id} is not pending")
    row = rows[0]
    ctx = ToolContext(store, row["customer_id"], Session(id=f"approval-{approval_id}", customer_id=row["customer_id"]),
                      config, call_key=f"approval:{approval_id}")
    result = registry.tools[row["tool"]].fn(ctx, **json.loads(row["args_json"]))
    store.set_approval(approval_id, "approved")
    return result
