"""Week 1, Day 4. An agent in about 40 lines: one tool, one loop, no protection of any kind.

    python examples/w1_loop.py "Where is my order TA-1002?"
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak import ChatModel, Ledger, Store, load_env

store = Store()


def lookup_order(order_id: str) -> dict:
    return store.order(order_id) or {"error": f"no order {order_id}"}


TOOLS = {"lookup_order": lookup_order}
SCHEMAS = [{"type": "function", "function": {
    "name": "lookup_order",
    "description": "Look up an order by its ID.",
    "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}, "required": ["order_id"]}}}]


def run_turn(model, messages: list[dict], max_steps: int = 6) -> str:
    """One customer turn: loop until the model answers in words instead of asking for a tool."""
    for _ in range(max_steps):
        reply = model.complete(messages, tools=SCHEMAS)      # THINK: the model decides what happens next
        messages.append(reply.message())
        if not reply.tool_calls:
            return reply.text                                # no tool requested, so this is the answer
        for call in reply.tool_calls:                        # ACT: our code, not the model, runs the tool
            result = TOOLS[call.name](**call.args)
            messages.append({"role": "tool", "tool_call_id": call.id,       # OBSERVE: the result goes back in
                             "content": json.dumps(result, default=str)})
    return "(gave up: too many steps)"


if __name__ == "__main__":
    load_env()
    question = sys.argv[1] if len(sys.argv) > 1 else "Where is my order TA-1002?"
    history = [{"role": "system", "content": "You are a customer support agent for Tarang Audio."},
               {"role": "user", "content": question}]
    print(run_turn(ChatModel(ledger=Ledger()), history))
