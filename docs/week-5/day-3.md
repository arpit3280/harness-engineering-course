# Day 3: Resume points

<div class="lesson-meta">

**Stage 5: The Agent Loop.** Covers the optional *Resume Points*.

**Time:** 35 minutes reading, 95 minutes practice.

</div>

## Where we are

The loop now stops gracefully and rides out a failing provider. One failure remains that no code inside the loop can handle: the loop itself dying. A deploy restarts the server. The machine runs out of memory. Someone trips over a cable. Today you make the agent able to pick up where it left off, without doing anything twice.

## The worst moment to crash

Consider this sequence inside one turn:

```text
1. customer:  "Please return the Boom Mini from TA-1001."
2. model:     requests lookup_order(TA-1001)
3. harness:   runs it, appends the result
4. model:     requests issue_refund(TA-1001, SP-150, changed_mind)
5. harness:   runs it. ₹1,799 is refunded.
   -------------- the process dies here --------------
6. harness:   would have appended the result
7. model:     would have told the customer
```

Money has moved. The conversation, which lived in the memory of a process that no longer exists, is gone. The customer saw nothing, and writes again: "Hello? Did that work?" A fresh session knows nothing. A helpful agent, seeing a valid return request for an order inside its window, issues the refund again.

The naive system has two failures here. It has **lost the conversation**, and it is about to **repeat a side effect**. They need different fixes.

## Fix one: write the session down

> A **resume point** (or checkpoint) is a saved copy of a session's state from which the loop can continue after an interruption.

The state of a Sahayak session is small: the message list, the notes, the tool log, a few counters. All of it is already in one object, so saving it is one method:

<!-- check: project/sahayak/session.py -->
```python
    def save(self, directory: str | Path) -> Path:
        """Write the whole session to disk atomically: a crash never leaves half a file."""
        path = Path(directory) / f"{self.id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1))
        os.replace(tmp, path)
        return path
```

One detail in it is essential. The method writes to a temporary file and then *renames* it over the real one. A rename is atomic on every mainstream operating system: at any instant the path holds either the complete old file or the complete new one. If the method wrote directly to the real file and the process died halfway, you would be left with a truncated file, and the crash you were protecting against would have destroyed the checkpoint as well.

### When to save

After every event that would be costly to lose. In the loop from Day 1 that is two places:

```python
reply = self._ask_model(session, step)
session.messages.append(reply.message())
self._checkpoint(session)            # the model's decision is on disk before anything is executed

...tools run, results appended...
self._checkpoint(session)            # what the tools did is on disk before the model is asked again
```

The first is the important one. The model's request for `issue_refund` is recorded *before* the refund runs. After a crash, the saved session shows that a refund was requested and shows no result. That is the signature of an interrupted action, and it tells the resuming code exactly what was in flight.

## Fix two: make the action safe to repeat

Now the hard part. On restart, the session's last message is a request for `issue_refund` with no result. Did the refund happen?

You cannot know. The process may have died just before running the tool or just after. Both leave the same file.

There are only two things you can do with an action whose outcome is unknown: skip it, and risk that it never happened, or run it again, and risk that it happens twice. Neither is acceptable for a refund. The way out is to change the action so that running it twice has the same effect as running it once. Such an operation is called **idempotent**.

The technique is an **idempotency key**: a unique label attached to the *request*. The system that carries out the action remembers the keys it has seen. A second request with a key it knows is not carried out again. It returns the original result.

Payment systems work this way. When your app's request to charge a card times out, the app retries with the same key, and the processor guarantees that the customer is charged once however many times the request arrives. The mechanism exists because networks fail at exactly the wrong moment often enough to matter.

In Sahayak the key is built from two things that are both in the checkpoint: the session ID and the ID of the model's tool call.

<!-- check: project/sahayak/agent.py -->
```python
        ctx = ToolContext(self.store, session.customer_id, session, cfg, self.kb, self.workspace,
                          call_key=f"{session.id}:{call.id}")
```

The refund tool passes it down, and the store honours it:

<!-- check: project/sahayak/store.py -->
```python
    def refund(self, order_id: str, sku: str, amount_inr: int, reason: str, idempotency_key: str | None = None) -> dict:
        if idempotency_key:
            done = self.rows("refunds", idempotency_key=idempotency_key)
            if done:
                return done[0]
```

The same tool call, executed again after a crash, carries the same key and gets back the refund that already exists. No second row is written.

There are two layers here, and they are easy to confuse:

<!-- check: project/sahayak/tools.py -->
```python
    earlier = ctx.store.rows("refunds", order_id=order_id, sku=sku)
    if earlier and earlier[0]["idempotency_key"] != ctx.call_key:
        raise ToolError("already_refunded", f"{sku} on {order_id} was already refunded (₹{earlier[0]['amount_inr']}).",
                        hint="Do not retry. Tell the customer the refund already exists.")
```

- **The same request, repeated** (the same key): return the original result silently. This is recovery.
- **A new request for something already done** (a different key): refuse with `already_refunded`. This is a business rule, one refund per item.

The first protects against the machine failing. The second protects against the model, or the customer, asking twice.

The general principle is one of the most useful in distributed systems, and it applies to every agent that acts: you cannot guarantee that an action runs exactly once. You can guarantee that it runs *at least* once, by retrying, and that extra runs do nothing, by making it idempotent. Together those give the effect you wanted.

## Resuming

With the session on disk and the tools safe to repeat, resuming is short:

<!-- check: project/sahayak/agent.py -->
```python
    def resume(self, session: Session) -> Reply:
        """Continue a turn that was interrupted (crash, restart, deploy)."""
        self._close_open_calls(session, execute=True)
        return self._run(session)
```

First repair the history, then carry on with the ordinary loop. The repair finds every tool call that has no result and runs it:

<!-- check: project/sahayak/agent.py -->
```python
        answered = {m["tool_call_id"] for m in session.messages if m["role"] == "tool"}
        repaired = []
        for message in session.messages:
            repaired.append(message)
            for raw in message.get("tool_calls") or []:
                if raw["id"] in answered:
                    continue
                if execute:
                    args = raw["function"]["arguments"] or "{}"
                    call = ToolCall(id=raw["id"], name=raw["function"]["name"],
                                    args=json.loads(args) if isinstance(args, str) else args)
                    text, _ = self.execute(session, call)
                else:
                    text = "[not executed: the turn was stopped before this call ran]"
                repaired.append({"role": "tool", "tool_call_id": raw["id"], "content": text})
        session.messages = repaired
```

Each unanswered call is executed through the normal `execute` path, with every check, and with the *same* tool call ID as before, so the idempotency key is the same. If the refund had already happened, the store returns it. If it had not, it happens now. Either way the history ends up with a result for every request, and the loop continues as if nothing had gone wrong.

This is the same method yesterday's `_halted` used with `execute=False`. In that case a human has stopped the turn or the loop has given up, and running pending actions would be wrong. The pending calls are closed with a stub that says they did not run.

## What is and is not covered

Be precise about what you have built.

**Covered:** a crash at any point in a turn. The conversation survives, and no refund is doubled.

**Not covered:** tools that are not idempotent. Look at `issue_coupon`. It has a gate in Week 6 that allows one coupon per order, which happens to make a repeat harmless. `escalate_to_human` has no key. Resume a session that crashed mid-handover, and the human team gets two tickets. That is tolerable, and it is a decision. For every tool that changes something, you should be able to say what happens if it runs twice.

**Not covered:** the customer's side. If the process died after sending a reply but before saving, the customer may see the same reply twice. Systems that deliver messages need idempotency there too.

**A wider view.** What you built today, saving state after each step and replaying safely, is the core of what are called *durable execution* systems, which exist as products and frameworks. They generalise the same two ideas: a log of what happened, and steps that are safe to replay. Long-running agents, the kind that work for hours, depend on them. Anthropic's harness for multi-hour coding sessions rests on the same foundation: progress written to files, so that a fresh context can continue from where the last one stopped.

## Practice

### 1. Crash it (20 minutes)

`ScriptedModel` can raise an exception at any step, which simulates the process dying at that moment:

```python
from sahayak import Harness, ScriptedModel, PRESETS, Session, call

crash_script = [call("lookup_order", order_id="TA-1001"),
                call("issue_refund", order_id="TA-1001", sku="SP-150", reason="changed_mind"),
                RuntimeError("power cut")]
harness = Harness(ScriptedModel(crash_script), config=PRESETS["week5"], workdir="/tmp/scratch")
session = harness.start_session("C-101", "S-crash")
try:
    harness.handle(session, "Please return the Boom Mini from TA-1001.")
except RuntimeError as error:
    print("crashed:", error)
print("refunds after the crash:", len(harness.store.snapshot()["refunds"]))
```

The refund happened and the customer was told nothing. Now play the part of the restarted server: a new harness, the same shop, and the session loaded from disk.

```python
restored = Session.load("/tmp/scratch/sessions/S-crash.json")
fresh = Harness(ScriptedModel(['{"reply": "Your refund of ₹1,799 has been issued.", "status": "resolved", "citations": []}']),
                harness.store, PRESETS["week5"], workdir="/tmp/scratch")
print(fresh.resume(restored).text)
print("refunds after resuming:", len(harness.store.snapshot()["refunds"]))
```

Still one.

### 2. Crash it at the worst moment (25 minutes)

The exercise above crashed *after* the refund's result was saved. The dangerous case is a crash between the refund and the save. Build that state by hand: a session whose last message is the model's request for `issue_refund`, and a store in which that refund has already been written with the matching key. Read the test `test_resume_reruns_an_interrupted_tool_call_once` in `tests/test_harness.py`, then write your own version without looking at it again.

Then break it on purpose. In `issue_refund`, stop passing `idempotency_key` to the store, and run your test. Count the refunds. Put it back.

### 3. Rewrite save, load and repair (35 minutes)

Delete the bodies of `Session.save`, `Session.load` and `Harness._close_open_calls`, and write them again.

```bash
python -m unittest tests.test_harness.LoopTests
```

Then replace the atomic write with a plain `path.write_text(...)` and think through, on paper, what the file contains if the process dies when half the bytes are written. What would `Session.load` do with it?

### 4. A real kill (15 minutes)

Do it with the real process. Start a chat, send a message that needs a tool, and press Ctrl-C while the model is working. Then:

```bash
ls .sahayak/sessions/
python -m sahayak resume <session id>
```

### 5. Audit your tools (10 minutes)

For each of the four tools that change something (`issue_refund`, `cancel_order`, `issue_coupon`, `escalate_to_human`), write one line: what happens if this exact call runs twice? Which are safe already, which rely on some other check, and which are not safe?

## Check yourself

1. In the crash example, what are the two separate failures of the naive system?
2. Why does `Session.save` write to a temporary file and rename it?
3. Why is the checkpoint after the model's reply, before tools run, the important one?
4. After a crash you find a refund request with no result. Why can you not simply skip it, and why can you not simply run it again?
5. What is an idempotency key, and what is Sahayak's made of?
6. What is the difference between the two checks in `issue_refund`: the idempotency key and `already_refunded`?

<details>
<summary>Answers</summary>

1. The conversation is lost, and a side effect that already happened is about to be repeated.
2. A rename is atomic, so the file is always either the complete old version or the complete new one. Writing in place could leave a truncated file if the process died mid-write.
3. It records what the model asked for before anything is executed. After a crash, a request with no result marks exactly which action was in flight.
4. You cannot tell whether the crash came before or after the action. Skipping risks that it never happened. Repeating risks that it happens twice.
5. A unique label on a request that lets the receiving system recognise a repeat and return the original result instead of acting again. Sahayak's is the session ID plus the model's tool call ID.
6. The same key means the same request repeated, which returns the existing refund quietly: that is crash recovery. A different key for an item already refunded is a new request, refused by a business rule.

</details>

## Done when

- [ ] You have crashed a turn after a refund, resumed it, and counted one refund
- [ ] You have built the crash-before-save case by hand, and seen a double refund when the key is removed
- [ ] Your own `save`, `load` and `_close_open_calls` pass the loop tests
- [ ] You have a one-line answer, per tool, to "what if this runs twice?"
