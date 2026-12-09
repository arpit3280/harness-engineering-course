"""The model client. One HTTP call. Everything else in this repo is harness.

Speaks the OpenAI-compatible Chat Completions protocol, which Gemini, Groq,
OpenRouter, Mistral, DeepSeek, Ollama and OpenAI itself all accept. Three
environment variables pick the provider:

    SAHAYAK_BASE_URL   e.g. http://localhost:11434/v1
    SAHAYAK_API_KEY    any non-empty string for Ollama
    SAHAYAK_MODEL      e.g. qwen3:1.7b
"""
from __future__ import annotations

import copy
import json
import os
import re
import socket
import time
import urllib.error
import urllib.request
import zlib
from dataclasses import dataclass, field
from pathlib import Path


def load_env(path: str = ".env") -> None:
    """Read KEY=VALUE lines into os.environ without overriding what is already set."""
    if not Path(path).exists():
        return
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict
    parse_error: str | None = None  # set when the model produced arguments that are not a JSON object
    raw: dict | None = None         # the provider's own tool_call object, echoed back verbatim


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


@dataclass
class ModelReply:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    latency_s: float = 0.0

    def message(self) -> dict:
        """This reply as an assistant message, ready to append to the history."""
        msg: dict = {"role": "assistant", "content": self.text}
        if self.tool_calls:
            msg["tool_calls"] = [
                c.raw or {"id": c.id, "type": "function",
                          "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                for c in self.tool_calls]
        return msg


class ModelError(Exception):
    def __init__(self, message: str, status: int | None = None, retryable: bool = False,
                 retry_after: float | None = None):
        super().__init__(message)
        self.status, self.retryable, self.retry_after = status, retryable, retry_after


class BudgetExceeded(Exception):
    pass


class Ledger:
    """Counts every token you pay for and refuses to go past your budget.

    The total lives in a file, so it survives across runs: this is the
    course-long wallet, not a per-run counter.
    """

    def __init__(self, path: str = ".sahayak/spend.json", budget_usd: float | None = None,
                 price_in: float | None = None, price_out: float | None = None):
        self.path = Path(path)
        self.budget_usd = float(os.environ.get("SAHAYAK_BUDGET_USD", 10)) if budget_usd is None else budget_usd
        # prices are US dollars per million tokens
        self.price_in = float(os.environ.get("SAHAYAK_PRICE_IN", 0.10)) if price_in is None else price_in
        self.price_out = float(os.environ.get("SAHAYAK_PRICE_OUT", 0.40)) if price_out is None else price_out

    def _read(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text())
        return {"usd": 0.0, "input_tokens": 0, "output_tokens": 0, "calls": 0}

    @property
    def spent(self) -> float:
        return self._read()["usd"]

    def cost(self, usage: Usage) -> float:
        return (usage.input_tokens * self.price_in + usage.output_tokens * self.price_out) / 1_000_000

    def check(self) -> None:
        if self.spent >= self.budget_usd:
            raise BudgetExceeded(f"Spent ${self.spent:.4f} of ${self.budget_usd:.2f}. "
                                 f"Raise SAHAYAK_BUDGET_USD if you mean to continue.")

    def charge(self, usage: Usage) -> float:
        total = self._read()
        cost = self.cost(usage)
        total["usd"] += cost
        total["input_tokens"] += usage.input_tokens
        total["output_tokens"] += usage.output_tokens
        total["calls"] += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(total, indent=2))
        return cost


_THINK = re.compile(r"<think>.*?</think>", re.DOTALL)


class ChatModel:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None,
                 temperature: float | None = None, timeout: float | None = None, ledger: Ledger | None = None):
        self.base_url = (base_url or os.environ.get("SAHAYAK_BASE_URL", "http://localhost:11434/v1")).rstrip("/")
        self.api_key = api_key or os.environ.get("SAHAYAK_API_KEY", "ollama")
        self.model = model or os.environ.get("SAHAYAK_MODEL", "qwen3:1.7b")
        env_temp = os.environ.get("SAHAYAK_TEMPERATURE")
        # Some hosted reasoning models reject the temperature parameter, so it is only sent when set.
        self.temperature = temperature if temperature is not None else (float(env_temp) if env_temp else None)
        self.timeout = timeout or float(os.environ.get("SAHAYAK_TIMEOUT", 120))   # raise it for slow local models
        self.ledger = ledger

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> ModelReply:
        if self.ledger:
            self.ledger.check()
        body: dict = {"model": self.model, "messages": messages}
        if tools:
            body["tools"] = tools
        if self.temperature is not None:
            body["temperature"] = self.temperature
        started = time.time()
        data = self._post(body)
        try:
            msg = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise ModelError(f"Unexpected response shape: {json.dumps(data)[:300]}", retryable=True)

        calls = []
        for n, tc in enumerate(msg.get("tool_calls") or []):
            raw_args = tc.get("function", {}).get("arguments") or "{}"
            error = None
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                if not isinstance(args, dict):
                    args, error = {}, "arguments must be a JSON object"
            except json.JSONDecodeError as e:
                args, error = {}, f"arguments are not valid JSON: {e}"
            tc.setdefault("id", f"call_{int(started * 1000)}_{n}")
            tc.setdefault("type", "function")
            calls.append(ToolCall(id=tc["id"], name=tc["function"]["name"], args=args, parse_error=error, raw=tc))

        content = msg.get("content") or ""
        if isinstance(content, list):  # a few providers return a list of parts
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        used = data.get("usage") or {}
        reply = ModelReply(
            text=_THINK.sub("", content).strip(), tool_calls=calls,
            usage=Usage(used.get("prompt_tokens", 0), used.get("completion_tokens", 0)),
            latency_s=round(time.time() - started, 3))
        if self.ledger:
            self.ledger.charge(reply.usage)
        return reply

    def _post(self, body: dict) -> dict:
        request = urllib.request.Request(
            self.base_url + "/chat/completions", data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}",
                     "User-Agent": "sahayak/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:400]
            retry_after = e.headers.get("Retry-After") if e.headers else None
            raise ModelError(f"HTTP {e.code} from {self.base_url}: {detail}", status=e.code,
                             retryable=e.code in (408, 409, 429) or e.code >= 500,
                             retry_after=float(retry_after) if retry_after and retry_after.isdigit() else None)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            raise ModelError(f"Could not reach {self.base_url}: {e}", retryable=True)
        except json.JSONDecodeError as e:
            raise ModelError(f"Response was not JSON: {e}", retryable=True)


# ---- a fake model, for tests and replay -------------------------------------

def say(text: str, input_tokens: int = 0, output_tokens: int = 0) -> ModelReply:
    return ModelReply(text=text, usage=Usage(input_tokens, output_tokens))


def call(name: str, **args) -> ModelReply:
    suffix = zlib.crc32(json.dumps(args, sort_keys=True).encode()) % 10000
    return ModelReply(tool_calls=[ToolCall(id=f"call_{name}_{suffix}", name=name, args=args)])


class ScriptedModel:
    """Replays a fixed list of replies. Costs nothing and never surprises you."""

    def __init__(self, script: list):
        self.script = list(script)
        self.requests: list[dict] = []

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> ModelReply:
        self.requests.append({"messages": copy.deepcopy(messages), "tools": tools})
        if not self.script:
            raise ModelError("ScriptedModel ran out of replies")
        item = self.script.pop(0)
        if callable(item):
            item = item(messages, tools)
        if isinstance(item, Exception):
            raise item
        return say(item) if isinstance(item, str) else item
