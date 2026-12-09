# Week 5: The loop and the environment

<div class="lesson-meta">

**Roadmap stages 5 and 6: The Agent Loop, and The Environment**

**Difficulty:** moderate to hard. Failure handling, crash recovery, and operating-system fences.

</div>

## What this week is for

Until now you have built for the conversation that goes well. This week is about the ones that do not: the model that calls the same tool forever, the provider that goes down mid-conversation, the process that dies between issuing a refund and telling the customer, and the tool that is asked to read a file it has no business reading.

The first three days give the loop from Week 1 its limits: when it must stop, when it may try again, and how it picks up after a crash. The last two days build fences around what the agent's tools can touch on disk, on the network and as processes.

Nothing this week makes the agent smarter. All of it is *guard* work: making sure that when something goes wrong, the damage is bounded, the customer is not left with nothing, and a human can take over cleanly.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Budgets and halting rules](./day-1.md) | Decide every way a turn can end, and make each ending graceful |
| 2 | [Retry policy and loop guards](./day-2.md) | Retry what deserves it, and catch a model that is going in circles |
| 3 | [Resume points](./day-3.md) | Survive a crash in the middle of a refund without paying twice |
| 4 | [Filesystem scope and working directory](./day-4.md) | Confine the agent's files to one directory, against five attacks |
| 5 | [Network, shell and containers](./day-5.md) | Fence the network and processes, and put the whole agent in a container |
| 6 | [Build day: chaos drills](./day-6.md) | Break your harness on purpose, five ways |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- every way a turn can end is listed, and each one leaves the customer with a useful reply
- a model outage ends in a handover to a human, not a stack trace
- you can kill the process mid-refund, restart, and find exactly one refund
- a tool asked to read `../../.env` refuses
- the agent runs in a container with no access to anything it does not need

## The files this week

```text
sahayak/agent.py      Days 1-3   Halt, the finished loop, graceful stopping, resume
sahayak/retry.py      Day 2      retry policy for model calls
sahayak/failures.py   Day 2      the loop guard
sahayak/session.py    Day 3      checkpoints
sahayak/sandbox.py    Days 4-5   workspace, network allowlist, sandboxed processes
Dockerfile, .devcontainer/       Day 5
```

The `week5` preset adds loop limits, retries, checkpoints and graceful stopping to last week's harness. Permission gates and verifiers are still off.
