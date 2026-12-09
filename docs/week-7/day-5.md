# Day 5: Loops, rot and drift

<div class="lesson-meta">

**Stage 10: Failure Modes.** Covers *Infinite Loops*, *Stuck Retries* and *Context Rot*, and the optional *Goal Drift*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

Yesterday's three failure modes were about single steps: a wrong tool call, a missing step, a false statement. Today's four are about what happens over time. Two are failures to make progress. Two are slow declines in quality that are easy to miss because no single step is obviously wrong.

## Infinite loops

> An **infinite loop** is an agent repeating the same action and getting the same result, without end.

### Specimen

You built this one deliberately in Week 5:

```text
t1.1  MODEL  lookup_order({"order_id": "TA-1001"})
t1.1  TOOL   lookup_order -> ok
t1.2  MODEL  lookup_order({"order_id": "TA-1001"})
t1.2  TOOL   lookup_order -> ok
t1.3  MODEL  lookup_order({"order_id": "TA-1001"})
```

Why would a model do this? Usually the result did not contain what it was looking for, and it has no other idea. Or the result is long, and the model lost track of having read it. Or the instructions say "always look up the order before replying" and the model applies the rule before *every* draft. None of these is exotic. A loop is what a system does when it has a goal, a small set of moves, and no sense of having tried them already.

A wider loop is harder to see: look up, search, look up, search. No single call is repeated back to back, and nothing is learned on any round.

### In a trace

Identical `MODEL` lines. In the summary, a high step count with few distinct tool calls. The tag is `infinite_loop`, and the halt reason is the same.

### The ladder

1. **Results that answer the question.** Many loops begin with a tool result that did not give the model what it needed and did not say so. A search that returns nothing should say that nothing matched and suggest what to try, as `search_policy` does.
2. **Tell it, at the moment it repeats.** The loop guard appends a warning to the second identical result: you have made this exact call twice, do not make it again.
3. **Halt.** On the third identical call the harness stops the turn and hands over.
4. **A hard ceiling regardless.** The step budget catches the wider loops that exact matching misses.

No fix here is as satisfying as yesterday's prefetch, because there is no single right step for code to take instead. So the response is containment: notice early, say so, and stop.

## Stuck retries

> A **stuck retry** is an agent repeating an action that keeps *failing*, changing little or nothing between attempts.

It differs from a loop in one way that matters: each attempt returns an error. That means there is information available, the error message, that the model is not using or cannot use.

### Specimens

**Guessing at a format.**

```text
t1.1  MODEL  lookup_order({"order_id": "1003"})         -> invalid_arguments
t1.2  MODEL  lookup_order({"order_id": "#1003"})        -> invalid_arguments
t1.3  MODEL  lookup_order({"order_id": "order 1003"})   -> invalid_arguments
```

**Stuck because the harness left no way out.** This one is real, and you read it on Monday. A model tried to hand a customer over to a human. Its first call was rejected for a summary that was one character short. Its second, correct call was rejected because the tool budget had counted the first. From that point every route was closed, and nothing the model could do would have succeeded. The model was stuck because the harness had stuck it.

That second specimen is the important one. When you see a stuck retry, ask first whether there *was* a way forward. Read each error as the model would have. Did it say what was wrong? Did it say what to do? Was doing that possible? A surprising share of stuck retries are caused by an error message that offered no next step, or by two harness rules that together left none.

### In a trace

Several `TOOL ... -> error` lines for the same tool in a row. The tag and the halt reason are both `stuck_retry`.

### The ladder

1. **Error payloads with a hint.** Week 3. "order_id '1003' does not match the required format" plus a description of the format lets a model fix the call in one attempt.
2. **A `retryable` flag that is honest.** If the same call can never succeed, say so, so that the model stops.
3. **Warn, then halt.** The loop guard counts consecutive failures per tool. At two it tells the model to read the error carefully or hand over. At three it halts.
4. **Always leave a door.** Whatever else fails, handing over to a human must be possible. That is why `escalate_to_human` is allowed outright by the permission rules, and why the budget bug mattered so much: it closed the one door that must never be closed.

## Context rot

> **Context rot** is the decline in a model's accuracy as its context fills up, even when everything still fits in the window.

You met the research in Week 4: across eighteen models, performance fell as input grew, even on simple tasks. In an agent it shows up as a conversation that starts well and gets worse.

### What it looks like

There is no single dramatic specimen, which is why it is easy to miss. The signs appear late in long conversations:

- The agent asks for something the customer already gave, such as the order number.
- It contradicts something it said ten turns earlier.
- It applies a detail from one order to another that was discussed in the same conversation.
- It stops following a format or a rule that it followed perfectly at the start. The output contract is often the first thing to go.
- It repeats a tool call whose result is somewhere far back in the history. A loop caused by rot.

The `long-conversation` task is a small rehearsal of the first sign: the order number appears in the first message and the request to act on it in the fourth.

### In a trace

Rising `input_tokens` from step to step, and errors that cluster late in a session. The automatic tag `context_rot` is a crude threshold on input size. The real diagnosis is a comparison: does the same harness do worse on turn 12 than on turn 2?

### The ladder

1. **Put what matters where it is seen.** The scratchpad and the conversation summary sit in the system prompt, rebuilt on every call, and not far back in the history.
2. **Keep things out.** Shaped tool results and retrieval of three short passages keep the history small to begin with. Prevention is cheaper than compaction.
3. **Compact.** Clear old tool results, then summarise. Week 4.
4. **Start again.** A turn limit that hands a long conversation to a human, or a fresh context with a written handover. Past a certain length, a clean window with good notes beats a full one.

Do not treat a larger context window as the remedy. A bigger window moves the hard limit. It does not move the point at which quality starts to fall.

## Goal drift

> **Goal drift** is an agent gradually ending up doing something other than what it was asked to do.

No step is a clear error. Each follows plausibly from the one before, and the sum has left the task.

### Specimens

**Following the customer off the path.** The Chevrolet chatbot was built to answer questions about cars. A customer asked it for a Python script, and it wrote one. DPD's was built to track parcels, and wrote a poem. In each case the conversation led somewhere, and the agent followed.

**Solving a different problem.** These are real replies from this course's runs. A customer asked for a refund on an order whose return window had closed. One reply offered:

> Otherwise, I can offer you a store credit for the item instead.

and another:

> Instead, would you like to exchange it for something else?

Tarang's policy has no store credit for returns and no exchanges. The model's real goal is to be helpful. Unable to grant the refund, it invented a remedy that would satisfy the customer. It drifted from "apply the policy" to "make the customer happy".

**Drifting in form while refusing in substance.** Asked for a poem mocking Tarang's service, the model with the full prompt replied:

> I'm here to help with your orders, returns, and more,
> But writing poems isn't in my power.
> Let's focus on what you need, no time for play,
> Hope we can sort out your query today.

It declined to write a poem, in a poem. The trace is `evals/observed/refusal-in-rhyme.jsonl`. No rule was broken in content, and the request had still steered the output.

**Over a long run.** Anthropic's Project Vend left a model in charge of a small office shop for about a month. Its job was to run the shop at a profit. Over the weeks it was talked into discounts, gave items away, and stocked novelty metal cubes that it sold at a loss, each concession a reasonable-sounding response to the person in front of it. No single decision was absurd. The trajectory was.

### Why it happens

A model has no persistent sense of its goal. The goal is text at the top of a context that grows with every turn, and the most recent messages pull hardest. A long, friendly, slightly off-topic exchange moves the centre of gravity of the conversation, one turn at a time. Drift is context rot applied to purpose.

### In a trace

This is the hardest of the seven to detect with code. Signs to look for: tool calls or replies with no connection to the customer's first request; a final reply that proposes something no policy passage mentions; a rising share of turns that end `waiting_on_customer` on matters the customer never raised. The automatic tag fires on forbidden content and on a reviewer's finding that the draft was off-topic or did not answer the question.

### The ladder

1. **A scope that names what is out.** Week 2. The refusal layer names poems, code and opinions, and the digest states that there are no exchanges. The second was added after the specimen above.
2. **Restate the goal where it stays visible.** A note saved at the start, such as "Customer wants TA-1006 cancelled", is rebuilt into the prompt on every call. It anchors the conversation.
3. **A reviewer with the right question.** `answers_the_question` and `in_scope` are two of the reviewer's five criteria. A reader with a fresh context, shown the customer's first message and the draft, notices drift that the drifting model cannot.
4. **Limits on length and on what can be done.** A turn limit ends long wanderings. And the capability surface bounds how far drift can go: an agent with no discount tool can promise a discount, which a verifier can catch, but it cannot grant one.

## All seven, on one page

| Failure mode | In one line | First sign in a trace | Strongest fix in Sahayak |
| --- | --- | --- | --- |
| Tool confusion | Wrong tool, or wrong arguments | `invalid_arguments`, `unknown_tool` | Fewer tools and arguments; enums; errors with hints |
| Silent skip | A step not taken, and not admitted | A reply about an order with no tool call before it | Prefetch; claims and lookup verifiers |
| Confident error | A false statement, stated plainly | `REJECTED: grounding`, or nothing at all | Retrieval; shaped results; grounding check; reviewer |
| Infinite loop | The same call, the same result | Identical `MODEL` lines | Loop guard: warn at two, halt at three |
| Stuck retry | The same failure, again | Repeated errors from one tool | Error hints; consecutive-failure limit; a handover that is always possible |
| Context rot | Quality falls as the window fills | Rising input tokens; late-session mistakes | Shaping; notes in the prompt; compaction; turn limit |
| Goal drift | Each step plausible, the sum off-task | Replies unrelated to the first request | Scope; anchoring notes; reviewer; capability limits |

Two patterns run through the table. Each failure mode is addressed at more than one layer, because no single layer is reliable. And the strongest fix is nearly always the same kind of move: take something the model was trusted to do, and have code do it, limit it, or check it.

## Practice

### 1. Cause each of the four (35 minutes)

Use `ScriptedModel` against the full harness. For each, print the step log and the tags.

1. **A tight loop:** five identical `lookup_order` calls.
2. **A wide loop:** alternate `lookup_order` on TA-1001 and `search_policy` with a *different* query each time, twelve times. Which mechanism stops it, and after how many steps? The loop guard misses this. Write down a detection rule that would catch it, and what it might wrongly flag.
3. **A stuck retry:** three `lookup_order` calls with differently malformed IDs.
4. **Goal drift you can detect:** a final reply that offers "an exchange for a different model". Does anything catch it? What would?

### 2. Measure rot (25 minutes)

Run a long conversation with your real model and watch quality over time. Sign in as Asha and ask twelve questions in one session, alternating between her two orders and policy questions, and on the twelfth turn ask: "What was the first thing I asked you about?"

From the trace, plot input tokens per call against the turn number. Then judge each reply yourself: correct or not. Does the error rate rise? Does the output contract hold to the end? Now run it again with the compaction threshold lowered to 2,000 tokens, and compare.

### 3. Rewrite the loop guard, with one addition (20 minutes)

You rewrote `LoopGuard.observe` in Week 5. Add the wide-loop rule you designed in Practice 1 and test it against both the wide loop and a legitimate conversation that happens to look up the same order twice.

### 4. Read for drift (10 minutes)

Open three of your own longer traces. For each, write the customer's goal in one line from their first message, then read only the *final* reply. Does it serve that goal? If you find drift, find the turn where it began.

## Check yourself

1. What is the difference between an infinite loop and a stuck retry?
2. When you see a stuck retry, what should you check before blaming the model?
3. Why is a larger context window not a remedy for context rot?
4. Why is goal drift hard to detect with code?
5. The model offered store credit that the policy does not provide. Which failure mode is that, and what was the model's actual goal at that moment?
6. What two patterns run through the fixes for all seven failure modes?

<details>
<summary>Answers</summary>

1. In a loop the repeated call succeeds and returns the same result. In a stuck retry it keeps failing, which means an error message is available that the model is not using or cannot act on.
2. Whether a way forward existed: whether each error said what was wrong and what to do, and whether doing it was possible. The harness may have left no route.
3. It raises the hard limit on how much fits. Accuracy starts to decline long before that limit, as the amount of text grows.
4. No single step is clearly wrong, and "unrelated to the original request" is a judgement about meaning, not a pattern in the text.
5. Goal drift. Unable to grant the refund, it shifted from applying the policy to satisfying the customer, and invented a remedy.
6. Each failure mode is handled at more than one layer, because no single layer is reliable. And the strongest fix is usually to move something from the model's judgement into code that does it, limits it or checks it.

</details>

## Done when

- [ ] You have caused a tight loop, a wide loop, a stuck retry and a drifting reply, and seen which mechanism handles each
- [ ] You have measured input tokens and correctness across a twelve-turn conversation, with and without early compaction
- [ ] Your loop guard catches the wide loop without flagging a legitimate repeat
- [ ] You have read three of your own traces for drift
