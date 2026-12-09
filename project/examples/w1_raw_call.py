"""Week 1, Day 1. The model is one HTTP call: text goes in, text comes out.

    python examples/w1_raw_call.py
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sahayak import load_env


def ask(messages: list[dict]) -> dict:
    body = {"model": os.environ["SAHAYAK_MODEL"], "messages": messages}
    request = urllib.request.Request(
        os.environ["SAHAYAK_BASE_URL"].rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + os.environ["SAHAYAK_API_KEY"],
                 "User-Agent": "sahayak/1.0"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


if __name__ == "__main__":
    load_env()
    question = "I bought Tarang earbuds 12 days ago. Can I still return them?"
    answer = ask([{"role": "user", "content": question}])
    print(json.dumps(answer, indent=2, ensure_ascii=False))
