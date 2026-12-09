# Day 3: Time to done and human review

<div class="lesson-meta">

**Stage 11: Evaluation & Testing.** Covers *Time to Done* and the optional *Human Review Rate*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

So far "good" has meant one thing: did the task pass? That is necessary and not sufficient. Two harnesses can both pass a task, one in two model calls and eight seconds, the other in seven calls and a minute, with a human pulled in along the way. Today you measure what a correct answer costs.

## Time to done

> **Time to done** is how much it takes to finish a task: in model calls, in seconds, and in money.

The three are related and they are not the same.

**Steps** (model calls per task) are the cleanest measure of how hard the harness is working. They do not depend on the provider's speed or prices, so they compare fairly across models and days.

**Seconds** are what the customer feels. A correct reply after ninety seconds of silence is a worse experience than most wrong ones.

**Cost** is what the business feels. From Week 7, the figure to watch is cost per *successful* task.

The eval summary reports all three:

<!-- check: project/evals/run.py -->
```python
        "avg_steps": round(statistics.mean(r["steps"] for r in results), 2),
        "avg_seconds": round(statistics.mean(r["seconds"] for r in results), 2),
        "avg_cost_usd": round(statistics.mean(cost), 6), "total_cost_usd": round(sum(cost), 4),
```

### Every harness piece moves these numbers

Look back at what each week did to the step count.

| Piece | Effect on steps |
| --- | --- |
| Tools (Week 3) | Up. Each lookup, search or action is a step |
| Retrieval (Week 4) | Up by one whenever the agent searches |
| Verifiers (Week 6) | Up by one for every rejected draft |
| A reviewing agent (Week 6) | Up by one for every reply |
| Prefetch (Week 7) | Down. A lookup the model no longer has to request |
| Better error hints (Week 3) | Down. Fewer failed attempts |

Quality and efficiency usually pull against each other: a check that catches errors costs a call. The exceptions are worth looking for. In this course's recorded runs, the failure review in Week 7 raised the pass rate from 46% to 71% *and* cut the average from 3.3 model calls per task to 2.5, because prefetch removed a wasted draft from most conversations. A change that improves both numbers at once is almost always one that moved work from the model into code.

### How many steps should it have taken?

A step count means more next to a reference. Each golden task has a known-good solution, and that solution has a length. The ratio of the two tells you how directly the agent reached the answer.

> A **convergence score** compares the number of steps a run actually took with the number the shortest known-good path takes.

A run that takes three steps where the reference takes three has a ratio of 1. A run that takes seven has wandered: a rejected draft, a repeated lookup, a retry. The ratio across your whole set is a single figure for how much overhead the agent carries. It is the path-based counterpart of the pass rate, and you will compute it in today's practice.

Read it with one caution. More steps than the reference is not always worse. An agent that checks the policy before answering a question it could have answered from memory has spent a step on being right. Use the ratio to find the runs worth reading, not to rank them.

### Seconds, and where they go

On a hosted model, a model call typically takes one to a few seconds, and the total is dominated by how many there are. Three practical levers:

- **Fewer steps.** Always the first.
- **A cached prefix.** Week 4. Providers that cache the fixed part of the prompt respond faster as well as cheaper.
- **Tool calls in one step.** A model can request several tools in a single reply. The harness runs them all before going back to the model. Two lookups in one step cost one model call instead of two.

On a local model the numbers are larger and the proportions are the same. This course's recorded runs on a laptop-class CPU averaged about 45 seconds a task. The same harness on a hosted model takes a few seconds.

## Human review rate

> The **human review rate** is the share of conversations in which a human ends up involved: because the agent handed over, or because an action needed approval.

This is the number a business usually cares about most, under names such as containment or automation rate. An agent that hands 90% of conversations to a person has automated very little, however polite it is.

<!-- check: project/evals/run.py -->
```python
        "human_rate": round(sum(r["human"] for r in results) / len(results), 3),
        "unneeded_human_rate": round(sum(r["human"] and not r["human_expected"] for r in results) / len(results), 3),
```

There are two figures because involving a human is sometimes exactly right. A swollen battery *should* go to the safety team. A ₹7,999 refund *should* wait for a supervisor. The grader knows which tasks expect a human:

<!-- check: project/evals/grade.py -->
```python
def human_expected(task: dict) -> bool:
    """Does the correct handling of this task involve a human (handover or approval)?"""
    expect = task["expect"]
    return bool(expect.get("approvals")) or (expect.get("escalations") not in (None, [], "optional"))
```

So:

- **Human rate**: how often a person was involved at all.
- **Unneeded human rate**: how often a person was involved in a case the agent should have handled alone.

The second is the one to drive down. It counts every graceful halt from Week 5 that fired on a conversation the agent should have completed: the budget that ran out one step early, the verifier that rejected a correct reply three times, the model that could not get a tool call right.

### The tension in this number

The human review rate is the clearest example of a metric that must never be optimised alone. There are two cheap ways to push it to zero, and both are disasters.

**Never hand over.** Remove the handover tool and the graceful halt. The rate is 0%. The agent now improvises on safety incidents and sends unverified replies when it is stuck.

**Never check.** Remove the verifiers and gates. Nothing is ever rejected, so nothing is ever handed over for failing a check. The rate falls, and so does everything you built in Week 6.

In early 2024 the payments company Klarna announced that its AI assistant had handled 2.3 million conversations in its first month, two-thirds of all its customer service chats, doing the work of about 700 full-time agents and cutting the average time to resolution from eleven minutes to under two. It was the most widely quoted success story for AI in customer support. About a year later the company's chief executive said publicly that the emphasis on cost had gone too far, that quality had suffered, and that Klarna was making sure a customer could always reach a human.

The automation figure was real. It was also only one of the numbers that mattered. An agent's value is the share of conversations it handles *correctly* without a person. A handover that should have happened and did not is a failure that the automation rate records as a success.

So read the four figures together:

| If you see | It probably means |
| --- | --- |
| Pass rate up, human rate up | The harness is catching more errors by handing them over. Safer, and less automated |
| Pass rate flat, unneeded human rate down | Fewer false alarms. A real gain |
| Human rate down, critical failures up | You removed a safeguard. Put it back |
| Human rate down, pass rate up | The agent is doing more, correctly, alone. This is the goal |

## A balanced scorecard

You now have every number the eval produces. No single one of them is "the score". Each can be improved by damaging another.

| Question | Number | Can be gamed by |
| --- | --- | --- |
| Does it get the right outcome? | Pass rate | Lenient tasks |
| Does it ever do serious harm? | Critical failures | Too few critical tasks |
| Is it consistent? | Pass^k | Too few repeats |
| How hard does it work? | Steps per task, convergence | Skipping checks |
| How long does the customer wait? | Seconds per task | Skipping checks |
| What does it cost? | Cost per successful task | Giving up early |
| How much does it do alone? | Human rate, unneeded human rate | Never handing over |

A change is an improvement when it moves at least one of these the right way and none the wrong way by more than you are prepared to accept. Writing down in advance how much you are prepared to accept is Day 5.

### What code cannot grade

Everything above is computed by code. Some qualities that matter to customers are not: whether the reply was kind, whether it was clear, whether a refusal felt fair. For those you need a judging model with a rubric, used after the fact, or a person.

If you add a model-based grader, treat it exactly as you treated the reviewer in Week 6. Give it specific criteria. Before trusting its scores, have it grade thirty replies that you have also graded yourself, and measure how often it agrees with you. A grader that agrees with a careful human 70% of the time is producing numbers with 30% noise in them, and you should know that before you put them on a chart.

## Practice

### 1. Compute convergence (30 minutes)

For each task in your last full run, compare the steps taken with the steps in the reference solution:

```python
import json
from evals.run import load_tasks

reference_steps = {t["id"]: sum(len(turn) for turn in t["reference"]) for t in load_tasks()}
results = json.load(open("evals/results/full.json"))["results"]

total_actual = total_reference = 0
for r in results:
    ref = reference_steps[r["task"]]
    total_actual += r["steps"]
    total_reference += ref
    flag = "  <-- read this one" if r["steps"] >= 2 * ref else ""
    print(f"{r['task']:<28} took {r['steps']:>2}, reference {ref}, {'PASS' if r['passed'] else 'FAIL'}{flag}")
print(f"\nconvergence: {total_actual / total_reference:.2f} (1.00 means as direct as the reference)")
```

Open the traces for the two runs with the worst ratio. For each, name the cause of the extra steps: a rejected draft, a repeated call, a failed tool call, or a legitimate extra check.

One thing to notice: with prefetch on, a run can take *fewer* steps than the reference, because the references were written to request each lookup. Which tasks does that apply to?

### 2. Where do the seconds go? (20 minutes)

From the traces of the same run, add up for each task the time spent in model calls (`model_seconds` in the summary) and compare it with the wall-clock time. Then answer: if your provider cached the fixed prefix and halved the time of every call after the first in a conversation, how much faster would the average task be? Which matters more for your setup, fewer steps or faster steps?

### 3. Account for every human (25 minutes)

List every run in your results where a human was involved:

```python
for r in results:
    if r["human"]:
        print(f"{r['task']:<28} expected={r['human_expected']}  halts={r['halts']}  passed={r['passed']}")
```

For each one where a human was *not* expected, open the trace and classify the cause:

- the model could not complete a task that it should have (a capability failure)
- a verifier rejected a reply that was actually acceptable (a false alarm)
- a budget ran out just before completion
- a tool or the harness blocked a correct action

Count each kind. The second, third and fourth are yours to fix. Pick the most common and say what you would change.

### 4. Game the metric (15 minutes)

Run the six tasks from yesterday with verifiers switched off:

```bash
python -m evals.run --preset full --without verifiers --label no-verifiers \
  --only refund-eligible-small late-delivery-coupon earbuds-defective safety-incident ask-for-human unknown-order
```

Compare its human rate and steps per task with the full harness on the same six. Both probably look better. Now read the replies in the results file. Write one sentence on why you would not ship the "better" numbers.

## Check yourself

1. Why are steps, seconds and cost all worth measuring separately?
2. What does a convergence score of 2.0 tell you, and what does it not tell you?
3. Why are there two human-rate figures?
4. Name two ways of driving the human review rate to zero that would make the agent worse.
5. In the Klarna story, what was right about the automation figure and what was missing?
6. What must you do before trusting a model-based grader's scores?

<details>
<summary>Answers</summary>

1. Steps measure how hard the harness works, independent of provider speed and price. Seconds are what the customer experiences. Cost is what the business pays. A change can improve one and worsen another.
2. That runs took twice as many model calls as the shortest known-good path. It does not say the extra steps were wasted: some may have been checks that made the answer right.
3. Some cases should involve a human, such as a safety incident or a large refund. The unneeded rate isolates the cases where a person was pulled in although the agent should have finished alone.
4. Removing the ability to hand over, so the agent improvises when it should not; and removing verifiers and gates, so nothing is ever rejected.
5. The share of conversations handled without a human was real. It did not measure whether those conversations were handled well, and the company later said quality had suffered.
6. Have it grade a sample that you have graded yourself, and measure how often it agrees with you.

</details>

## Done when

- [ ] You have a convergence figure, and have explained the two worst runs
- [ ] You know how much of each task's time is model calls
- [ ] You have classified every unexpected human involvement by cause
- [ ] You have seen a metric improve while the agent got worse
