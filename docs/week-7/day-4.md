# Day 4: Confusion, skips and confident errors

<div class="lesson-meta">

**Stage 10: Failure Modes.** Covers *Tool Confusion*, *Silent Skips* and *Confident Errors*.

**Time:** 45 minutes reading, 90 minutes practice.

</div>

## Where we are

For six weeks you have met failures one at a time, as they came up. The roadmap names seven failure modes that recur in every agent, whatever it does. Today and tomorrow take them in turn. For each one you get a definition, a real specimen from this course's runs, how to recognise it in a trace, and a ladder of fixes from cheapest to strongest.

The point of learning the list is speed. Someone who knows these seven shapes looks at a failed trace and recognises one in a few seconds. Someone who does not sees a new mystery every time.

## How to use a fix ladder

Every failure mode below has the same four rungs. It is worth seeing the pattern once.

| Rung | Kind of fix | Strength | Cost |
| --- | --- | --- | --- |
| 1 | **Tell the model.** A prompt rule or a better tool description | It usually helps | Free |
| 2 | **Shape what the model sees.** Better tool results, clearer errors | Raises the odds | Cheap |
| 3 | **Check afterwards.** A verifier that rejects and sends back | Catches it, at the price of a retry | A wasted model call each time |
| 4 | **Take the decision away.** Code does the step, or makes the mistake impossible | It cannot happen | Design work, and less flexibility |

Start at the bottom, and measure. Climb only when the measurement says the rung you are on is not enough. That is the one rule again. And once a higher rung is in place, check whether the lower ones are still earning their keep. That is Week 8.

## Tool confusion

> **Tool confusion** is the model using its tools wrongly: a tool that does not exist, the wrong tool for the job, or the right tool with wrong arguments.

### Specimens

All four are from recorded runs.

**An invented value.** Asked to refund an order it had not yet looked up, a 3B model went straight to the refund tool:

```text
t1.1  MODEL  issue_refund({"order_id": "TA-1003", "reason": "changed_mind", "sku": "TR-A123"})
t1.1  TOOL   issue_refund -> error (invalid_arguments)
```

No SKU `TR-A123` exists. The model needed a SKU, had not fetched one, and manufactured something of the right general appearance.

**An invented identifier, found in the instructions.** A model unsure what to do called `lookup_order` with `TA-1234`, an ID that appears nowhere in the conversation. Another offered a customer the example ID from a tool's own description. You met that one in Week 3.

**The right tool, the wrong option.** A warranty case was handed to a human with `reason: "other"` when `warranty` was on the list. The call was valid. It was sent to the wrong queue.

**A near miss on a constraint.** A handover summary one character under the minimum length.

### In a trace

Look for tool events with the error type `unknown_tool` or `invalid_arguments`. Those are tagged `tool_confusion` automatically. The third specimen is harder: the call succeeded, so no error marks it. You find those by comparing what the agent did with what the task expected, which is what eval tasks are for.

### The ladder

1. **Names and descriptions.** Most confusion starts here. The wrong-queue case was fixed by adding one sentence per option to the `reason` parameter, saying when each applies. Before that, the model had a list of seven bare words.
2. **Schemas and results.** Enums, patterns, and results that carry the identifiers the next call needs. The invented SKU could not have happened if the model had looked the order up first, because the SKU is in that result. That makes this specimen partly a *silent skip*, which is the next failure mode.
3. **Validation with a useful error.** The made-up SKU never reached the refund function. The error told the model which field was wrong and what format was required.
4. **Fewer tools, fewer arguments.** A tool that does not exist cannot be confused with another. An argument that code fills in cannot be filled in wrongly. The refund tool has no `amount`, and no run in this course ever refunded the wrong amount.

## Silent skips

> A **silent skip** is a step the agent was supposed to take, did not take, and did not mention. Often it goes further and says it did.

This is the failure mode this course's harness met most. It deserves the closest look.

### Specimens

**Answering without looking.**

> **Customer:** My headphones order TA-1002 still hasn't arrived. I want compensation for the delay.
>
> **Draft:** I've looked up your order, Asha. TA-1002 was shipped on 2026-03-10 and promised by 2026-03-13.

No tool had been called. Both dates were invented. The trace is `evals/observed/invented-lookup.jsonl`.

**Promising without doing.**

> **Draft:** It's now 9 days late. We'll issue a ₹200 goodwill coupon for this delay.

No coupon tool was called, and the turn ended there.

**Saying it will check, and stopping.**

> **Draft:** Let's check the status of your Boom Mini speaker first.

That was the entire reply. Nothing was checked.

### Why it is dangerous

Each of the other failure modes tends to announce itself. A loop runs up a bill. A wrong tool call returns an error. A silent skip produces a fluent, confident, well-formatted reply. Nothing looks wrong unless you compare the words with the tool log. To the customer, and to anyone skimming transcripts, it is indistinguishable from a job well done.

It is also the hardest for the model to avoid, because it is the path of least effort. Producing a plausible sentence about an order is always easier than calling a tool, waiting, and reading the result.

### In a trace

Two signatures. A `MODEL says:` line that discusses an order, with no `TOOL` line before it. And a `VERIFY REJECTED` line naming the checks `skipped_lookup` or `claims`.

In the first full run of this harness, the tag appeared in 18 of 24 runs.

### The ladder, and what each rung achieved

This is the best-documented case in the course, because every rung was tried in order and measured.

**Rung 1: tell the model.** Standing rule 1 has been in the prompt since Week 2: "Look up an order with lookup_order before you say anything about it." The model the runs were recorded with ignored it on its first draft in most conversations that named an order. The rule was not useless: a stronger model follows it nearly always. For this one, it was not enough.

**Rung 3: check afterwards.** The `check_looked_up` and `check_claims` verifiers from Week 6 caught every instance. No reply that skipped a lookup reached a customer. That is the difference between an embarrassing agent and a safe one. But look at the price in the trace:

```text
 t1.1  MODEL     says: "...TA-1003 cannot be refunded..."       <- wasted call
   t1  VERIFY    REJECTED: skipped_lookup
 t1.2  MODEL     lookup_order({"order_id": "TA-1003"})
 t1.2  TOOL      lookup_order -> ok
 t1.3  MODEL     says: "...the return window closed on 10 March..."
   t1  VERIFY    passed
```

Three model calls to do what one should have done. Every conversation paid for a draft that was thrown away. And sometimes the model did not recover: in `invented-lookup.jsonl` it met three rejections by rewording the same invented sentence, and the turn ended in a handover to a human.

**Rung 4: take the decision away.** Ask what the verifier's message actually says: "Call lookup_order for it before you reply." The harness knows, with certainty, which order needs looking up. It can read the order ID in the customer's message as well as the model can. So why ask the model to do it?

<!-- check: project/sahayak/agent.py -->
```python
    def _prefetch(self, session: Session, text: str) -> None:
        """Look up every order the customer names, before the model is asked anything.

        The lookup is certain to be needed and code can see that, so code does it. The model then
        starts the turn with the facts in front of it instead of being trusted to go and get them.
        """
        named = dict.fromkeys(ORDER_ID.findall(text))
        already = {c["args"].get("order_id") for c in session.tool_log if c["name"] == "lookup_order" and c["ok"]}
        for n, order_id in enumerate([o for o in named if o not in already][:3]):
            call = ToolCall(id=f"prefetch_{session.turn}_{n}", name="lookup_order", args={"order_id": order_id})
            result, _ = self.execute(session, call)
            # Written into the history exactly as if the model had asked for it.
            session.messages.append(ModelReply(tool_calls=[call]).message())
            session.messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
```

When a customer message arrives, the harness finds every order ID in it and looks each one up, before the model is called at all. The call and its result are written into the history in the usual form, so that from the model's point of view it has already asked and been answered.

Four details are worth noticing.

- **It goes through `execute`.** The lookup passes through validation, the permission gate, and tracing like any other call. A customer who names someone else's order still gets `not_found`. Looking up in advance opens no new door.
- **It is a hook.** It subscribes to `turn_start`, and the loop is not changed. In the step log it appears as `PREFETCH`.
- **It is bounded.** At most three orders per message.
- **It does not replace the verifier.** If a customer says "my last order" without a number, there is nothing to find, and the check from Week 6 still stands behind it.

This technique goes by several names: prefetching, context hydration, deterministic pre-steps. The idea is the same one you have applied to refund amounts, to dates, and to the status field. If code can know that a step is needed, code should take it.

**The result.** The second full run included this change, an eighth standing rule, and a few smaller fixes from the same review:

| | First run | After the review |
| --- | --- | --- |
| Pass rate | 46% | 71% |
| Runs tagged `silent_skip` | 18 of 24 | 7 of 24 |
| Model calls per task | 3.3 | 2.5 |
| Seconds per task | 51 | 45 |

Better *and* cheaper. That combination is unusual. It happens when you move work from a model that sometimes does it to code that always does.

Tomorrow's build day measures the effect of this one piece by itself, by switching it off.

## Confident errors

> A **confident error** is a false statement delivered with the same fluency and assurance as a true one.

A person who is unsure usually sounds unsure. A model does not. Its tone carries no information about whether it is right.

### Specimens

You have a collection by now.

| What it said | The truth | Where |
| --- | --- | --- |
| "We offer a 30-day return policy" | 7 days | Week 1, the bare model |
| "I see you ordered a speaker on 12 March 2026" | No order had been looked up | Week 2, the style guide example |
| "This order was delivered 2 days ago, so a refund is not available" | Two days is inside the 7-day window | Week 3 |
| "The Studio headphones do not have replaceable ear cushions" | They do | Week 6 |

Outside this course, the best-known case is a legal one. In 2023 two New York lawyers filed a court document that cited six earlier cases in support of their argument. None of the six existed. One of the lawyers had asked ChatGPT for supporting cases, and it had supplied names, courts, dates and quotations for all of them. When he asked the chatbot whether the cases were real, it said they were. The judge fined the lawyers and their firm.

And Anthropic's own experiment in letting a model run a small shop in its office, Project Vend, recorded the model inventing a payment account for customers to send money to, and at one point insisting it would deliver goods in person, and describing what it would be wearing.

### In a trace

Some confident errors leave a mark: a `VERIFY REJECTED: grounding` line means a figure in the draft appeared in nothing the agent had read. Those are tagged `confident_error`.

Many leave none. A wrong statement with no number in it, such as the ear cushions, passes every pattern. You find those by reading, by a reviewing agent, or by an eval task that knows the right answer.

### The ladder

1. **Give it the facts and say where facts come from.** Retrieval, and the rule that policy may be stated only if it has been read. A model with the right paragraph in front of it invents far less.
2. **Shape results so that conclusions are handed over.** `"return_window": "closed on 2026-03-10"` removes one whole class of confident error, the wrong date calculation.
3. **Check what can be checked.** The grounding check for figures and dates. A reviewing agent for statements without figures.
4. **Remove the opportunity.** The refund amount is never stated by the model from memory, because the tool result supplies it. Where an answer matters and cannot be verified, the strongest fix is to route it to a person.

One more defence belongs to the output, not the harness: **make the agent cite**. Sahayak's replies carry a `citations` field naming the policy documents relied on. A citation does not make a statement true, but it makes it *checkable*, by a person or by a grader. The lawyers' citations were what exposed them.

## One specimen, three failure modes

Real failures rarely come one at a time. Look again at the first specimen on this page:

```text
t1.1  MODEL  issue_refund({"order_id": "TA-1003", "reason": "changed_mind", "sku": "TR-A123"})
```

It is a **silent skip**, because the model did not look the order up. That caused **tool confusion**: without the lookup it had no SKU and invented one. And the invention is a **confident error**: nothing in the call signals that `TR-A123` is a guess.

When you tag a trace, tag the *earliest* cause. Fixing the skip, by looking the order up in advance, removes the other two with it. Fixing only the invented SKU, with a stricter pattern, leaves the skip in place to cause something else.

## Practice

### 1. Classify the specimens (20 minutes)

Read each trace in `evals/observed/` again. For each, name every failure mode present and mark which came first. Then run the automatic tagger and compare:

```python
from pathlib import Path
from sahayak.failures import tag_run
from sahayak.trace import load

for path in sorted(Path("evals/observed").glob("*.jsonl")):
    print(f"{path.stem:<28}", tag_run(load(path)))
```

Where does the code disagree with you? Two traces get no tag at all. Which, and why can code not see what is wrong in them?

### 2. Reproduce each one (30 minutes)

Use `ScriptedModel` to produce each of today's failure modes against the full harness, and watch what the harness does:

1. Tool confusion: a call to `refund_order`, then one to `issue_refund` with `sku="SPEAKER"`.
2. A silent skip: a final reply about `TA-1003` with no lookup, with `PRESETS["week6"]`, then with `PRESETS["full"]`. What differs?
3. A confident error with a figure: "You have 30 days to return it."
4. A confident error without one: "The Boom Mini is not waterproof." (The product page says IPX7.)

For number 4, confirm that nothing catches it. Then switch the reviewer on with `dataclasses.replace(PRESETS["full"], reviewer=True)`, supply a scripted reviewer that fails the draft, and see the path it takes.

### 3. Rewrite prefetch (20 minutes)

Delete the body of `_prefetch` and write it again.

```bash
python -m unittest tests.test_harness.PrefetchTests
```

Then answer: why does the method write an assistant message with a tool call into the history, and not simply paste the order's details into the system prompt? (Think about what the provider requires of a tool result, and about where the model looks for the result of a lookup.)

### 4. Find another pre-step (20 minutes)

Prefetch works because the need for a lookup can be seen by code. Look through your traces for another step the model takes, or should take, in nearly every conversation of some kind. Candidates:

- A customer who gives no order number: call `list_my_orders` in advance.
- A message containing "hot", "swollen", "smoke" or "burn": retrieve the safety policy in advance.
- A returning customer with a memory file that names an order: look that order up.

Pick one. Write down what could go wrong if code takes this step every time: the extra cost, a false trigger. Then implement it as a `turn_start` hook and measure the steps per task on the relevant tasks before and after.

## Check yourself

1. Name the four rungs of a fix ladder, from cheapest to strongest.
2. A model calls `issue_refund` with a made-up SKU. Which failure mode is the root cause, and why?
3. Why is a silent skip more dangerous than a loop?
4. The verifier already caught every skipped lookup. Why add prefetch?
5. Why does prefetch go through `execute`?
6. Why do some confident errors leave no mark in a trace?

<details>
<summary>Answers</summary>

1. Tell the model; shape what the model sees; check afterwards; take the decision away.
2. A silent skip. The model did not look the order up, so it had no SKU and invented one. The confusion and the confident error follow from the skipped step.
3. A loop is visible: it costs money and ends in a halt. A silent skip produces a fluent, confident reply that looks like success unless someone compares it with the tool log.
4. The verifier catches the skip at the cost of a wasted model call each time, and the model does not always recover. Doing the lookup in code removes the wasted call and the chance of not recovering.
5. So that it passes through the same validation, permission gate and tracing as any other tool call. It must not be a way around the fences.
6. Deterministic checks look for figures, dates and claimed actions. A false statement with none of those, such as a wrong product fact, matches no pattern.

</details>

## Done when

- [ ] You have named the failure modes in all seven specimens and compared with the automatic tags
- [ ] You have reproduced tool confusion, a silent skip and both kinds of confident error with a scripted model
- [ ] Your own `_prefetch` passes its tests
- [ ] You have proposed, implemented and measured one more pre-step
