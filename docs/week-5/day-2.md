# Day 2: Retry policy and loop guards

<div class="lesson-meta">

**Stage 5: The Agent Loop.** Covers *Retry Policy*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

Yesterday's budgets stop a turn after a fixed number of steps. Two situations call for something more precise. Sometimes a step fails for a reason that will pass in a few seconds, and stopping would be a waste. And sometimes a model is plainly going in circles by its second step, and letting it run to its eighth is a waste too. Today covers both: trying again when it will help, and recognising when it will not.

## Two kinds of repetition

The word "retry" is used for two different things in an agent.

**The harness repeats a model call** because the call itself failed: the provider was overloaded, the connection dropped. The model never ran. Repeating the same request is likely to work, and it is safe.

**The model repeats a tool call** because it did not like the result, or did not read it. The call ran, and running it again will produce the same thing.

The first is usually good and needs to be bounded. The second is usually bad and needs to be detected.

## Retrying the model call

A hosted model is a network service used by many people at once. It will fail on you, regularly, for reasons that have nothing to do with your request. If the first network error ends a customer's conversation, your agent will have an outage several times a day.

> A **retry policy** says which failures to retry, how many times, and how long to wait between attempts.

### Which failures

Some failures go away if you wait. Others never will.

| Status | Meaning | Retry? |
| --- | --- | --- |
| 429 | Too many requests. You hit a rate limit | Yes, after waiting |
| 500, 502, 503, 504, 529 | The provider is having trouble | Yes |
| Timeout, connection reset | The network | Yes |
| 400 | Your request is malformed | **No.** It will be malformed next time too |
| 401, 403 | Bad or unauthorised API key | **No** |
| 404 | No such model or endpoint | **No** |

Retrying a 400 four times turns one error into four and delays the moment someone finds out. The model client sorts each failure when it happens, so that the retry code does not have to know about HTTP:

<!-- check: project/sahayak/llm.py -->
```python
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:400]
            retry_after = e.headers.get("Retry-After") if e.headers else None
            raise ModelError(f"HTTP {e.code} from {self.base_url}: {detail}", status=e.code,
                             retryable=e.code in (408, 409, 429) or e.code >= 500,
                             retry_after=float(retry_after) if retry_after and retry_after.isdigit() else None)
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
            raise ModelError(f"Could not reach {self.base_url}: {e}", retryable=True)
```

### How long to wait

Three ideas, each solving a problem the previous one leaves.

**Exponential backoff.** Wait one second, then two, then four. If the provider is overloaded, hammering it every 100 milliseconds makes the overload worse. Doubling the wait gives it room to recover.

**Jitter.** Picture a thousand agents that all receive a 503 at the same instant. With plain backoff, all thousand retry after exactly one second, then all after exactly two. Each wave knocks the service over again. Adding a random factor to every wait spreads them out. This is a small change with a large effect, and services that leave it out have caused their own repeat outages.

**Retry-After.** A provider that rate-limits you often says how long to wait, in a response header. When it does, believe it over your own guess.

### How many times

Bounded, always. Four attempts with waits of roughly 1, 2 and 4 seconds cover about seven seconds of trouble. That handles the common blips. An outage lasting minutes will not be outwaited by a customer sitting in a chat window, and at that point the right move is to stop.

<!-- check: project/sahayak/retry.py -->
```python
def with_retry(fn: Callable, attempts: int = 4, base_delay: float = 1.0, max_delay: float = 20.0,
               sleep: Callable[[float], None] = time.sleep, on_retry: Callable | None = None):
    """Call fn. On a retryable ModelError, wait and call again: `attempts` tries in total.

    Waits double each time (1s, 2s, 4s, ...) up to max_delay, with random jitter so that a
    hundred agents hit by the same outage do not all come back at the same instant.
    A Retry-After header from the server overrides our own guess.
    """
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except ModelError as error:
            if not error.retryable or attempt == attempts:
                raise
            delay = error.retry_after or min(base_delay * 2 ** (attempt - 1), max_delay) * random.uniform(0.5, 1.5)
            if on_retry:
                on_retry(attempt, delay, error)
            sleep(delay)
```

Notice `sleep` is a parameter. In tests you pass a function that records the waits instead of waiting, so a test of four retries runs in microseconds. Any code that waits should be written this way.

### When retries run out

The loop asks the model through one method, and that is where an outage becomes a halt:

<!-- check: project/sahayak/agent.py -->
```python
        try:
            ask = lambda: self.model.complete(messages, tools)
            reply = with_retry(ask) if self.config.loop_guard else ask()
        except ModelError as error:
            if not self.config.loop_guard:
                raise
            raise Halt("model_unavailable") from error
```

`Halt("model_unavailable")` goes through yesterday's ending. The customer is told a human will reply, and a human is given the case. The provider being down has become a slower answer instead of a broken conversation.

### Why retrying the model is safe, and retrying a tool is not

A chat completion changes nothing in the world. If a request times out and you send it again, the worst outcome is paying for one extra response.

A tool call can change the world. Suppose `issue_refund` is called, the refund is recorded, and then the connection drops before the result comes back. If the harness blindly called the tool again, the customer would be refunded twice.

So the rule is: **the harness retries model calls. It does not retry tools.** When a tool fails, the failure goes back to the model as an error payload with a `retryable` flag, and the model decides. For the cases where a tool call really must be run again, such as after a crash, the tool itself has to be safe to repeat. That is tomorrow.

## When the model repeats itself

Here is a pattern you will see sooner or later, shown as a step log:

```text
t1.1  MODEL  lookup_order({"order_id": "TA-1003"})
t1.1  TOOL   lookup_order -> ok
t1.2  MODEL  lookup_order({"order_id": "TA-1003"})
t1.2  TOOL   lookup_order -> ok
t1.3  MODEL  lookup_order({"order_id": "TA-1003"})
```

The model has asked the same question three times and received the same answer three times. A fourth will not help. The step budget would stop this at eight, after five more wasted calls.

A second pattern:

```text
t1.1  MODEL  lookup_order({"order_id": "1003"})
t1.1  TOOL   lookup_order -> error (invalid_arguments)
t1.2  MODEL  lookup_order({"order_id": "#1003"})
t1.2  TOOL   lookup_order -> error (invalid_arguments)
t1.3  MODEL  lookup_order({"order_id": "order 1003"})
t1.3  TOOL   lookup_order -> error (invalid_arguments)
```

The arguments differ each time, so it is not literally the same call. But one tool has now failed three times running. The model is guessing.

A **loop guard** watches for both:

<!-- check: project/sahayak/failures.py -->
```python
    def observe(self, name: str, args: dict, ok: bool) -> tuple[str, str] | None:
        """Returns None, ("warn", text to show the model), or ("halt", failure tag)."""
        key = (name, json.dumps(args, sort_keys=True))
        self.seen[key] += 1
        if ok:
            self.errors_in_a_row[name] = 0
        else:
            self.errors_in_a_row[name] += 1
        if self.seen[key] >= self.repeat_limit:
            return ("halt", "infinite_loop")
        if self.errors_in_a_row[name] >= self.error_limit:
            return ("halt", "stuck_retry")
```

It counts two things: how many times each exact call has been made in this turn, and how many times in a row each tool has failed. Three of either halts the turn.

### Warn before you halt

Halting is the blunt response. A model caught on its second identical call can often be nudged out of the rut, and a nudge costs nothing. So at two, the guard returns a warning, and the loop appends it to the tool result that the model is about to read:

<!-- check: project/sahayak/failures.py -->
```python
        if self.seen[key] == self.repeat_limit - 1:
            return ("warn", "You have now made this exact call twice and got the same answer. Do not make it again: "
                            "use the answer you have, try a different approach, or hand over to a human.")
        if self.errors_in_a_row[name] == self.error_limit - 1:
            return ("warn", f"{name} has failed {self.errors_in_a_row[name]} times in a row. Read the error and hint "
                            f"carefully. If you cannot fix the call, stop retrying and hand over to a human.")
        return None
```

The warning is placed exactly where the model is deciding what to do next, the same technique as an error hint. It names the problem and lists the ways out, including the one that is always available: hand over.

The pattern is general, and you will use it again: **detect in code, tell the model first, and stop in code if telling did not work.**

### What the guard does not catch

A model can also go round in a wider circle: lookup, search, lookup, search. Or make a slightly different useless call each time, with every one succeeding. Exact-match counting misses those. The step budget catches them eventually, which is why you keep both. A narrow, precise detector and a broad, blunt limit cover each other. In Week 7 you will look for wider loops in traces after the fact.

## Practice

### 1. Rewrite the retry policy (30 minutes)

Delete the body of `with_retry` and write it again. Test without waiting:

```bash
python -m unittest tests.test_harness.LoopTests.test_retry_policy
```

Then experiment in a scratch file. Record the waits your function chooses over ten runs of four attempts, with `sleep=waits.append`. Are any two runs identical? They should not be. Remove the jitter and look again.

### 2. Simulate an outage (20 minutes)

`ScriptedModel` raises any exception you put in its script. Use that to rehearse three situations and note what the customer is told in each:

```python
from sahayak import Harness, ScriptedModel, PRESETS
from sahayak.llm import ModelError

blip = [ModelError("overloaded", status=529, retryable=True), '{"reply": "Hello.", "status": "resolved", "citations": []}']
outage = [ModelError("overloaded", status=529, retryable=True)] * 6
bad_key = [ModelError("invalid api key", status=401, retryable=False)]

for name, script in (("blip", blip), ("outage", outage), ("bad key", bad_key)):
    harness = Harness(ScriptedModel(script), config=PRESETS["week5"], workdir="/tmp/scratch")
    reply = harness.handle(harness.start_session("C-101"), "Hello")
    print(name, "|", reply.status, "|", reply.halted, "|", len(harness.model.requests), "model calls")
```

The outage case will take several seconds, because the waits are real. That is what your customer would experience. How many model calls did the bad key cost?

Then do it for real once: put a wrong port in `SAHAYAK_BASE_URL`, start a chat, and send a message.

### 3. Rewrite the loop guard (25 minutes)

Delete the body of `LoopGuard.observe` and write it again.

```bash
python -m unittest tests.test_harness.LoopTests
```

Then script a model that calls `lookup_order` on the same order five times, run it with the Week 5 harness, and print `session.messages`. Find the warning inside the second tool result. On which call was the turn halted, and with what reason?

### 4. Think about thresholds (15 minutes)

The guard halts at three identical calls. Write down a legitimate reason an agent might make the same call twice in one turn. (One: checking an order's status, cancelling it, then checking again to confirm.) Could it legitimately need three? If you can think of a case, what would you change: the threshold, or what counts as "the same call"?

## Check yourself

1. Why is a 429 retried and a 400 not?
2. What problem does jitter solve that exponential backoff alone does not?
3. Why does `with_retry` take `sleep` as a parameter?
4. Why does the harness retry model calls and never tool calls?
5. What two patterns does the loop guard detect?
6. Why does the guard warn at two before halting at three?

<details>
<summary>Answers</summary>

1. A rate limit passes with time, so the same request can succeed later. A malformed request is malformed every time.
2. Many clients that failed at the same moment would otherwise all retry at the same moments, overloading the service again in waves. Random variation spreads them out.
3. So that tests can pass a function that records the waits without actually waiting, making retry behaviour testable in an instant.
4. A model call changes nothing in the world, so repeating it is harmless. A tool call may already have had its effect, and repeating it could, for example, refund a customer twice.
5. The same tool call with the same arguments made repeatedly, and one tool failing several times in a row.
6. A warning placed in the tool result often gets the model out of the rut at no cost, which avoids an unnecessary handover. Halting is kept for when the warning did not work.

</details>

## Done when

- [ ] Your own `with_retry` passes its test, and you have looked at the waits it chooses
- [ ] You have rehearsed a blip, an outage and a bad key, and know what the customer sees in each
- [ ] Your own `LoopGuard` passes the loop tests, and you have found its warning in a message list
