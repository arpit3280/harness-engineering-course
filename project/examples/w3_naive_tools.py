"""Week 3. Three tool designs that pass a demo and hurt in production. No model needed.

    python examples/w3_naive_tools.py

Each function below is what a first draft of a tool usually looks like. The
script then calls each one the way a confused or manipulated model would.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak import Store

store = Store()


def lookup_order_naive(order_id: str) -> dict:
    """Draft 1: any order, by anyone, with every column."""
    return store.order(order_id)


def issue_refund_naive(order_id: str, amount_inr: int, reason: str) -> dict:
    """Draft 1: the model chooses the amount."""
    return store.refund(order_id, "?", amount_inr, reason)


def run_query_naive(sql: str) -> list:
    """Draft 1: 'one flexible tool is simpler than ten narrow ones'."""
    return [dict(row) for row in store.db.execute(sql)]


if __name__ == "__main__":
    signed_in = "C-101"   # Asha. None of the calls below is about her own data.

    someone_elses = lookup_order_naive("TA-1010")
    print(f"1. Signed in as {signed_in}, asked for TA-1010 and got customer {someone_elses['customer_id']}'s order,")
    print(f"   including internal fields: fraud_score={someone_elses['fraud_score']}, gateway_ref={someone_elses['gateway_ref']}")

    refund = issue_refund_naive("TA-1006", 50_000, "customer was very upset")
    print(f"2. Refunded ₹{refund['amount_inr']:,} on an order worth ₹{store.order('TA-1006')['total_inr']}.")

    phones = run_query_naive("SELECT name, phone FROM customers")
    print(f"3. One 'flexible' query returned {len(phones)} customers' phone numbers: {json.dumps(phones[0])} ...")
