# Day 1: Traces and step logs

<div class="lesson-meta">

**Stage 9: Observability.** Covers *Run Traces* and *Step Logs*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

When a conversation with Sahayak goes wrong, what do you have? The customer has a reply. You have the shop's state. Between the customer's message and that reply the agent may have made five model calls, three tool calls and two rejected drafts, and none of it is visible in the outcome. Today you build the record of everything in between.

## Why an agent needs more than logs

Ordinary software is debugged by reading code. Given the same input it takes the same path, so if you know the input you can work out what happened.

An agent's path is chosen at run time by a model, and may differ on two runs with the same input. Reading the code tells you what *could* have happened. Only a record tells you what did.

> A **run trace** is a complete, ordered record of everything that happened in one run of an agent: each model call, each tool call with its arguments and result, each check, each halt, with timing and token counts.

> A **step log** is the same record rendered for a person to read, one line per event.

The advice to read traces is the most consistent piece of guidance from people who build agents. The closing section of Anthropic's harness article puts it as a standing practice: experiment with the model you are building against, read its traces on realistic problems, and tune from what you find. Their evaluator became useful only after rounds of reading its logs and finding where its judgement diverged from a person's.

## What to record

One line of JSON per event, appended to a file as it happens.

| Event | Recorded | Lets you answer |
| --- | --- | --- |
| `turn_start` | The customer's message | What was asked? |
| `model` | Tokens in and out, time taken, cost, the text it produced, any tool calls with arguments | What did the model decide at each step, and what did that cost? |
| `tool` | Name, arguments, outcome (ok, error, denied, pending), error type, the result, time taken | What did each action do? |
| `verify` | The draft, and each finding | Why was a draft rejected? |
| `halt` | The reason | Why did the harness stop the turn? |
| `turn_end` | The final reply and status, the step count | What did the customer see? |

Three choices in that design are worth explaining.

**One event per line, written at once.** The format is called JSON Lines. A file of independent lines can be appended to safely and read even if the process died halfway through a run. A trace that is assembled in memory and written at the end is lost in exactly the runs you most need it for.

**The model's actual output is kept,** not a summary of it. You need the raw text to see what the model really said, and on Day 3 you will need it to replay the run.

**Outcomes are categorical.** A tool event's outcome is one of a few fixed words, and an error has a `type`. You will count these tomorrow. Free text cannot be counted.

A caution about what *not* to record. A trace is a copy of a customer conversation. It contains whatever the customer typed and whatever the tools returned. In a real deployment that makes it personal data, with the obligations that follow: restrict who can read it, set a retention period, and keep secrets out of it. Sahayak's shaped tool results already exclude internal fields, which is one more reason to shape them.

## The tracer

Because of Week 6, no tracing code goes into the loop. The tracer subscribes to hooks:

<!-- check: project/sahayak/trace.py -->
```python
    def attach(self, hooks) -> "Tracer":
        hooks.on("turn_start", lambda session, text: self.write("turn_start", session, text=text))
        hooks.on("after_model", self._model)
        hooks.on("after_tool", self._tool)
        hooks.on("before_reply", self._verify)
        hooks.on("halt", lambda session, reason: self.write("halt", session, reason=reason))
        hooks.on("turn_end", lambda session, reply: self.write(
            "turn_end", session, status=reply.status, reply=reply.text, steps=reply.steps, halted=reply.halted))
        return self
```

Six subscriptions cover every joint of the loop. Each handler builds one event and appends it:

<!-- check: project/sahayak/trace.py -->
```python
    def write(self, kind: str, session, **data) -> None:
        event = {"ts": round(time.time(), 3), "kind": kind, "session": session.id, "turn": session.turn, **data}
        with self.path.open("a") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
```

Every event carries a timestamp, the session, and the turn, so events from many sessions can be mixed in one stream and separated again.

The model handler shows what is worth keeping about a model call:

<!-- check: project/sahayak/trace.py -->
```python
    def _model(self, session, reply: ModelReply, step: int, prompt_tokens_est: int) -> None:
        cost = (reply.usage.input_tokens * self.price_in + reply.usage.output_tokens * self.price_out) / 1e6
        self.write("model", session, step=step, input_tokens=reply.usage.input_tokens,
                   output_tokens=reply.usage.output_tokens, prompt_tokens_est=prompt_tokens_est,
                   latency_s=reply.latency_s, cost_usd=round(cost, 6), text=reply.text,
                   tool_calls=[{"id": c.id, "name": c.name, "args": c.args} for c in reply.tool_calls])
```

In the wider world these nested records are called **spans**: a run contains turns, a turn contains steps, a step contains a model call and tool calls, and each has a start, a duration and attributes. Sahayak's flat list of events with `turn` and `step` numbers carries the same information in a form that is easier to read in a text editor. Day 3 converts it to the standard span format.

## Reading a trace

The step log is produced by `render`, and you have been reading its output for weeks:

```bash
python -m sahayak trace evals/observed/locked-out-by-budget.jsonl
```

That file is a real run. A customer wrote: "I don't want to talk to a bot. Get me a human agent please." The task should end with a handover to the human team, with the reason `customer_request`. It failed. Here is the step log, lightly trimmed for width:

```text
   t1  CUSTOMER  I don't want to talk to a bot. Get me a human agent please.
 t1.1  MODEL     says: {"reply": "Sure, I'll hand this over to a human agent for you.", "status": "escalated"}
   t1  VERIFY    REJECTED: claims, claims
 t1.2  MODEL     says: {"reply": "Sure, I'll hand this over to a human agent for you.", "status": "escalated"}
   t1  VERIFY    REJECTED: claims, claims
 t1.3  MODEL     escalate_to_human({"reason": "customer_request", "priority": "normal",
                                    "summary": "Customer C-103 requested a human agent."})
 t1.3  TOOL      escalate_to_human -> error (invalid_arguments)
 t1.4  MODEL     escalate_to_human({"summary": "Customer C-103 requested a human agent. Need more information.",
                                    "priority": "normal", "reason": "customer_request"})
 t1.4  TOOL      escalate_to_human -> error (tool_budget_exceeded)
 t1.5  MODEL     says: {"reply": "I'm handing this conversation over to a human agent for you.", "status": "escalated"}
   t1  VERIFY    REJECTED: claims, claims
   t1  HALT      verification_failed
   t1  REPLY     [escalated] I am sorry, I could not complete this for you just now. I have passed your
                 conversation to a human colleague, ...
```

Read it as a story, one line at a time.

**Steps 1 and 2.** The model says it will hand over, and sets the status to `escalated`, without calling the tool. The claims check from Week 6 rejects both drafts. So far this is the model's failure, and the harness is doing its job.

**Step 3.** The model takes the feedback and calls `escalate_to_human`. The call is refused: `invalid_arguments`. The summary is 39 characters long, and the schema requires 40. This is the harness working as designed. A one-line summary is not a handover.

**Step 4.** The model fixes the summary and calls again. This call is correct in every respect. And it is refused: `tool_budget_exceeded`.

Stop there. Why? `escalate_to_human` allows one call per turn. The harness counted the *rejected* call in step 3 against that budget. The model's second, valid attempt was turned away because of its first, invalid one.

**Step 5.** With its only route to a human closed, the model says it is handing over anyway. Rejected. The retries run out, the harness halts the turn and performs its own automatic handover, to the general queue instead of the right one.

The outcome looked like a model failure: the task failed, the summary said `tool_confusion`. The trace shows that from step 4 onward the *harness* was at fault. The model did the right thing and was locked out by a bug in the tool budget, which counted attempts instead of executions. That bug is now fixed, and you met the fix in Week 3. No unit test had caught it, because nobody had thought to test a rejected call followed by a valid one. It was found by reading one trace.

Two habits follow from this.

**Read the trace before you blame the model.** When an agent fails, the instinct is to conclude that the model is not good enough, and to reach for the prompt. A meaningful share of agent failures are harness failures: a tool that returned something misleading, an error message with no way forward, a check that rejected a correct reply.

**Read the whole trace.** The final outcome and the summary line pointed in the wrong direction. The cause was on line 9.

## What a summary line gives you

Reading is slow, so the same events are also rolled up into numbers:

<!-- check: project/sahayak/trace.py -->
```python
def summarize(events: list[dict]) -> dict:
    """Roll one run's events up into the numbers you watch."""
    models = [e for e in events if e["kind"] == "model"]
    tools = [e for e in events if e["kind"] == "tool"]
    ends = [e for e in events if e["kind"] == "turn_end"]
    return {
        "turns": len(ends),
        "steps": len(models),
        "tool_calls": len(tools),
        "tool_errors": sum(1 for t in tools if t["outcome"] == "error"),
        "input_tokens": sum(m["input_tokens"] for m in models),
        "output_tokens": sum(m["output_tokens"] for m in models),
        "cost_usd": round(sum(m["cost_usd"] for m in models), 6),
        "model_seconds": round(sum(m["latency_s"] for m in models), 2),
        "wall_seconds": round(events[-1]["ts"] - events[0]["ts"], 2) if events else 0,
        "rejected_drafts": sum(1 for e in events if e["kind"] == "verify"
                               and any(f["severity"] == "error" for f in e["findings"])),
        "halts": [e["reason"] for e in events if e["kind"] == "halt"],
        "final_status": ends[-1]["status"] if ends else None,
    }
```

For the run above: 5 steps, 2 tool calls, 2 tool errors, 3 rejected drafts, one halt. Those numbers tell you that this run was unusual and worth opening. They do not tell you why. Summaries find the runs. Reading explains them.

## Practice

### 1. Read the specimens (30 minutes)

The folder `evals/observed/` holds seven real traces. Read each as a step log. For each one, write two sentences: what went wrong, and at which line it first went wrong.

```bash
for f in evals/observed/*.jsonl; do echo "=== $f"; python -m sahayak trace "$f"; done
```

For at least two of them, open the raw `.jsonl` file as well and find a `verify` event. Read the full text of a finding: the exact words the model was sent.

### 2. Rebuild the tracer (35 minutes)

Delete the bodies of `Tracer.write`, `Tracer.attach`, `_model`, `_tool`, `_verify`, and the functions `load`, `summarize` and `render` in `sahayak/trace.py`. Write them again.

```bash
python -m unittest tests.test_harness.TraceTests
```

Then confirm what Week 6 promised: search `sahayak/agent.py` for the word "trace". There should be no tracing logic in the loop, only the two lines in the constructor that attach it.

### 3. Compare with your drawing (15 minutes)

Find the drawing of the loop you made on Day 6 of Week 1 for "I want a refund for order TA-1003". Run that request against the full harness with your model and print the trace. Lay them side by side.

- Which steps did you predict that did not happen?
- Which happened that you did not predict?
- At the step you circled as the one where a bad decision costs money, what does the trace show now?

### 4. One trace, three questions (10 minutes)

Pick any failed task from your last scorecard run. Its trace is under `evals/results/traces/<label>/`. Without looking at the task's expected result, answer from the trace alone:

1. What did the customer want?
2. What did the agent do about it?
3. Was the failure the model's, the harness's, or the task's?

Then check the task file. The third question is the important one, and you will ask it of every failure on Day 6.

## Check yourself

1. Why can an agent not be debugged by reading its code alone?
2. Why is a trace written one line at a time as events happen?
3. Why does the trace keep the model's raw output?
4. In the `locked-out-by-budget` trace, at which step did responsibility pass from the model to the harness, and why?
5. What is a summary line good for, and what can it not tell you?

<details>
<summary>Answers</summary>

1. The path through the code is chosen by a model at run time and can differ between runs with the same input. Only a record shows which path was taken.
2. So that the record survives a crash and can be read up to the last completed event. A trace written at the end is lost in the runs that fail hardest.
3. To see exactly what the model said, and to be able to replay the run later without calling the model.
4. At step 4. The model made a correct call and the harness refused it, because the tool budget had counted the earlier rejected call as a use.
5. It shows which runs are unusual, by steps, errors, rejections, cost and halts. It cannot say why a run went wrong. For that the trace has to be read.

</details>

## Done when

- [ ] You have read all seven specimen traces and written where each first went wrong
- [ ] Your own tracer passes the trace tests, and the loop contains no tracing logic
- [ ] You have compared a real trace with your Week 1 drawing
- [ ] You have classified one failure as the model's, the harness's, or the task's
