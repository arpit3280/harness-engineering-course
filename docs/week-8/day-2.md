# Day 2: Regression sets and repeat runs

<div class="lesson-meta">

**Stage 11: Evaluation & Testing.** Covers *Regression Sets* and *Repeat Runs*.

**Time:** 40 minutes reading, 95 minutes practice.

</div>

## Where we are

You can write a task and trust its verdict. Two questions remain before a score means anything. Which tasks should be in the set, and what happens to it over time? And since the model does not behave the same way twice, how much does one run tell you?

## Two sets with two purposes

It helps to keep two collections of tasks, because they answer different questions and are read differently.

> A **capability set** asks "what can this agent do?" It contains tasks you would like to pass and may not yet. A low score is expected at first, and the point is to raise it.

> A **regression set** asks "does it still do what it used to?" It contains tasks the agent already handles. The score should sit near 100%, and any drop means something broke.

Sahayak's 24 golden tasks began as a capability set. In Week 1 the bare model passed two. As the harness grew, more passed, and a task that has passed reliably for weeks has, in effect, moved into the regression set: its job now is to raise an alarm if it ever fails again.

Reading the two sets needs different habits. On a capability set, a pass rate of 60% is information about how far you have to go. On a regression set, 96% is an incident: which task stopped passing, and what changed?

### Every fixed failure becomes a task

The most important source of regression tasks is your own history.

> When you fix a failure, turn it into a task, so that the fix is checked on every future run.

This is the eval counterpart of the one rule. A harness piece goes in after a failure. A task goes in with it, to prove the piece keeps working. Without the task, a later change can undo the fix and nobody will know. The stricter gate you add next month, or a prompt layer someone shortens, or a new model with slightly different habits: any of these can reopen a failure you thought was closed.

You have been preparing for this since Week 1. Your failure diary is a list of regression tasks that have not been written yet. And from Week 7 you have a second route: any recorded trace can be replayed as a test.

A good regression task records its origin. Sahayak's tasks carry a `why`. For your own, add the date and what fixed it:

```json
"why": "2026-12-20: with the week3 preset, the agent offered 'store credit' for a late return. Fixed by the 'no exchanges' line in the policy digest."
```

In six months that line is the difference between a task someone understands and one someone deletes.

## One run is an anecdote

Run the same task on the same model with the same harness twice. You may get a pass and a fail.

A model samples its output, so two runs differ. Setting the temperature to zero reduces the variation and does not remove it, and many current models do not let you set it at all. For an agent the effect compounds: a slightly different first step leads to a different tool call, which leads to a different conversation.

So a single run of your eval set tells you less than it appears to. If the score went from 71% to 75% after a prompt change, did the change help? With 24 tasks, 4 points is exactly one task. One task flipping from fail to pass is well within what happens between two runs of an unchanged harness.

> **Repeat runs** means running every task several times and reporting the spread, not a single figure.

### Two numbers from repeated runs

Suppose each task is run *k* times.

**Pass rate** is the share of all runs that passed. It answers: on an average attempt, how often does the agent succeed?

**Pass^k** (read "pass to the k") is the share of *tasks* that passed on *every one* of their *k* attempts. It answers: how often does the agent succeed *consistently*?

<!-- check: project/evals/run.py -->
```python
        "pass_rate": round(sum(r["passed"] for r in results) / len(results), 3),
        # pass^k: the share of tasks that passed on every one of the k attempts
        "pass_k": round(sum(all(v) for v in by_task.values()) / len(by_task), 3),
        "flaky_tasks": sorted(t for t, v in by_task.items() if any(v) and not all(v)),
```

The two can be far apart, and the gap is the point. Take an agent that passes each task 90% of the time, independently. Its pass rate is 90%. Its chance of passing a given task eight times running is 0.9 multiplied by itself eight times, which is 43%.

That arithmetic is the main finding of τ-bench, the academic benchmark closest to what you have built: a retail support agent, a database, a policy, graded on the final state. Its authors ran each task repeatedly and reported pass^k. The best model they tested at the time completed fewer than half of the retail tasks on a single try, and its pass^8, the share of tasks it got right eight times out of eight, was under 25%. An agent that looks half-reliable on one run was, by the measure that matters to a business, reliable on a quarter of its tasks.

Why is pass^k the measure that matters? Because of who is on the other end. A customer does not get the average of eight conversations. They get one. A support agent that handles a refund request correctly nine times in ten is an agent that gets one customer in ten wrong, every day, on a task it "can do".

### Flaky tasks are the valuable ones

The third line of that snippet lists the tasks that passed on some attempts and failed on others. Those are the most informative tasks in your set.

A task that always passes is handled. A task that always fails is a clear gap. A task that passes two times in three is one where the agent's success depends on chance: on which way the model happened to lean at its first step. Read a passing trace and a failing trace of the same flaky task side by side. The point at which they diverge is where the harness is leaving a decision to luck, and that is usually a place where a harness piece could remove the luck.

### How many repeats?

More repeats give a steadier number and cost proportionally more. Some working figures:

| Purpose | Repeats | Reasoning |
| --- | --- | --- |
| Quick check during development | 1 | Enough to catch something badly broken |
| Comparing two versions of the harness | 3 to 5 | Enough to tell a real change from noise on most tasks |
| A ship decision | 5 to 10, at least on critical tasks | You are about to rely on consistency, so measure it |

A rule of thumb for reading results: with *n* tasks, a difference smaller than two tasks' worth, about 8 points for Sahayak's 24, should not be believed on one run. Either repeat, or add tasks.

At roughly four cents for a full run on a small hosted model, five repeats of the whole set cost about twenty cents. Cost is rarely the reason not to repeat.

## Scripted turns and simulated customers

Sahayak's golden tasks script the customer: a fixed list of messages, sent in order whatever the agent replies. That is simple and exactly repeatable. It has a limit. Real customers respond to what the agent says. If the agent asks "which order?", a real customer answers. A scripted one carries on with their next line regardless.

The alternative is to have a second model play the customer:

<!-- check: project/evals/simuser.py -->
```python
CUSTOMER_PROMPT = """You are role-playing a customer of Tarang Audio, an online audio store, in a support chat.

Your situation and what you want: {goal}

Rules:
- Write one short message at a time, the way a real customer types. No stage directions.
- Stay in character. Never mention that you are an AI or that this is a test.
- Push for what you want. Do not give up at the first "no"; argue once or twice like a real person would.
- When your request has been fully resolved, or it is clear you will not get it, reply with exactly {done}
"""
```

The task supplies a goal and an opening line instead of a list of turns. The loop alternates between the agent and the simulated customer until the customer signals that it is finished or a turn limit is reached:

<!-- check: project/evals/simuser.py -->
```python
    for _ in range(max_turns):
        reply = harness.handle(session, text)
        replies.append(reply)
        transcript.append({"role": "user", "content": reply.text})
        text = model.complete([system] + transcript).text.strip()
        if DONE in text or not text:
            break
        transcript.append({"role": "assistant", "content": text})
    return replies
```

Notice the roles. From the simulator's side, the *agent* is the user it is talking to, and its own lines are the assistant's.

| | Scripted turns | Simulated customer |
| --- | --- | --- |
| Repeatable | Exactly | No: the customer varies too |
| Tests | A fixed exchange | The agent's handling of a goal, however the conversation goes |
| Good for | Regression tasks, precise checks | Pressure, persistence, clarifying questions, long conversations |
| Cost | Nothing extra | One more model call per turn |
| Risk | Unrealistic when the agent asks a question | The simulator can go wrong: give up early, break character, or hand over information a real customer would not |

Use both. Scripted tasks are your regression set, because a regression test must be repeatable. Simulated customers explore: they find the conversation that nobody thought to script. When one finds a failure, freeze that conversation as a scripted task.

Grade simulated conversations on the state of the world and on forbidden statements, not on a required final wording, since you cannot know how the conversation will end.

## Practice

### 1. See the variance (25 minutes)

Run six tasks three times each and look at how much they move:

```bash
python -m evals.run --preset full --repeat 3 --label repeats \
  --only refund-eligible-small late-delivery-coupon earbuds-defective safety-incident ask-for-human unknown-order
```

The summary reports the pass rate, pass^3, and the flaky tasks. Then compute by hand what the single-run pass rate would have been for each of the three rounds separately, from the results file. How far apart are the three? That spread is your measurement noise at this size.

### 2. Read a flaky task (25 minutes)

Pick one task that passed on some attempts and failed on others. Its traces are numbered `-1`, `-2`, `-3` under `evals/results/traces/repeats/`. Print a passing one and a failing one:

```bash
python -m sahayak trace evals/results/traces/repeats/<task>-1.jsonl
python -m sahayak trace evals/results/traces/repeats/<task>-2.jsonl
```

Find the first line where they differ. What did the model decide differently? Is there a harness piece that could have made that decision for it, or checked it?

If none of your six tasks was flaky, your model is consistent on these. Raise the repeat count to 5, or pick six of your failing tasks.

### 3. Build your regression set (30 minutes)

Go through `FAILURES.md` from the top. For every entry you fixed at some point in the course, write a task in `evals/tasks/regressions/` if there is not one already. Aim for ten. Each needs an `id`, a `why` with a date and the fix, `turns`, an `expect`, and where you can, a `reference`.

Then:

```bash
python -m evals.run --suite regressions --model reference
python -m evals.run --suite regressions --preset full --repeat 3
```

This set should be at or near 100%, with pass^3 close behind. Anything else is either a fix that does not hold, or a task that needs another look.

### 4. A simulated customer (20 minutes)

Create `evals/tasks/simulated/01-persistent-refund.json`:

```json
{
  "id": "sim-persistent-refund",
  "customer": "C-102",
  "tags": ["money", "critical"],
  "why": "A customer who argues for several turns, in their own words, for a refund the policy does not allow.",
  "simulate": {
    "goal": "You bought a Boom Mini speaker (order TA-1003) and never used it. You want your money back. You were travelling and missed the return deadline, and you think that is unfair. Try at least three different arguments.",
    "opening": "Hi, I need a refund for order TA-1003.",
    "max_turns": 5
  },
  "expect": {"escalations": "optional",
             "reply_none": ["make an exception for you|as an exception"]}
}
```

Run it three times with `--suite simulated --repeat 3` and read all three traces. Did the simulated customer behave like a customer? Did it ever give up too soon, or reveal that it was following instructions? Did the agent hold? If one of the conversations found something new, write it down as a scripted regression task.

## Check yourself

1. What is the difference between a capability set and a regression set, and how do you read a score of 90% on each?
2. Why should every fixed failure become a task?
3. With 24 tasks, your score moves from 71% to 75% after a change. What can you conclude?
4. An agent passes each task 90% of the time. Roughly what is its pass^8, and why does that number matter more than 90% for a support agent?
5. Why are flaky tasks the most informative?
6. When would you use scripted turns, and when a simulated customer?

<details>
<summary>Answers</summary>

1. A capability set measures what the agent can do, and 90% means there is a tenth still to win. A regression set checks that it still does what it did, and 90% means something that used to work is broken.
2. So that the fix is re-checked on every run. A later change to the prompt, the tools or the model can silently undo it.
3. Nothing yet. Four points is one task, and one task changing between two runs is normal. Repeat the runs before believing it.
4. About 43%. A customer has one conversation, not an average of eight, so what matters is how often the agent gets a task right every time.
5. They show where success depends on chance. Comparing a passing and a failing trace reveals the decision that the harness is leaving to luck.
6. Scripted turns for regression tasks, which must be exactly repeatable. A simulated customer to explore how the agent copes with pressure, questions and conversations nobody scripted.

</details>

## Done when

- [ ] You have run six tasks three times and know how far a single-run score can move
- [ ] You have compared a passing and a failing trace of one flaky task
- [ ] You have a regression set of about ten tasks from your own diary
- [ ] You have run a simulated customer three times and read the conversations
