# How this course works

## What you are about to learn

In March 2026, an engineer at Anthropic gave the same model the same one-sentence request twice: build a 2D retro game maker with a level editor, a sprite editor, entity behaviours and a playable test mode.

| | Run one | Run two |
| --- | --- | --- |
| Setup | The model working alone | The same model inside a harness: a planner, a generator, and a separate evaluator that clicked through the running app |
| Time | About 20 minutes | About 6 hours |
| Cost | About $9 | About $200 |
| Result | Looked right. When the tester pressed play, nothing responded to input | A playable game built from a 16-feature spec |

Nobody changed the model and nobody changed the prompt. Everything that changed sat around the model. That surrounding system is called the **harness**:

- the instructions the model reads before it starts
- the tools it is allowed to use
- the notes that tell it what happened earlier
- the checks that decide whether the work is really done
- the rules that stop it from doing something dangerous

When an agent fails, most people rewrite the prompt or wait for a better model. The people who get agents to finish real work fix the harness instead. **Harness engineering** is the name for that work, and this course teaches it by having you build one.

## The one rule

> Add a piece to your harness only after you have watched the agent fail without it.

This rule runs through all eight weeks, and it has three consequences for how you will work.

**You will watch failures before you fix them.** Each week starts by running the agent as it stands and seeing it get something wrong. In Week 1 a bare model will tell your customer about a 30-day return policy that does not exist. Only then do you build the piece that prevents it.

**Every piece must be traceable to a failure.** If you cannot name the failure a rule, a tool or a check exists for, it does not go in. The second run in the table above cost 22 times more than the first. A harness is not free, and each part of it has to pay for itself.

**You will delete pieces too.** Each part of a harness encodes an assumption that the model cannot do something on its own. Models improve, and assumptions expire. In Week 8 you switch pieces off one at a time and measure what happens. The ones that no longer change the score come out.

## Who this is for

You can write a Python function, run a script from a terminal, and read JSON. That is the whole prerequisite. You do not need machine learning, and you do not need to have built an agent before.

If you already use coding agents such as Claude Code, Cursor or Codex every day, you will recognise much of what you build here from the user's side: instruction files, permission prompts, hooks, compaction. This course shows you what those are made of.

## The rhythm

The course runs for 8 weeks at 6 sessions a week, each 2 to 3 hours.

| Day | What happens | Time |
| --- | --- | --- |
| Days 1 to 5 | One lesson a day: read, then practise on the project | 30 to 45 min reading, 75 to 120 min practice |
| Day 6 | Build day: finish the week's milestone, run the scorecard, take the quiz | 2 to 3 hours, almost all hands-on |
| Day 7 | Rest, or catch up | |

Most of your time goes into practice, because that is where this subject is learned. A lesson you only read will feel obvious and leave nothing behind. The same lesson, after you have watched your agent refund the wrong order, stays with you.

Every lesson has the same parts:

1. **Where we are**: the failure that motivates today's topic.
2. **The idea**: each concept explained in plain words, with an incident from the real world.
3. **In Sahayak**: the code that implements it in the project.
4. **Practice**: numbered steps with commands to run and things to change.
5. **Check yourself**: a few questions, with answers you can unfold.
6. **Done when**: the checklist that tells you the session is complete.

Difficulty rises as you go. Weeks 1 and 2 need almost no code. By Week 5 you are handling crash recovery and idempotent side effects. Week 8 asks you to make and defend a ship decision from data.

## Two ways to practise

The repository contains a complete, tested reference implementation in `project/`. You can use it in either of two ways. Pick one and stay with it.

**Rewrite (recommended).** Work inside `project/` on your own git branch. Each lesson names the functions it covers. Read them, run the experiments, then delete the function bodies and write them again yourself. The tests tell you when your version works:

```bash
cd project
git checkout -b mine
python -m unittest discover -s tests
```

**Type along.** Start an empty folder and build your own harness from the first line, copying only the parts this course treats as given (the store's database, the policy documents, the eval tasks). By Week 8 you have a harness with no line you did not write. This takes longer, and Week 8's capstone asks everyone to do a small version of it anyway.

Either way, some parts are **given** and some are **yours**:

| Given: the world and the instruments | Yours: the harness |
| --- | --- |
| `sahayak/store.py` (the shop's database) | `sahayak/llm.py`, `agent.py`, `prompt.py`, `registry.py`, `tools.py`, `schema.py` |
| `kb/` (policy documents), `diagnostics/` | `retrieval.py`, `memory.py`, `context.py`, `retry.py`, `sandbox.py` |
| `evals/tasks/` (graded tasks) | `permissions.py`, `hooks.py`, `verifiers.py`, `trace.py`, `failures.py` |
| `tests/` (the specification) | `prompts/*.md`, and in Week 8 the eval runner itself |

## Two habits that start on day one

**The failure diary.** Keep a file called `FAILURES.md`. Every time the agent does something wrong, write one line: the date, what you asked, what it did, what it should have done. Do not fix anything yet. This diary is where every harness piece in the course comes from, and in Week 8 it becomes your regression test set.

**The scorecard.** Every build day you run the same 24 graded tasks against the harness as it stands that week, and write the result in `SCORES.md`. By the end you have a column of numbers that shows what each week's work bought. One command produces it:

```bash
python -m evals.run --preset week3
```

A *preset* reproduces the harness as it stood at the end of a given week, so you can always rerun an earlier state and compare.

## Where the material comes from

The course follows the **Harness Engineering Roadmap 2026**: eleven stages, from "The Harness" to "Evaluation and Testing", each with must-do topics, optional topics, and tools. Every topic on that roadmap is covered, and [the roadmap page](./roadmap.md) shows you where.

It also draws on a study guide from *The AI Blueprint* that orders seven free external courses from first agent loop to a harness written from scratch. That guide's central rule is the one above, and its practice arc (draw the loop, list expected failures, baseline with 10 tasks, split maker from checker, rebuild from scratch, then delete) is built into these eight weeks. You do not need the external courses to complete this one. They are listed in [Sources and further study](../reference/sources.md) for when you want a second explanation of a topic.

## A note on the numbers you will see

Where a lesson shows a transcript or a score, it comes from a real run, and the lesson says which model produced it. Most were recorded with small open models running on a laptop-class CPU, because they are free and because they fail often enough to be instructive. A hosted model will fail less often and in the same ways. Your own numbers will differ from the ones printed here, and yours are the ones that matter.

Next: [meet the project](./the-project.md).
