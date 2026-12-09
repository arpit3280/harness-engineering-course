"""Week 1, Day 2. A chat loop. The model remembers nothing; this list is the whole conversation.

    python examples/w1_chat.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak import ChatModel, Ledger, load_env

SYSTEM = "You are a customer support agent for Tarang Audio, an online audio store."


def chat(model, read=input, write=print) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM}]
    while True:
        text = read("you> ").strip()
        if not text:
            return messages
        messages.append({"role": "user", "content": text})
        reply = model.complete(messages)            # the ENTIRE history goes over the wire, every time
        messages.append({"role": "assistant", "content": reply.text})
        write(f"bot> {reply.text}\n")


if __name__ == "__main__":
    load_env()
    chat(ChatModel(ledger=Ledger()))
