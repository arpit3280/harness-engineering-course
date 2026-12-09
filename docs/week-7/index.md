# Week 7: Observability and failure modes

<div class="lesson-meta">

**Roadmap stages 9 and 10: Observability, and Failure Modes**

**Difficulty:** moderate. Less new code than Weeks 5 and 6, and a lot more reading of evidence.

</div>

## What this week is for

The harness is complete in the sense that every piece which changes the agent's behaviour is in place. What you still cannot do well is answer three questions about any given run: what happened, why, and what it cost.

You have been reading traces since Week 3, as a tool handed to you. This week you build that tool, and then use it for what it is for. The first three days are about **observability**: recording every run, putting a price and a diagnosis on it, and replaying it. The last two are about **failure modes**: the seven characteristic ways agents go wrong, each with a real specimen from this course's own runs, a way to detect it, and a ladder of fixes.

The week ends with the most valuable habit in this field: sitting down with a pile of failed runs and reading them. One such session on this course's own harness raised its pass rate from 46% to 71% without changing the model, and found a bug in the harness that no test had caught.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Traces and step logs](./day-1.md) | Record every run, and find a harness bug by reading one |
| 2 | [Cost, failure tags and alerts](./day-2.md) | Price each run, name what went wrong, and decide when to be told |
| 3 | [Replay, dashboards and OpenTelemetry](./day-3.md) | Rerun yesterday's failure for free against today's harness |
| 4 | [Confusion, skips and confident errors](./day-4.md) | Study three failure modes, and fix the commonest one in code |
| 5 | [Loops, rot and drift](./day-5.md) | Study the other four |
| 6 | [Build day: failure review](./day-6.md) | Read every failed run, fix the top cause, and measure the result |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- `trace.py` and `failures.py` are yours, attached through hooks with no change to the loop
- every run leaves a trace you can read as a step log, with tokens, cost and time
- every failed run carries failure tags, and you know which tag is most common for your model
- you can replay a recorded run through a changed harness without calling a model
- you have done one full failure review and measured its effect

## The files this week

```text
sahayak/trace.py       Days 1-3   the tracer, summaries, the step log, replay, OpenTelemetry spans
sahayak/failures.py    Days 2, 4, 5   failure tags and the detectors behind them
sahayak/report.py      Days 2-3   alerts and a one-file dashboard
sahayak/agent.py       Day 4      looking orders up before the model is asked
evals/observed/        all week    seven real traces, kept as specimens
```

The `week7` preset is the complete harness. It is the same as `full`.
