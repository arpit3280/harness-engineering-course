# Week 1: The harness

<div class="lesson-meta">

**Roadmap stage 1: The Harness**, plus a first look at stage 5, the agent loop

**Difficulty:** gentle. Very little code, a lot of watching.

</div>

## What this week is for

You start with nothing but a model behind an HTTP endpoint, and you find out exactly what that is worth. It is worth less than most people assume. A bare model will tell your customer about a return policy your shop does not have, describe the delivery of an order it has never seen, and agree to sell headphones for one rupee.

None of that is a defect you can fix by choosing a better model. A model does not know your policy, cannot see your database, and has no reason to refuse a request nobody told it to refuse. Those are jobs for the system around the model. This week you learn to see that system, name its parts, and build the smallest one that can be called an agent.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Model versus harness](./day-1.md) | Call a bare model and catch it inventing policy |
| 2 | [Scaffolding and state](./day-2.md) | Write a chat loop and see that the model remembers nothing |
| 3 | [Capability surface and affordances](./day-3.md) | Decide what Sahayak will be able to do, and what it never will |
| 4 | [The agent loop](./day-4.md) | Build a working agent in 40 lines |
| 5 | [Thin or thick](./day-5.md) | Learn when a harness should grow and when it should not |
| 6 | [Build day: the first scorecard](./day-6.md) | Score the bare model on 24 tasks and write down your baseline |
| 7 | Rest or catch up | |

## Milestone

By the end of the week you have:

- a loop that lets the model look up an order and answer about it
- a failure diary with at least ten entries
- a list of three failures you expect to see later
- the first row in `SCORES.md`: how the bare model does on the 24 graded tasks

## Before you start

Finish [Setup and budget](../start/setup.md). You need a working `.env` and a passing test run.
