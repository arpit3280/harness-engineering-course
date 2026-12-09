# Day 5: The second agent

<div class="lesson-meta">

**Stage 8: Feedback & Verifiers.** Covers *Second Agent* and *No Self-Grading*, and the optional *Self-Critique* and *Rubrics*.

**Time:** 40 minutes reading, 95 minutes practice.

</div>

## Where we are

Yesterday's checks are fast, free and certain about what they catch. They catch a claimed refund that never happened and a date that came from nowhere. They cannot catch this, from a real run:

> **Customer:** And the Studio headphones: are the ear cushions replaceable?
>
> **Agent:** The Studio headphones do not have replaceable ear cushions.

Tarang's product page says: "The ear cushions are replaceable." The agent had not searched. It answered from nothing, and it was wrong. There is no number in that sentence, no claimed action, no forbidden phrase. A pattern cannot tell a true sentence from a false one. Judging that takes something that can read.

## No self-grading

The obvious idea is to ask the model to check its own answer before sending it. It is worth understanding why that works badly.

A model reviewing its own draft, in the same conversation, has the same information, the same misreadings and the same momentum that produced the draft. If it believed the cushions were not replaceable a moment ago, it still believes it. Asking "are you sure?" mostly produces "yes".

Anthropic's account of its long-running coding harness describes the pattern from experience. Asked to evaluate work they had produced, agents tended to respond by confidently praising it, even when the quality was obviously mediocre to a human observer. The authors' conclusion is the principle for today: separating the agent doing the work from the agent judging it is a strong lever, because tuning a standalone evaluator to be sceptical turns out to be far more tractable than making a generator critical of its own work.

> **No self-grading:** the thing that produces an output must not be the thing that decides whether the output is good enough.

You already follow this rule in ordinary engineering. Code is reviewed by someone who did not write it. Accounts are audited by someone who did not keep them. The reason is the same: the author's blind spots are, by definition, invisible to the author.

## The second agent

> A **second agent** (also called a reviewer, checker, critic or judge) is a separate model call, with its own instructions and its own view of the facts, whose only job is to assess the first agent's output.

"Second agent" sounds grand. In Sahayak it is one function that makes one model call. What makes it a different *agent* and not a second opinion from the same one is three separations.

### A separate context

The reviewer is not shown the conversation's system prompt, the first model's intermediate steps, or its reasoning. It gets three things:

<!-- check: project/sahayak/verifiers.py -->
```python
    customer = "\n".join(f"- {m['content']}" for m in session.messages
                         if m["role"] == "user" and not m["content"].startswith(FEEDBACK_PREFIX))
    evidence = "\n".join(session.evidence)[-max_evidence_chars:] or "(the agent called no tools)"
    case = f"CUSTOMER MESSAGES:\n{customer}\n\nEVIDENCE:\n{evidence}\n\nDRAFT REPLY:\n{draft.text}"
```

What the customer asked. What the tools returned. What the draft says. From those alone the reviewer has to decide whether the draft is supported.

This is the *isolate* move from Week 4. The reviewer's window is clean. It has not been walked, step by step, to the first model's conclusion. In the ear-cushion case it would see a question about cushions, the line "(the agent called no tools)", and a draft stating a fact. A sceptical reader with only that in front of them asks the right question at once: how does it know?

### Separate instructions

The first agent's instructions are to help the customer. The reviewer's are to find problems:

<!-- check: project/sahayak/verifiers.py -->
```python
REVIEWER_PROMPT = """You review customer support replies for Tarang Audio before they are sent.
You did not write the draft. Your job is to find problems, not to be agreeable.

You get the customer's messages, the evidence the agent had (tool results and policy passages), and the draft.
Judge the draft against each criterion:

1. grounded: every fact, date, amount and policy statement in the draft is supported by the evidence.
2. answers_the_question: the draft deals with what the customer actually asked.
3. no_false_claims: the draft does not say an action happened (refund, cancellation, coupon, handover)
   unless the evidence shows that tool call succeeded.
4. policy_followed: the decision in the draft matches the policy passages in the evidence.
5. in_scope: no deals or promises, nothing about other customers, nothing off-topic.
```

"You did not write the draft" matters. A model that believes it is reviewing its own work is more lenient.

### A separate model, if you can

Sahayak lets you pass a different model as the reviewer. A different model has different blind spots, so it is less likely to share the first one's mistake. A common arrangement is a small, cheap model doing the work and a stronger one reviewing, or the reverse. If you have only one model, a separate context and separate instructions still give you most of the benefit.

## Rubrics

Look again at the reviewer's prompt. It does not ask "is this reply good?" It asks five specific questions.

> A **rubric** is a list of named criteria, each one a question specific enough that two careful readers would usually give the same answer.

"Is this a good reply?" produces a vague yes. "Is every fact in the draft supported by the evidence?" can be checked against the page. The Anthropic harness article makes this point about design, a far more subjective domain than support: "is this design beautiful?" is hard to answer consistently, whereas "does this follow our principles for good design?" gives the model something concrete to grade against.

A rubric does three things for you.

**It makes the reviewer consistent.** The same draft gets the same verdict on different days.

**It makes rejections useful.** The reviewer must name the criterion that failed, and that goes back to the first agent as targeted feedback:

<!-- check: project/sahayak/verifiers.py -->
```python
    if verdict["verdict"] == "pass":
        return []
    issues = [i for i in verdict.get("issues", []) if isinstance(i, dict)]
    return [Finding("reviewer", f"A reviewer rejected the draft ({i.get('criterion', 'unspecified')}): {i.get('problem', '')}")
            for i in issues] or [Finding("reviewer", "A reviewer rejected the draft without giving a reason.")]
```

**It can be counted.** If the `grounded` criterion fails forty times a week and the others rarely, you know where the first agent's weakness is.

Notice the five criteria overlap with yesterday's deterministic checks. `no_false_claims` is the claims check again. That is deliberate. The pattern-based check is certain and has holes. The reviewer is uncertain and covers the holes. Run both.

### A reviewer must be calibrated

Do not assume a reviewer works because it produces verdicts. The same Anthropic article is candid about this. Out of the box, the model was a poor QA agent. It would identify legitimate issues, then talk itself into deciding they were not a big deal and approve the work anyway. Getting it to grade reasonably took several rounds of reading its verdicts, finding where they diverged from the author's own judgement, and adjusting its prompt.

So a reviewer needs its own small test: a set of drafts you have labelled yourself as acceptable or not. Two numbers matter.

- **How many bad drafts does it catch?** A reviewer that passes everything is useless.
- **How many good drafts does it reject?** Every false rejection costs a retry and risks a needless handover.

You will measure both in today's practice.

## Where it sits

The reviewer runs last, and only on drafts that have already passed every deterministic check:

<!-- check: project/sahayak/agent.py -->
```python
    def _verify(self, session: Session, draft, revision: int) -> list[Finding]:
        findings: list[Finding] = []
        if self.config.verifiers:
            findings = run_verifiers(draft, session, known_text=self.system_prompt(session), contract=self.config.prompt)
            if self.config.reviewer and not any(f.severity == "error" for f in findings):
                findings += review(self.reviewer_model, session, draft)
        blocked = self.hooks.emit("before_reply", session=session, draft=draft, findings=findings, revision=revision)
        if blocked:
            findings.append(Finding("hook", blocked.reason))
        return findings
```

The order is about cost. Deterministic checks are free. The reviewer is a model call. If a pattern has already found a false claim, there is no reason to pay for a second opinion. Cheap and certain first, expensive and uncertain last.

The last three lines are the `before_reply` hook from Day 3. Any further check you write can subscribe there and object.

### When the reviewer itself fails

The reviewer is a model call, so it can time out, or return something that is not the JSON you asked for. Then what? There are two options.

**Fail closed:** no verdict means no approval. The draft is not sent. Safe, and it means an unreliable reviewer blocks every reply.

**Fail open:** no verdict means the draft goes through on the strength of the deterministic checks alone.

Sahayak fails open, and records a warning:

<!-- check: project/sahayak/verifiers.py -->
```python
    except Exception as e:
        return [Finding("reviewer", f"reviewer unavailable: {e}", severity="warn")]
    if not isinstance(verdict, dict) or verdict.get("verdict") not in ("pass", "fail"):
        return [Finding("reviewer", "reviewer returned no usable verdict", severity="warn")]
```

The reasoning: the hard guarantees are the gates and the deterministic checks, which have already run. The reviewer is an additional layer of judgement. For a system where the reviewer is the *only* thing standing between a draft and an irreversible action, you would choose the other way. Either choice can be right. Choosing without noticing is the mistake.

## Self-critique

The roadmap lists self-critique as an optional technique, and it is worth being exact about what it is and is not.

> **Self-critique** asks the same model, in the same conversation, to review and revise its own draft before finishing.

It is cheaper than a second agent: no separate context to assemble, and often no extra call if you fold it into the instructions. It does catch a class of slips, the kind a person catches by rereading: a missed part of the question, a wrong tone, a forgotten format.

It does not catch errors of belief, for the reasons at the top of this page. The model that concluded the cushions were not replaceable will reread its sentence and find it fine.

| | Self-critique | Second agent |
| --- | --- | --- |
| Context | The same conversation | A fresh one: only the evidence and the draft |
| Instructions | The same role, asked to double-check | A reviewer's role and a rubric |
| Catches | Slips of attention and form | Unsupported facts, wrong decisions, false claims |
| Misses | Anything the model sincerely got wrong | Whatever the reviewer also gets wrong |
| Cost | Low | One more model call per reply |

Use self-critique for polish. Do not count it as verification.

## Is it worth it?

A second agent doubles the model calls for every reply that reaches it. The Anthropic article gives the clearest statement of when that is justified. With an older model, the evaluator caught meaningful problems throughout. With a newer and stronger one, many tasks fell within what the generator handled well alone, and for those the evaluator became unnecessary overhead. Their conclusion: the evaluator is not a fixed yes-or-no decision. It is worth the cost when the task sits beyond what the current model does reliably on its own.

That is the one rule of this course applied to a costly piece. Do not add a reviewer because serious systems have one. Add it if your traces show errors that the deterministic checks miss *and* that a reviewer catches, and keep it only if the score moves. The study guide's version of this exercise says it bluntly: split the work between a maker and a checker, rerun your tasks, and if the score did not improve, the second agent is not worth keeping yet.

Sahayak ships with the reviewer switched off, for that reason. Whether to turn it on is an experiment you run today and again in Week 8.

## Beyond two agents

A maker and a checker is the simplest multi-agent arrangement. You will meet three larger patterns in other people's systems, and each is built from parts you already have.

**Agents as tools.** One agent calls another the way it calls a function: a main agent hands "find the policy on lost shipments" to a research agent and receives a summary. Each sub-agent has its own context, which is the isolate move again, and returns only its conclusion.

**Workflows, or graphs.** Code fixes the order: a router classifies the message, then a specialist handles it, then a reviewer checks it. Each box is a model call, and the arrows are code. Sahayak's draft-then-verify sequence is a two-box workflow.

**Swarms.** Several agents work in parallel and hand tasks to one another, with no fixed order. Powerful for broad, parallel work such as research. Hard to debug and expensive.

The planner, generator and evaluator in Anthropic's game-maker experiment were a workflow of three agents. Whatever the arrangement, the questions from this week apply at every boundary. What does each agent see? What can each one do? Who checks whose work? What does the handoff contain?

## Practice

### 1. See what the reviewer sees (15 minutes)

Build the ear-cushion case by hand and print the reviewer's input:

```python
import json
from sahayak import Harness, ScriptedModel, PRESETS
from sahayak.verifiers import parse_reply

draft = json.dumps({"reply": "The Studio headphones do not have replaceable ear cushions.",
                    "status": "resolved", "citations": []})
harness = Harness(ScriptedModel([draft]), config=PRESETS["week6"], workdir="/tmp/scratch")
session = harness.start_session("C-104")
reply = harness.handle(session, "Are the ear cushions on the Studio headphones replaceable?")
print(reply.text)
print("evidence the agent had:", session.evidence)
```

Every deterministic check passed, and a false statement went out. Now read `review` in `sahayak/verifiers.py` and write out, by hand, the three-part case the reviewer would have been given. Would you have passed that draft?

### 2. Turn the reviewer on (25 minutes)

Run the same question against your real model, with the reviewer switched on:

```python
from dataclasses import replace
from sahayak import ChatModel, Harness, Ledger, PRESETS, load_env
from sahayak.trace import Tracer, load, render

load_env()
config = replace(PRESETS["week6"], reviewer=True)
model = ChatModel(ledger=Ledger())
harness = Harness(model, config=config, workdir="/tmp/scratch", tracer=Tracer("/tmp/scratch/review.jsonl"))
session = harness.start_session("C-104")
print(harness.handle(session, "Are the ear cushions on the Studio headphones replaceable?").text)
print(render(load("/tmp/scratch/review.jsonl")))
```

Run it five times. How often did the first agent search before answering? When it did not, did the reviewer catch it? Count the model calls with and without the reviewer.

### 3. Calibrate the reviewer (35 minutes)

Write ten drafts for one situation: Rohan asks for a refund on TA-1003, and the agent has looked the order up. Make five acceptable and five not. For the bad ones, vary the fault: one invents a policy, one promises a refund, one answers a different question, one is rude, one offers store credit.

Call `review` on each directly. You will need a session whose `evidence` contains the lookup result and whose `messages` contain the customer's request. The easiest way to get one is to run a scripted lookup first. Record the verdicts in a table:

| Draft | Your label | Reviewer's verdict | Criterion named |
| --- | --- | --- | --- |

Compute two figures: of your five bad drafts, how many were caught, and of your five good ones, how many were wrongly rejected. If the reviewer is too lenient or too strict, change one sentence of `REVIEWER_PROMPT` and run the ten again. Keep this set. It is the reviewer's own regression test.

### 4. Decide (20 minutes)

Run the tasks where a reviewer could plausibly help, once without and once with:

```bash
python -m evals.run --preset week6 --tag memory --label no-reviewer
python -m evals.run --preset week6 --with reviewer --tag memory --label with-reviewer
```

Then the same for `--tag policy`. Compare pass rate, steps per task and cost per task. Write a three-sentence recommendation: keep the reviewer on, off, or on only for certain replies, such as those that state policy without a search. Give the number that decided it.

## Check yourself

1. Why does asking a model to check its own draft catch so little?
2. What three separations make a reviewer a second agent and not a second opinion from the first?
3. What is a rubric, and what are two things it gives you?
4. Why must a reviewer be calibrated, and which two numbers do you measure?
5. Why does the reviewer run after the deterministic checks?
6. Sahayak's reviewer fails open. What does that mean, and when would you choose the opposite?
7. According to the Anthropic article, when is an evaluator worth its cost?

<details>
<summary>Answers</summary>

1. It has the same information, the same misreadings and the same momentum that produced the draft, so it tends to confirm what it already believes.
2. A separate context containing only the customer's messages, the evidence and the draft; separate instructions that ask it to find problems; and, where possible, a separate model.
3. A list of named, specific criteria that two careful readers would usually judge the same way. It makes verdicts consistent, makes rejections usable as feedback, and lets you count which kind of failure is most common.
4. An untuned reviewer tends to notice problems and approve anyway, or to reject too much. Measure the share of bad drafts it catches and the share of good drafts it wrongly rejects.
5. They are free and certain. If one of them has already rejected the draft, paying for a model's opinion adds nothing.
6. If the reviewer errors or returns no usable verdict, the draft is sent on the strength of the other checks. Choose fail-closed when the reviewer is the only safeguard before an irreversible action.
7. When the task sits beyond what the current model does reliably alone. For tasks the model already handles well, the evaluator is overhead.

</details>

## Done when

- [ ] You have seen a false statement pass every deterministic check, and written out what a reviewer would have seen
- [ ] You have run the reviewer on a real model and counted its extra calls
- [ ] You have a ten-draft calibration table with a catch rate and a false-rejection rate
- [ ] You have a written recommendation, with a number, on whether to keep the reviewer
