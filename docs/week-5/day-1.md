# Day 1: Budgets and halting rules

<div class="lesson-meta">

**Stage 5: The Agent Loop.** Covers *Perceive-Plan-Act* (second pass), *Turn Limits*, *Step Budget*, *Halting Rules*, and the optional *Max Iterations*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

The loop you wrote in Week 1 had one line of protection: `for _ in range(max_steps)`. When the count ran out, the customer received the text "(gave up: too many steps)". That is a limit, but it is not a plan. Today you decide, for every way a turn can end, what the customer sees and what state the conversation is left in.

## Who gets to end a turn

In the Week 1 loop, the turn ended when the model replied without asking for a tool. The model alone decided it was finished. That is the weakest possible arrangement, because the model can be wrong about being done in both directions: it can stop too early, claiming work it has not done, or never stop.

A real harness has several parties who can end a turn, and each needs a rule.

| Who ends it | When | Example |
| --- | --- | --- |
| The model | It gives an answer | The normal case |
| A verifier | The answer passes, or fails too many times | Week 6 |
| A budget | A count runs out | Too many steps, too many turns |
| A detector | The model is going in circles | The same call three times (tomorrow) |
| The outside world | The provider is down | After retries are exhausted (tomorrow) |
| A human | Someone pulls the switch | The kill switch (Week 6) |

> A **halting rule** is a condition under which the harness stops the loop, together with what happens next.

The second half of that definition is the part people leave out. "Stop after eight steps" is half a rule. "Stop after eight steps, hand the conversation to a human with a note, and tell the customer so" is a rule.

## Budgets

A budget is a halting rule based on a count. Sahayak has four.

**Step budget.** The number of model calls allowed in one customer turn. This is the Week 1 limit under its proper name. It bounds the cost of a single message and stops a confused model from spinning.

**Turn limit.** The number of customer turns in a session before a human takes over. A conversation still unresolved after twelve exchanges is not going well, and more of the same will not fix it. This limit protects the customer's patience more than your budget.

**Money.** The ledger from setup. It is a budget across all sessions, not one conversation, and it ends in an exception because it protects *you*.

**Max iterations.** The roadmap lists this as a separate optional idea, and it is worth understanding why. Loops nest. Inside one turn there is the step loop. In Week 6 a rejected answer will send the model back for another try, which is a loop within that. A retry on a failed model call is a loop within *that*. Three nested limits of 8, 3 and 4 allow 96 model calls for one customer message. A max-iterations limit is a single hard ceiling on the outermost count, however the inner loops are arranged. Sahayak gets this by construction: every attempt at an answer, whether accepted or rejected, uses up one step of the same eight. The inner loops cannot multiply the outer one.

<!-- check: project/sahayak/config.py -->
```python
    # Week 5: loop controls
    max_steps: int = 8          # model calls per customer turn
    max_turns: int = 12         # customer turns before a human takes over
    loop_guard: bool = True     # repeated-call detector, stuck-retry breaker, graceful halt
```

### Where the numbers come from

Eight and twelve are not magic. Choose budgets from data.

Look at your traces. The known-good solutions to the 24 graded tasks need at most three model calls in a turn. Real runs with a small model, including rejected drafts and repaired tool calls, needed up to five on the tasks that eventually succeeded. A budget should sit a little above what successful runs actually use. Too low, and you cut off conversations that were about to succeed, and each of those becomes an unnecessary handover. Too high, and a stuck conversation burns money and the customer's time before anyone notices.

Budgets are worth revisiting whenever the harness changes. A harness that adds a reviewing agent needs more steps. One that looks orders up in advance needs fewer.

## Stopping well

Here is the difference between a limit and a plan. The same runaway model, in last week's harness and this week's:

```text
week 4:  (the agent stopped without an answer: step_budget)
```

```text
week 5:  I am sorry, I could not complete this for you just now. I have passed your conversation
         to a human colleague, who will reply within 1 business day. You will not need to repeat yourself.
```

In the first, the customer is left with a message that means nothing to them, and nobody at Tarang knows it happened. In the second, the customer knows what happens next, a human has the case in a queue, and a note explains what the agent had found before it stopped.

> **Graceful halting** means that when the harness ends a turn, the customer gets a truthful and useful reply, and the conversation is left in a state from which someone else can continue.

Inside the loop, any party that wants to end the turn raises one exception:

<!-- check: project/sahayak/agent.py -->
```python
class Halt(Exception):
    """Raised inside the loop when the harness, not the model, decides the turn is over."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
```

and one method decides what every ending looks like:

<!-- check: project/sahayak/agent.py -->
```python
    def _halted(self, session: Session, reason: str, step: int) -> Reply:
        """The harness ended the turn. Leave the conversation in a state a human can pick up."""
        self.hooks.emit("halt", session=session, reason=reason)
        self._close_open_calls(session)
        if reason == "kill_switch":
            text, status = UNAVAILABLE_TEXT, "unavailable"
        elif self.config.loop_guard:
            if session.status != "escalated":
                summary = f"Automatic handover, agent stopped ({reason}). {memory.session_digest(session)}"
                self.store.escalate(session.customer_id, "other", "normal", summary)
                memory.write_handoff(self.workspace.resolve("handoffs"), session, f"auto:{reason}", summary)
                session.status = "escalated"
            text, status = HANDOVER_TEXT, "escalated"
        else:
            text, status = f"(the agent stopped without an answer: {reason})", "error"
        session.messages.append({"role": "assistant", "content": text})
        return Reply(text, status, steps=step, halted=reason)
```

Read it in order:

1. **Announce.** Anything listening, such as the trace you build in Week 7, is told why the turn was halted.
2. **Tidy the history.** If the model was stopped between asking for a tool and receiving its result, the history has a request with no answer, and the provider will reject the next message. `_close_open_calls` adds a stub result for each. You will read it on Day 3.
3. **Hand over.** A handover is created in the shop's system *by the harness*. The model is not asked to do it, because the model is the thing that just failed. The summary is built from the tool log and the scratchpad, using last week's `session_digest`, and the handoff note is written to disk.
4. **Tell the customer the truth.** The text is fixed, written by a person, and correct whatever the model was doing when it was stopped.
5. **Record the reply** in the history, so that the conversation reads sensibly if the customer writes again.

The `reason` travels all the way to the `Reply`, so the caller knows that this was a halt and why.

Every reason a turn can be halted, in the finished harness:

| Reason | Raised when | Built in |
| --- | --- | --- |
| `step_budget` | The turn used all its model calls | Today |
| `turn_limit` | The session passed its limit of customer turns | Today |
| `infinite_loop` | The same tool call was made three times | Tomorrow |
| `stuck_retry` | One tool failed three times in a row | Tomorrow |
| `model_unavailable` | The provider failed after all retries | Tomorrow |
| `verification_failed` | The model could not produce an acceptable reply | Week 6 |
| `kill_switch` | An operator stopped the agent | Week 6 |

A short list like this is a property worth having. When someone asks "what happens if...?", you can answer from a table.

### The cost of stopping

A halt that hands over to a human is safe, and it is not free. Every automatic handover is work for a person and a wait for the customer. A harness that halts too readily is a slow and expensive way of forwarding messages to the human team. From Week 8 you will track this as the **human review rate**, and in particular the share of handovers that should not have been needed. Keep it in mind when you choose numbers: the budget that never cuts off a good conversation and the budget that never lets a bad one run are in tension, and you are choosing a point between them.

## The loop, finished

This is the loop as it stands at the end of the course. You wrote its skeleton in Week 1. Find the three phases again.

<!-- check: project/sahayak/agent.py -->
```python
            for step in range(1, cfg.max_steps + 1):
                self._check_stop()
                if cfg.compaction:
                    compact(session, self.model, cfg.compact_at_tokens)

                reply = self._ask_model(session, step)                      # THINK
                session.messages.append(reply.message())
                self._checkpoint(session)

                if reply.tool_calls:                                        # ACT
                    for call in reply.tool_calls:
                        text, ok = self.execute(session, call, step)
                        verdict = guard.observe(call.name, call.args, ok) if guard else None
                        if verdict and verdict[0] == "warn":
                            text += "\n\nNOTE FROM THE SUPPORT SYSTEM: " + verdict[1]
                        session.messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
                        if verdict and verdict[0] == "halt":
                            raise Halt(verdict[1])
                    self._checkpoint(session)
                    continue                                                # OBSERVE: back to the model
```

Compare it with the Week 1 version. The shape is identical: ask the model, run the tools it requests, feed the results back, repeat. What has been added are single lines at the joints:

- `_check_stop()` before each step (Week 6)
- `compact(...)` before each model call (Week 4)
- `_checkpoint(...)` after the model replies and after tools run (Day 3)
- `guard.observe(...)` after each tool call (tomorrow)
- `execute(...)` in place of a bare function call (Week 3)

That is what "the harness attaches to the loop" means in practice. Each addition is a line at a joint, and the cycle itself has not changed since Week 1.

The rest of the body handles a candidate answer, and belongs to Week 6. The loop ends like this:

<!-- check: project/sahayak/agent.py -->
```python
            raise Halt("step_budget")
        except Halt as halt:
            self._scrub(session, rejected)
            return self._finish(session, self._halted(session, halt.reason, step))
```

Running out of steps is not a special case. It raises the same `Halt` as everything else and goes through the same ending.

## Practice

### 1. Watch a turn run out (20 minutes)

Script a model that never answers, and compare last week's harness with this week's:

```python
from sahayak import Harness, ScriptedModel, PRESETS, call

runaway = [call("search_policy", query=f"refund policy attempt {n}") for n in range(20)]
for preset in ("week4", "week5"):
    harness = Harness(ScriptedModel(list(runaway)), config=PRESETS[preset], workdir="/tmp/scratch")
    session = harness.start_session("C-101")
    reply = harness.handle(session, "Can I get a refund?")
    print(preset, "|", reply.status, "|", reply.halted, "|", reply.text[:70])
    print("   handovers in the shop:", harness.store.snapshot()["escalations"])
```

Then find and read the handoff note that the Week 5 run wrote under `/tmp/scratch/handoffs/`.

### 2. Rewrite the ending (35 minutes)

Delete the body of `_halted` and write it again. Then:

```bash
python -m unittest tests.test_harness.LoopTests
```

Think about one design question while you do it: when a turn is halted, should the fixed reply mention *why*? Write down your answer and the reason. (Consider what a customer could do with the words "step budget exceeded", and what an attacker could learn from them.)

### 3. Choose your budgets from data (25 minutes)

Run the scorecard once with the Week 5 harness, then look at how many steps each task used:

```bash
python -m evals.run --preset week5
python -c "
import json
for r in json.load(open('evals/results/week5.json'))['results']:
    print(r['passed'], r['steps'], r['task'], r['halts'])
"
```

From those numbers decide `max_steps` for your model. Which passing task used the most? Did any task halt on `step_budget` when it looked as if one more step would have finished it? Change the default in `config.py` if your data says so, and note the reason in `PROGRESS.md`.

### 4. A turn limit by hand (10 minutes)

Set `max_turns` to 3 with `dataclasses.replace`, have a four-turn chat through a short script, and confirm that the fourth turn is handed over. Then decide: is 12 right for Tarang? What would you want to know about real conversations before setting it?

## Check yourself

1. In the Week 1 loop, who decided when a turn was over, and why is that weak?
2. What are the two halves of a halting rule?
3. Why can nested loops with small limits still allow a very large number of model calls, and how does Sahayak avoid it?
4. When a turn is halted, why does the *harness* create the handover instead of asking the model to call `escalate_to_human`?
5. Why should a budget be chosen from trace data, and what goes wrong on each side if it is not?
6. What is the cost of a harness that halts very readily?

<details>
<summary>Answers</summary>

1. The model, by replying without a tool call. It can be wrong in both directions: stopping early with work undone, or never stopping.
2. The condition that stops the loop, and what happens next: what the customer is told and what state the conversation is left in.
3. Limits multiply: 8 steps, 3 revisions and 4 retries allow 96 calls. In Sahayak every attempt at an answer, accepted or not, uses one of the same eight steps, so inner loops cannot multiply the outer count.
4. The model is what just failed. Whether it was looping, stuck or unavailable, it cannot be relied on to carry out the handover. Code can.
5. Data shows what successful runs actually need. Too low a budget cuts off conversations that would have succeeded, creating needless handovers. Too high lets stuck conversations waste money and the customer's time.
6. Every halt becomes work for a human and a delay for a customer. The agent turns into an expensive way to forward messages.

</details>

## Done when

- [ ] You have seen the same runaway model end ungracefully on `week4` and gracefully on `week5`, and read the handoff note
- [ ] Your own `_halted` passes the loop tests
- [ ] You have chosen `max_steps` from your own results and written down why
