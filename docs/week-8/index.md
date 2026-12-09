# Week 8: Evaluation and testing

<div class="lesson-meta">

**Roadmap stage 11: Evaluation & Testing**

**Difficulty:** hard, in a different way. The code is short. The judgement is not.

</div>

## What this week is for

Every Saturday for seven weeks you have run one command and written down a number. This week you open that instrument up, find out how far its numbers can be trusted, and use it to make the two decisions that every harness eventually faces: *is this good enough to put in front of customers?* and *which of these pieces can I delete?*

Evaluation is the stage the roadmap puts last, and the one that should have been with you from the first day. It was. You could not have followed the course's one rule, adding a piece only after watching the agent fail without it, without something that showed you the failures and told you whether a fix worked. What changes this week is that you stop taking the instrument on trust.

An eval that is wrong is worse than no eval, because it gives you confidence you have not earned. During the writing of this course, the eval set passed a reply that said "I've processed a full refund" when no refund existed, and failed a reply that correctly refused a return because it did not use one particular word. Both were faults in the tasks. Much of this week is about finding faults like those in your own.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Golden tasks](./day-1.md) | Take a task apart, and write tasks that grade the right thing |
| 2 | [Regression sets and repeat runs](./day-2.md) | Turn failures into permanent tests, and measure consistency |
| 3 | [Time to done and human review](./day-3.md) | Measure what a correct answer costs in steps, seconds and people |
| 4 | [Harness ablation](./day-4.md) | Switch pieces off one at a time, and decide what to delete |
| 5 | [The ship gate](./day-5.md) | Turn scores into a yes or a no that a machine can enforce |
| 6 | [Capstone: ship it, then rebuild it](./day-6.md) | Write the final report, and rebuild the harness in one file |

## Milestone

By the end of the week:

- you can explain every line of the eval runner and the grader
- you have a regression set built from your own failure diary
- you know your harness's pass rate over repeated runs, and which tasks are inconsistent
- you have an ablation table, and a written decision for each piece: keep, or delete
- you have a ship gate that returns yes or no
- you have rebuilt a small harness from an empty file

## The files this week

```text
evals/tasks/golden/     Day 1    the 24 tasks, each with a reference solution
evals/grade.py          Day 1    the grader
evals/run.py            Days 1-3 the runner and the summary
evals/simuser.py        Day 2    a customer played by a model
evals/regrade.py        Day 2    grading stored runs again without a model
evals/ablate.py         Day 4    one piece off at a time
evals/gate.py           Day 5    the ship decision
```

This week everything in `evals/` moves from "given" to "yours".
