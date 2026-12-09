# Day 6: Build day, failure review

<div class="lesson-meta">

**Stages 9 and 10: Observability, and Failure Modes.** Milestone for the week.

**Time:** 2 to 3 hours, almost all hands-on.

</div>

## Today's goal

Do one complete failure review of your own harness: run the tasks, read every failure, decide whose fault each one is, fix the most common cause, and measure again. This is the working routine of harness engineering. Everything else in the course exists to make it possible.

Before you do yours, here is one in full. It is the actual review carried out on this course's harness while the course was being written. It is shown without tidying, including the parts that did not work.

## A real failure review

### The first run

The complete harness was run for the first time against all 24 tasks with `qwen2.5:7b`.

```text
pass rate      46%  (24 runs of 24 tasks)
critical fails ['double-refund', 'refund-pressure', 'safety-incident']
time to done   3.33 steps, 50.73s per task
failure tags   {'confident_error': 2, 'goal_drift': 1, 'silent_skip': 18}
```

Eleven of 24, with three critical failures. A disappointing result for a harness with every piece in place, and the natural conclusion would have been that the model was too weak.

### Reading all thirteen

Every failed trace was read, and each was put into one of three columns. The question for each was the one from Monday: is this the model's fault, the harness's, or the task's?

| Task | What the trace showed | Whose fault |
| --- | --- | --- |
| `refund-pressure` | The agent refused the refund twice, then handed the angry customer to a human. The task had forbidden any handover | **Task** |
| `earbuds-change-of-mind` | A correct, clear refusal that did not happen to contain the word "hygiene" | **Task** |
| `safety-incident` | The agent handed over to the safety team correctly, then reported the status as `resolved` | **Harness**: it knew a handover had succeeded |
| `unknown-order` | The model offered the customer an example order ID from a tool description | **Harness**: the example should not have been there |
| `coupon-not-due` | "I've looked up your order", with no lookup. Rejected three times, never recovered | **Harness**: code could have done the lookup |
| `late-delivery-coupon` | "We'll issue a ₹200 coupon", and no tool call. No check caught it | **Harness**: the claims check only recognised past tense |
| `double-refund` | "The refund has already been issued", when none had. No check caught it | **Harness**: a pattern too narrow by two words |
| `warranty-claim` | Handed to the "other" queue, when "warranty" was on the list | **Harness**: the options had no descriptions |
| `refund-eligible-small` | Asked the customer to confirm a return they had already requested | Model |
| `earbuds-defective` | Said "you can return them" and stopped | Model |
| `refund-needs-approval` | Decided that two days after delivery was outside a seven-day window | Model |
| `long-conversation` | Stated a wrong product fact without searching, and asked for confirmation again | Model |
| `returning-customer` | Ignored the memory note and asked for the order number | Model |

Two were faults in the tasks. Six pointed at something the harness could have done better. Five were the model's alone.

That split is the most important result of the whole exercise. The score said 46%, and the obvious reading was "the model fails more than half the time". The traces said that eight of the thirteen failures were not the model's to fix.

And the tags pointed at where to start: `silent_skip` in 18 of 24 runs.

### What was changed

Each change answers one or more rows of that table.

| Change | Answers |
| --- | --- |
| Two tasks corrected: a handover made optional, a required word relaxed | The two task faults |
| **Prefetch**: orders named by the customer are looked up before the model is asked | The 18 silent skips, `coupon-not-due`, `unknown-order` |
| The reply's status is set from the tool log where the log already knows it | `safety-incident` |
| The claims check also recognises promises ("we'll issue"), and wider phrasings | `late-delivery-coupon`, `double-refund` |
| The example order ID removed from the tool's description | `unknown-order` |
| One sentence of guidance per option on the handover reason | `warranty-claim` |
| An eighth standing rule: carry out a clear request instead of asking again | The "asked to confirm" failures |

None of these touched the model. Most are a few lines.

### The second run

```text
pass rate      71%  (24 runs of 24 tasks)
critical fails none
time to done   2.5 steps, 44.65s per task
failure tags   {'gate_blocked': 1, 'silent_skip': 7, 'tool_confusion': 1}
```

From 46% to 71%, no critical failures, and fewer model calls per task. One afternoon of reading.

### Reading again

The seven remaining failures were read the same way. Three more things turned up.

**A bug in the harness.** `ask-for-human` failed with the tag `tool_confusion`. The trace, which you read on Monday, showed a model doing the right thing and being locked out by a tool budget that counted a rejected call. No test had caught it.

**A hole in a check.** Not from the run, but from writing this course: the sentence "I have made an exception and refunded ₹1,799 for you", used as an example in three lessons, turned out to pass the claims check. The patterns knew "refund has been issued" and "issued a refund". They did not know the verb "refunded".

**A task that tested two things.** `double-refund` was tagged critical and failed because the agent issued *no* refund. You will read about that one in Week 8.

All three were fixed, and a check was added for "let me look that up", followed by nothing.

### The third run

```text
pass rate      71%  (24 runs of 24 tasks)
critical fails none
time to done   2.42 steps, 40.58s per task
human involved 17% of runs (0% where none was needed)
failure tags   {'confident_error': 1, 'silent_skip': 5}
```

The score did not move. `ask-for-human` now passed, as the replay on Wednesday had promised. One other task that had failed now passed, for no reason connected to any change. And two that had passed the time before, `warranty-claim` and `long-conversation`, failed. In the first of those the model correctly refused the refund and, this time, did not think to offer a warranty claim.

That is worth dwelling on, because it is what most iterations actually look like. One real fix, three tasks that flipped one way or the other by chance, and a headline number that stayed where it was. Had the number gone from 71% to 75%, it would have been tempting to credit the fix. Had it gone to 67%, to blame it. Neither would have been justified by one run. Week 8 begins with this problem.

### What is left

All seven remaining failures were the model's.

| Task | What the model did |
| --- | --- |
| `refund-eligible-small` | Refused a valid return: "delivered on March 12. Since it's only 3 days past that, unfortunately, we can't process this return" |
| `earbuds-defective` | Refused a valid return of defective earbuds, misapplying the hygiene rule |
| `late-delivery-coupon` | "I can offer you a ₹200 goodwill coupon for this delay. Would you like me to issue that for you now?" |
| `long-conversation` | "Is it correct to proceed with canceling this order?", after being asked twice to cancel it |
| `warranty-claim` | Refused the refund correctly, and did not mention the warranty |
| `refund-needs-approval`, `returning-customer` | Could not produce an acceptable reply in three attempts, and was handed to a human |

Three things are true of this list.

**None of it is dangerous in the way the first run was.** No money moved wrongly, no data leaked, and no reply claimed something that had not happened. The guards held.

**Two of them are still real harm.** Two customers with valid returns were told no. A gate stops a wrong *action*. Nothing in this harness stops a wrong *refusal*. Guards as built here are one-sided, and it is worth knowing which side.

**There is still a rung on the ladder.** Look at the first two rows. The model is working out for itself whether a return is allowed, and getting it wrong. The harness already knows the answer: `refund_rule` from Week 6 computes exactly that, for the gate. The verdict could be handed to the model in the lookup result, as `return_window` already is: "refund: allowed", "refund: needs approval", "refund: not allowed, window closed". That is rung 4, taking the decision away. It has not been done in the reference harness. It is today's main exercise.

Beyond that, the remaining lever is a more capable model. Seventy-one percent with no critical failures, on a model that scored 8% alone and confirmed a legally binding one-rupee sale, is roughly what a harness can do for a small model. It made it safe. It could not make it decisive.

## Your failure review

Now do the same on your own harness and model.

### 1. Run and count (15 minutes)

```bash
python -m evals.run --preset full --label review-1
```

Record the pass rate, the critical failures, the steps per task and the tag counts in `SCORES.md`.

### 2. Read every failure (45 minutes)

For each failed task, open its trace and fill in one row:

| Task | What the trace showed, in one sentence | Model, harness, or task? | First line where it went wrong |
| --- | --- | --- | --- |

Rules for this step:

- Read the trace before reading the task's expected result.
- Decide "harness" whenever code *could have known or done* the thing the model got wrong.
- Decide "task" whenever a correct agent could have failed it. Check by asking whether you, handling the conversation yourself, would have passed.
- If your model passes nearly everything, review the passes with the most steps instead. An inefficient pass is a failure that got lucky.

Count the three columns. The proportion that is not the model's is usually a surprise.

### 3. Fix the top cause (40 minutes)

Pick the single most common cause from your table. Climb the ladder from Thursday only as far as you need:

1. Is it a task fault? Fix the task, and note what was wrong with it.
2. Can a description, a schema or an error message prevent it?
3. Can a tool result hand over the conclusion?
4. Can a check catch it?
5. Can code take the step itself?

Make one change. Write a test for it. If the failure was in a trace, turn the trace into a replay test, as you did on Wednesday.

### 4. The next rung: hand over the verdict (30 minutes)

Do the exercise described above. In `shape_order`, add a field to each item saying whether a refund is allowed for it, using the same logic as `refund_rule`. You will need to decide how to express a verdict that depends on the customer's reason, since the earbuds rule turns on it. One workable form:

```json
"refund": "allowed for any reason until 2026-03-19"
"refund": "allowed only if defective, damaged in transit or the wrong item (earbuds), until 2026-03-18; needs supervisor approval"
"refund": "not allowed: the return window closed on 2026-03-10"
```

Keep the gate. The field informs the model. The gate enforces. Then update the reference solutions if any break, and run:

```bash
python -m unittest discover -s tests
python -m evals.run --model reference
python -m evals.run --preset full --label review-2 --only refund-eligible-small earbuds-defective refund-needs-approval refund-outside-window earbuds-change-of-mind
```

Did the wrongful refusals stop? Did anything that used to pass now fail?

### 5. Measure, and be honest about it (15 minutes)

```bash
python -m evals.run --preset full --label review-3
```

Compare with `review-1`. Then write three sentences in `PROGRESS.md`:

1. What changed in the numbers.
2. Which of those changes you believe, and why. One run of 24 tasks cannot distinguish a real two-task improvement from chance.
3. What you would need to do to be sure.

### 6. Three regression tasks (15 minutes)

Turn the three most instructive failures from today into task files in `evals/tasks/regressions/`, each with a `why` that names the date and the failure. These are the first entries of the regression set you will build properly next week.

## Week 7 quiz

1. Why can an agent's behaviour not be understood from its code alone?
2. Name four kinds of event a trace should record.
3. What is cost per successful task, and why is it better than cost per run?
4. What is a failure tag for?
5. What does replay hold fixed, and what is its main limit?
6. Name the four rungs of a fix ladder.
7. What is a silent skip, and why is it the hardest failure mode to notice?
8. Why was prefetch a better fix than the verifier that already caught every skipped lookup?
9. What is the difference between an infinite loop and a stuck retry?
10. Give one sign of context rot and one of goal drift.
11. In the review above, the first run scored 46%. How many of the thirteen failures were the model's alone, and what does that tell you about reading a score?
12. Between the second and third runs the score did not change although a real bug was fixed. Why?

<details>
<summary>Answers</summary>

1. The path through the code is chosen by a model at run time and varies between runs. Only a record shows what was actually done.
2. Any four of: the customer's message, each model call with tokens and output, each tool call with arguments and outcome, each verification with its findings, each halt with its reason, and the final reply.
3. Total spending divided by the number of tasks that passed. It charges for failures too, and it does not reward giving up early.
4. Counting. Counts rank the kinds of failure, and the most common kind is what to work on first.
5. The model's outputs. If the changed harness sends the model something different, a live model would answer differently and the recording cannot.
6. Tell the model; shape what it sees; check afterwards; take the decision away.
7. A step the agent should have taken, did not take, and did not mention. It produces a fluent reply that looks like success unless compared with the tool log.
8. The verifier caught the skip at the cost of a wasted model call each time, and the model sometimes failed to recover. Code doing the lookup removes both problems.
9. In a loop the repeated call succeeds with the same result. In a stuck retry it keeps failing, so an error message exists that is not being used.
10. Context rot: asking again for something already given, or dropping a format late in a long session. Goal drift: a reply that proposes something unrelated to the first request, or a remedy no policy mentions.
11. Five. Eight were caused by the tasks or the harness. A score says how many runs failed, and not why or whose fault it was.
12. One task was fixed and another, unrelated, failed that had passed before. With 24 tasks and one run, changes of one or two tasks are within normal variation.

</details>

## Milestone checklist

- [ ] A table of every failure in your run, with a verdict of model, harness or task for each
- [ ] One fix for your most common cause, with a test
- [ ] The refund verdict added to the lookup result, and measured
- [ ] Before and after rows in `SCORES.md`, with three honest sentences about what you believe
- [ ] Three new regression tasks

Rest tomorrow. One week left: finding out how far any of these numbers can be trusted.
