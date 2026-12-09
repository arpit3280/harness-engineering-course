# Day 5: Thin or thick

<div class="lesson-meta">

**Stage 1: The Harness.** Covers the optional topics *Thin vs Thick* and *Harness vs Agent*.

**Time:** 40 minutes reading, 80 minutes practice.

</div>

## Where we are

Yesterday's loop was 40 lines, and the table of what it lacks was seven rows long. It is tempting to fix all seven at once. Today is about why you should not, how to tell which additions are worth their cost, and what a few overloaded words mean, so that you can read other people's writing on the subject.

## Two harnesses for the same job

Go back to Anthropic's game-maker experiment and look at what each harness consisted of.

The first was **thin**: one agent, a loop, some tools, and the request. It ran for 20 minutes and cost $9.

The second was **thick**: three agents with different jobs. A *planner* expanded the one-sentence request into a specification with 16 features across ten sprints. A *generator* built one sprint at a time. An *evaluator* opened the running application in a browser, clicked through it the way a user would, and failed any sprint that fell below a threshold. Before each sprint the generator and evaluator negotiated a written contract defining what "done" would mean. That run took 6 hours and cost $200.

> A **thin harness** gives the model tools and a loop and trusts it with the rest. A **thick harness** adds structure around the model: fixed stages, several model roles, mandatory checks, written state.

Neither is better in general. They sit at two ends of a range, and where you should be on it depends on the task and the model.

| | Thin | Thick |
| --- | --- | --- |
| Who controls the flow | Mostly the model | Mostly your code |
| Cost and latency | Low | Higher, often by a large factor |
| Handles unplanned requests | Well | Only as far as the structure allows |
| Predictability | Lower | Higher |
| Risk when the model errs | Errors pass straight through | Errors can be caught between stages |
| Ages as models improve | Well | Parts of it become dead weight |

### The thick harness got thinner

The most instructive part of Anthropic's write-up is what happened next. The author called the first thick harness "bulky, slow, and expensive" and set out to simplify it. The first attempt cut it back radically, and quality collapsed. It was not clear which parts had mattered. So the author switched to removing one component at a time and looking at the effect.

During that work a stronger model was released. With it, the sprint structure could be removed entirely: the new model could work coherently for more than two hours without having its job chopped into pieces. The evaluator moved from checking every sprint to a single pass at the end. The planner stayed, because without it the generator consistently built something smaller than what was asked for.

The article draws the general conclusion in one sentence: every component in a harness encodes an assumption about what the model cannot do on its own, and those assumptions are worth stress-testing, because they may be wrong and because they go stale as models improve.

You will do the same one-at-a-time removal on your own harness in Week 8.

## What kind of piece is this?

To decide whether a harness piece is worth adding, and later whether it can be removed, it helps to ask what job it does. Every piece you build in this course does one of four jobs.

| Job | What it does | Examples you will build | As models improve |
| --- | --- | --- | --- |
| **Connect** | Gives the model access to your world | Tools, policy search, customer memory | Stays. No model can know your orders |
| **Guide** | Raises the odds the model gets it right the first time | Prompt rules, tool descriptions, shaped results | Shrinks. Yesterday's necessary reminder is tomorrow's wasted tokens |
| **Guard** | Limits what can go wrong whatever the model does | Budgets, sandbox, permission gates, kill switch | Stays. A guard is not there because the model is weak |
| **Check** | Observes what happened, so that errors are caught or measured | Verifiers, the reviewing agent, traces, evals | Mostly stays, though some checks become unnecessary |

The same idea appears in other vocabularies. Birgitta Böckeler, writing about coding agents, divides a harness into *guides*, which steer the agent before it acts, and *sensors*, which observe afterwards and let it correct itself. Each can be *computational* (deterministic code such as a linter or a test) or *inferential* (another model's judgement). The split between deterministic code and model judgement will matter a great deal in Week 6: code is fast, free and never wrong about the thing it checks, while a judging model is slower, costs money, and can be wrong.

The practical use of the four jobs is this. When a piece is a **guide**, the one rule applies in full: add it only after a failure, and remove it when the failure stops. When a piece is a **guard** on something irreversible, such as moving money, you do not wait for the first disaster, and you do not remove it because the score did not change. A seat belt is not judged by the journeys on which nothing happened.

## Why not just build the thick one?

Three reasons.

**Cost multiplies.** Every added model call is paid for on every task. A reviewing agent doubles the calls for each reply. The thick game-maker harness cost over twenty times as much as the thin one. That is fine if the thin one produces a broken game, and waste if it would have produced a working one.

**Structure can hurt.** A fixed pipeline assumes you know the right steps in advance. When a customer asks something that does not fit, a rigid workflow forces the request through the wrong path. Anthropic's general guidance in *Building effective agents* is to find the simplest solution possible and only increase complexity when needed.

**You cannot tell what works.** If you add ten pieces at once and the agent improves, you do not know which of them did it. This is exactly what happened when the Anthropic author tried to simplify in one jump. If you add one piece and measure, you know.

So the plan for Sahayak is: start thin, with the 40-line loop. Thicken one piece at a time, each in response to a failure in your diary. Measure after each. Then, in Week 8, try removing each one.

## Words that get confused

**Harness and agent.** An agent is the whole acting system: model plus harness. People sometimes say "agent" when they mean only the model's behaviour, or only the loop. When someone says "the agent failed", ask which part: did the model decide badly, or did the harness give it bad information, or fail to stop it?

**Agent harness and evaluation harness.** The *agent harness* is what this course is mostly about: the system that lets a model act. An *evaluation harness* is the separate infrastructure that runs tasks against an agent and scores the results. You have been given one in `evals/`, and you open it up in Week 8.

**Harness and framework.** A framework such as LangChain, LangGraph, or the OpenAI and Claude agent SDKs is a library of ready-made harness parts. Some SDKs are closer to a complete harness that you configure. This course uses none of them, so that nothing is hidden from you. After it, you will be able to read any framework's documentation and recognise each part.

**Harness and product.** Claude Code, Cursor and Codex are harnesses with a user interface. When you write a `CLAUDE.md` file or approve a permission prompt, you are configuring someone else's harness. Week 2 and Week 6 come back to this.

**Scaffold, wrapper, orchestrator.** Near-synonyms. "Scaffold" often means the skeleton, as on Day 2. "Orchestrator" usually implies several agents being coordinated. "Wrapper" is sometimes used dismissively, as in "it's just a wrapper around the model". After this course you can judge how much work that word "just" is doing.

## Practice

### 1. Classify the pieces (20 minutes)

For each harness piece below, write which job it does (connect, guide, guard, check). Then mark whether you would expect to still need it with a much better model.

1. A tool that looks up an order
2. A line in the prompt: "Always look up the order before answering about it"
3. A hard limit of 8 model calls per customer message
4. A check that every rupee amount in a reply appears in a tool result
5. A rule in code: refunds above ₹2,000 need human approval
6. A second model that reviews each reply before it is sent
7. A log of every tool call and its result
8. A reminder in the prompt of today's date
9. A planner that splits each request into sub-tasks
10. A set of 24 graded tasks run before each release

<details>
<summary>One reasonable set of answers</summary>

1. Connect. Still needed.
2. Guide. Possibly not needed; test it.
3. Guard. Still needed.
4. Check. Probably still needed, though it may fire less often.
5. Guard. Still needed, and not judged by score.
6. Check. Depends on whether the task is beyond what the model does reliably alone.
7. Check. Still needed.
8. Connect, though it looks like a guide. No model knows today's date.
9. Guide. The first candidate for removal as models improve.
10. Check. Still needed.

</details>

### 2. Thin or thick? (20 minutes)

For each situation, say where on the range you would start and give one reason.

1. An internal tool that drafts replies for human support agents to edit before sending.
2. An agent that issues refunds without a human seeing them.
3. A chatbot that answers questions about your public documentation.
4. An agent that works for six hours unattended, building a web application.

### 3. Read a primary source (30 minutes)

Read Anthropic's *Harness design for long-running application development* (linked in [Sources](../reference/sources.md)). As you read, answer:

1. Which harness component caught the bug that broke the solo run's game?
2. The author says that out of the box the model was "a poor QA agent". What specifically did it do wrong, and how was that fixed?
3. Which component was removed when a better model arrived, and which was kept? Why?

### 4. Place Sahayak's future pieces (10 minutes)

Open your failure diary. For each row, write which kind of piece would address it: a connection, a guide, a guard or a check. Count how many of each you need. Most diaries at this point are dominated by connections, because the bare model knows nothing and can do nothing.

## Check yourself

1. Give two costs of a thick harness beyond money.
2. Why is a guard treated differently from a guide when deciding whether to add or remove it?
3. In the game-maker experiment, what went wrong when the author tried to simplify the harness all at once?
4. What is the difference between an agent harness and an evaluation harness?

<details>
<summary>Answers</summary>

1. Any two of: latency, rigidity when a request does not fit the planned structure, more parts that can break, parts that become dead weight as models improve, and difficulty knowing which part is doing the work.
2. A guide exists because the model tends to get something wrong, so it should be added after a failure and removed when the failure stops. A guard limits damage whatever the model does. It is justified by how bad the outcome would be, not by how often it happens, so it is not added only after a disaster or removed because the score stayed the same.
3. Quality dropped and it was not possible to tell which components had been doing the work. Removing one component at a time made each one's contribution visible.
4. An agent harness lets a model act on a task. An evaluation harness runs tasks against an agent and scores the results.

</details>

## Done when

- [ ] You have classified the ten pieces and compared with the suggested answers
- [ ] You have read the Anthropic article and answered the three questions
- [ ] Each row of your failure diary is marked with the kind of piece that would address it
