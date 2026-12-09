# Day 2: Cost, failure tags and alerts

<div class="lesson-meta">

**Stage 9: Observability.** Covers *Token Cost* and *Failure Tags*, and the optional *Alerts*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

You can record a run and read it. Reading does not scale: nobody reads ten thousand traces. Today you turn traces into three things that do scale: a price for each run, a name for what went wrong in it, and a rule for when a person should be told.

## Token cost

Every model event in a trace carries its token counts and its cost. Adding them up is trivial. Knowing what to do with the sums takes more thought.

### Where the money goes

Take one real run from this course, the safety incident in `evals/observed/rejected-into-acting.jsonl`: five model calls.

| Step | What happened | Input tokens | Output tokens |
| --- | --- | --- | --- |
| 1 | Searched the policy | 2,920 | 24 |
| 2 | Drafted a reply (rejected) | 3,172 | 82 |
| 3 | Drafted again (rejected) | 3,369 | 80 |
| 4 | Called the handover tool | 3,564 | 71 |
| 5 | Final reply | 3,679 | 94 |
| **Total** | | **about 16,700** | **about 350** |

Three things stand out, and they are true of most agent runs.

**Input dominates.** Sixteen thousand tokens went in and a few hundred came out. Output tokens cost several times more each, and input still accounts for most of the bill.

**The fixed block dominates the input.** About 2,900 tokens of prompt and tool definitions were sent five times. That is nearly 90% of the input. The customer's message and all the tool results together were a small fraction.

**Failures cost money.** Two of the five calls produced drafts that were thrown away. A turn that passes on the first draft costs less than half as much.

So the levers on cost, in order of effect: fewer steps per task, a smaller fixed block, a cached fixed block, and only then a cheaper model.

### The number that matters

Cost per run is easy to compute and misleading. A harness that gives up immediately has a wonderful cost per run.

The useful figure is **cost per successful task**: total spend divided by the number of tasks that passed. It charges you for the failures as well as the successes. It also makes trade-offs visible. A reviewing agent that raises cost per run by 60% and the pass rate from 70% to 90% has *lowered* the cost of each success only if the arithmetic works out, and now you can do the arithmetic.

### Two counters, two purposes

Sahayak counts cost in two places. The **ledger** from setup is a running total across everything, and it exists to stop you at your budget. The **trace** holds the cost of each call, and it exists so that you can ask where the money went. A wallet and an itemised bill.

One practical warning. Token counts come from the provider. Some local runners report only the tokens they had to process afresh, leaving out the part of the prompt they had cached, so their counts can look inconsistent from step to step. If your numbers jump around, check what your provider's `usage` field means before drawing conclusions.

## Failure tags

Suppose 40 of your last 200 runs failed. What should you fix first?

"Forty failures" does not tell you. Forty different problems would need forty fixes. Thirty-one instances of the same problem need one.

> A **failure tag** is a short label from a fixed list that names the *kind* of thing that went wrong in a run.

The value of a tag is that it can be counted. Counting turns a pile of failures into a ranked list, and the top of that list is your next piece of work.

### Sahayak's tags

<!-- check: project/sahayak/failures.py -->
```python
TAGS = {
    "tool_confusion": "called a tool that does not exist, or with arguments it does not take",
    "silent_skip": "claimed or implied work that was never done",
    "infinite_loop": "repeated the same call with the same arguments",
    "stuck_retry": "kept retrying a call that kept failing",
    "confident_error": "stated a figure that appears nowhere in what it read",
    "context_rot": "the prompt grew past the point where the model uses it well",
    "goal_drift": "ended up doing something other than what the customer asked",
    "budget_exhausted": "ran out of steps before finishing",
    "gate_blocked": "a permission gate stopped an action the model attempted",
}
```

The first seven are the failure modes on the roadmap, which you study on Days 4 and 5. The last two describe what the harness did about it.

### Tagging from the trace

Many tags can be assigned by code, because the trace already holds the evidence:

<!-- check: project/sahayak/failures.py -->
```python
def tag_run(events: list[dict], context_rot_tokens: int = 12_000) -> list[str]:
    """Name what went wrong in a trace. A run can earn several tags, or none."""
    tags = set()
    tools = [e for e in events if e["kind"] == "tool"]
    for halt in (e["reason"] for e in events if e["kind"] == "halt"):
        if halt in ("infinite_loop", "stuck_retry"):
            tags.add(halt)
        if halt == "step_budget":
            tags.add("budget_exhausted")
    if any(t["error"] in ("unknown_tool", "invalid_arguments") for t in tools):
        tags.add("tool_confusion")
    if any(t["outcome"] in ("denied", "pending") for t in tools):
        tags.add("gate_blocked")
```

Each rule reads off something the harness recorded for another reason. A halt reason becomes a tag. A tool error type becomes a tag. Further down, a verifier's finding becomes a tag:

<!-- check: project/sahayak/failures.py -->
```python
            checks = {f["check"] for f in e["findings"] if f["severity"] == "error"}
            if checks & {"claims", "skipped_lookup"}:
                tags.add("silent_skip")
            if "grounding" in checks:
                tags.add("confident_error")
```

This is one reason the checks in Week 6 return structured findings with a `check` name, not just a message. What one part of the harness detects, another part can count.

A run earns a tag even when the harness recovered. If a draft was rejected for skipping a lookup and the second draft was fine, the customer never saw a problem, and the run is still tagged `silent_skip`. That is deliberate. The tag counts how often the *model* did the thing, which tells you how hard the harness is working to cover for it, and how much each cover costs.

### What tags did for this course

Here are the tag counts from the first full run of Sahayak's harness against the 24 tasks:

```text
failure tags   {'confident_error': 2, 'goal_drift': 1, 'silent_skip': 18}
```

Eighteen of 24 runs were tagged `silent_skip`. One failure mode was present in three-quarters of all conversations. Reading a few of those traces showed the same thing each time: the customer named an order, and the model's first draft talked about it without looking it up. The verifier caught every one, at the cost of a wasted model call each time, and sometimes the model never recovered.

Without tags, that would have looked like many different failed tasks. With tags it was plainly one problem. You will see the fix on Day 4. After that fix, and a handful of smaller ones from the same review, the line read:

```text
failure tags   {'gate_blocked': 1, 'silent_skip': 7, 'tool_confusion': 1}
```

and the pass rate had gone from 46% to 71%.

### Where a tag list comes from

The nine tags above were not designed in advance. A tag list that someone invents at a whiteboard describes the failures they imagine. A useful one comes from the data, by a simple routine that people who evaluate these systems for a living recommend:

1. **Read.** Take 30 to 50 failed traces. For each one, write a free-text note in your own words on what went wrong. Do not use categories yet.
2. **Group.** Lay the notes out and put similar ones together.
3. **Name.** Give each group a short name and a one-line definition. Those are your tags.
4. **Count.** Go back and tag every trace. Rank the tags.
5. **Repeat** as the system changes. New failures appear and old ones disappear, and the list should change with them.

Not everything can be tagged by code. "The reply was technically correct and unhelpfully cold" needs a person, or a reviewing model with a rubric. Keep a column for hand-applied tags next to the automatic ones.

## Alerts

A trace is something you go and look at. An alert comes and finds you.

> An **alert** is a rule over recent runs that notifies a person when a number crosses a threshold.

<!-- check: project/sahayak/report.py -->
```python
def alerts(rows: list[dict], max_cost_usd: float = 0.02, max_steps: int = 12, max_halt_rate: float = 0.2) -> list[str]:
    """Each alert is a threshold someone chose on purpose. Start with few, and make each one actionable."""
    if not rows:
        return []
    fired = []
    for row in rows:
        if row["cost_usd"] > max_cost_usd:
            fired.append(f"{row['run']}: cost ${row['cost_usd']:.4f} is above ${max_cost_usd}")
        if row["steps"] > max_steps:
            fired.append(f"{row['run']}: {row['steps']} model calls is above {max_steps}")
    halted = sum(1 for r in rows if r["halts"]) / len(rows)
    if halted > max_halt_rate:
        fired.append(f"{halted:.0%} of runs were halted by the harness (threshold {max_halt_rate:.0%})")
    return fired
```

Three rules: one run that cost too much, one run that took too many steps, and too large a share of runs ending in a halt.

Alerts go wrong in a predictable way, and it is the same way approvals go wrong in Week 6. Too many alerts, or alerts that fire when nothing is wrong, teach people to ignore them. Some rules of thumb:

**Every alert must have an action.** If the answer to "what do I do when this fires?" is "nothing", delete it.

**Alert on what customers feel, and on what costs money.** Useful for an agent: the share of conversations halted by the harness; cost per conversation; refunds issued per hour; the rate at which drafts are rejected; any use of the kill switch. A sudden change in any of these means something has shifted, in the model, in the traffic, or in your own last deployment.

**Alert on rates and changes, not single events.** One halted conversation is a Tuesday. A halt rate that doubles in an hour is an incident.

**Start with three.** Add a fourth when an incident shows you would have wanted it.

The reason alerts matter more for agents than for ordinary software is that the thing underneath can change without you changing anything. A provider updates a model, and behaviour shifts a little. Nothing in your code is different, and no test fails. A drifting rate is often the first sign.

## Practice

### 1. Itemise a bill (25 minutes)

Run the scorecard with the full harness if you have not done so recently, then compute where the tokens went:

```python
import json
from pathlib import Path
from sahayak.trace import load, summarize

runs = [summarize(load(p)) for p in sorted(Path("evals/results/traces/full").glob("*.jsonl"))]
total_in = sum(r["input_tokens"] for r in runs)
total_out = sum(r["output_tokens"] for r in runs)
steps = sum(r["steps"] for r in runs)
print(f"{len(runs)} runs, {steps} model calls, {total_in:,} tokens in, {total_out:,} out")
print(f"fixed block share of input: {steps * 2987 / total_in:.0%}")
print(f"rejected drafts: {sum(r['rejected_drafts'] for r in runs)} of {steps} calls")
```

The figure 2,987 is the size of the prompt and tool definitions from `python -m sahayak prompt --preset full`. Use your own. Then compute the cost per *successful* task, using the pass count from the results file. How does it compare with the plain cost per task?

### 2. Tag by hand, then by code (35 minutes)

Take the failed runs from your last scorecard. For each one, read the trace and write a one-line note in your own words. Group the notes and give the groups names. *Then* run the automatic tagger and compare:

```python
from sahayak.failures import tag_run
for path in sorted(Path("evals/results/traces/full").glob("*.jsonl")):
    print(path.stem, tag_run(load(path)))
```

Which of your groups does the code have no tag for? Which automatic tags never appeared? Add one tag of your own to `TAGS`, with a detection rule in `tag_run` if code can see it.

### 3. Rewrite the tagger (20 minutes)

Delete the body of `tag_run` and write it again from the definitions in `TAGS`.

```bash
python -m unittest tests.test_harness.TraceTests
```

### 4. Choose three alerts (10 minutes)

For a Sahayak deployment handling a thousand conversations a day, write down three alerts. For each: the number, the threshold, how you chose the threshold, and what the person who receives it should do first. Then name one tempting alert you decided against, and why.

## Check yourself

1. In a typical agent run, which is larger: input tokens or output tokens? What makes up most of the input?
2. Why is cost per successful task more useful than cost per run?
3. What is the point of a failure tag, as opposed to a description of the failure?
4. Why does a run keep its `silent_skip` tag even when the harness caught the problem and the final reply was fine?
5. Describe the routine for building a tag list from data.
6. Give two rules for alerts that people will not learn to ignore.

<details>
<summary>Answers</summary>

1. Input, by a wide margin. Most of it is the fixed block of system prompt and tool definitions, resent on every model call.
2. Cost per run rewards giving up early. Cost per successful task divides all spending, including on failures, by the tasks that passed, and makes trade-offs between cost and quality comparable.
3. It can be counted. Counts rank the kinds of failure, and the most common kind is what to fix first.
4. The tag counts how often the model did it. That shows how much work, and how many wasted model calls, the harness is spending to cover for the behaviour.
5. Read 30 to 50 failed traces and note in free text what went wrong; group similar notes; name each group and define it; tag everything and count; repeat as the system changes.
6. Any two of: every alert has an action; alert on what customers feel or what costs money; alert on rates and changes instead of single events; start with very few.

</details>

## Done when

- [ ] You know what share of your input tokens is the fixed block, and your cost per successful task
- [ ] You have tagged your failed runs by hand and compared with the automatic tags
- [ ] Your own `tag_run` passes the trace tests
- [ ] You have three alerts written down, each with an action
