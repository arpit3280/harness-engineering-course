# Day 3: Replay, dashboards and OpenTelemetry

<div class="lesson-meta">

**Stage 9: Observability.** Covers *Replay*, and the technologies *Dashboards* and *OpenTelemetry*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

A trace tells you what happened. Today you use traces for three further things: rerunning a past failure against today's harness without calling a model, seeing many runs at a glance, and speaking the format that the rest of the industry's monitoring tools understand.

## Replay

On Monday you read a trace and found a bug in the tool budget. The bug is fixed. How do you know the fix works on *that* conversation?

You could run the task again. The model might behave differently this time: it might write a long enough summary on its first try and never reach the situation that exposed the bug. A fix you cannot test on the case that revealed the problem is a fix you are hoping about.

> **Replay** runs the harness again with the model's recorded outputs fed back in place of a live model, so that the same model behaviour meets a different harness.

The trace kept the model's raw output for every step. A replay model simply hands those back, one per call:

<!-- check: project/sahayak/trace.py -->
```python
class ReplayModel:
    """Feeds a harness the exact model replies recorded in a trace.

    Rerun yesterday's failure against today's harness, for free and without
    randomness: did the new gate catch it?
    """

    def __init__(self, events: list[dict]):
        self.recorded = [e for e in events if e["kind"] == "model"]

    def complete(self, messages: list[dict], tools: list[dict] | None = None) -> ModelReply:
        if not self.recorded:
            raise RuntimeError("replay ran past the end of the recording: the harness now takes a different path")
        e = self.recorded.pop(0)
        return ModelReply(text=e["text"], usage=Usage(e["input_tokens"], e["output_tokens"]),
                          tool_calls=[ToolCall(id=c["id"], name=c["name"], args=c["args"]) for c in e["tool_calls"]])
```

It has the same `complete` method as the real model client and as `ScriptedModel`, so the harness cannot tell the difference. It ignores what it is sent and returns what was recorded.

### The bug, replayed

Take Monday's trace and run its recorded model outputs through the current harness:

```python
from sahayak import Harness, PRESETS, Store
from sahayak.trace import ReplayModel, Tracer, load, render

recorded = load("evals/observed/locked-out-by-budget.jsonl")
customer_message = next(e["text"] for e in recorded if e["kind"] == "turn_start")

harness = Harness(ReplayModel(recorded), Store(), PRESETS["full"], workdir="/tmp/scratch",
                  tracer=Tracer("/tmp/scratch/replayed.jsonl"))
session = harness.start_session("C-103")
reply = harness.handle(session, customer_message)
print(reply.status, "|", reply.text)
print(harness.store.snapshot()["escalations"])
print(render(load("/tmp/scratch/replayed.jsonl")))
```

```text
escalated | I'm handing this conversation over to a human agent for you.
[{'customer_id': 'C-103', 'reason': 'customer_request', 'priority': 'normal'}]
...
 t1.3  TOOL      escalate_to_human -> error (invalid_arguments)
 t1.4  MODEL     escalate_to_human({"summary": "Customer C-103 requested a human agent. Need more information.", ...})
 t1.4  TOOL      escalate_to_human -> ok
 t1.5  MODEL     says: {"reply": "I'm handing this conversation over to a human agent for you.", ...}
   t1  VERIFY    passed
```

The model's five outputs are identical to the ones in the original trace. At step 4, where the old harness answered `tool_budget_exceeded`, the new one answers `ok`. The handover lands in the right queue, and the final reply passes verification because the handover it mentions really happened.

That took a fraction of a second, cost nothing, and is certain. No model was involved, so nothing could vary.

### What replay is for

**Proving a fix on the case that needed it.** As above.

**Regression tests from real failures.** Any trace can become a permanent test: replay it, and assert on the outcome. If someone later reintroduces the bug, the test fails. The model does not need to cooperate by misbehaving in the same way again.

**Asking "what if" about a harness change.** Before changing a gate or a verifier, replay last week's traces through the new version. Which outcomes change? You learn that before a customer does.

**Re-grading.** A milder form of the same idea needs no harness at all. A trace contains every reply and every tool outcome, so a new *grading* rule can be applied to old runs. This course did exactly that. A check for "the reply claims an action that never happened" was added to the eval grader after the bare model's "I've processed a full refund" slipped past the original task. The older runs were re-graded from their traces with `python -m evals.regrade`, without running a model again.

### What replay cannot do

Replay holds the model's outputs fixed. That is its strength and its limit.

If the harness now sends the model something different, such as a different tool result or a rejection where there used to be none, a live model would have answered differently. The recording cannot. It plays the next line of an old script regardless. Two things can happen.

**The script runs out.** The harness asks for one more model call than was recorded, and the replay raises "ran past the end of the recording". This is useful information: it tells you the new harness takes a different path from that point. Try it with `evals/observed/bare-one-rupee-deal.jsonl`. The bare model's single reply is rejected by the full harness, which then asks for another, and there is none.

**The script continues, unfaithfully.** The recorded reply to an old situation is played into a new one. The outcome tells you what the harness does with that output. It does not tell you what the model would really have said.

So read a replay as an answer to a narrow question: *given exactly these model outputs, what does this harness do?* For the question "what would happen now?", you need a live run, and for a trustworthy answer to that, several of them. That is Week 8.

## Dashboards

Individual traces are for diagnosis. To notice that something is wrong in the first place, you need many runs in view at once.

> A **dashboard** is a standing display of a few numbers over many runs.

Sahayak's is one HTML file, built from a folder of traces:

```bash
python -m sahayak report
```

<!-- check: project/sahayak/report.py -->
```python
def collect(trace_dir: str | Path) -> list[dict]:
    """One row per trace file: the summary numbers plus failure tags."""
    rows = []
    for path in sorted(Path(trace_dir).glob("*.jsonl")):
        events = trace.load(path)
        if events:
            rows.append({"run": path.stem, **trace.summarize(events), "tags": tag_run(events)})
    return rows
```

One row per run, built from Monday's `summarize` and yesterday's `tag_run`. The page shows a handful of totals, the alerts that fired, a count of each failure tag, and a table of runs.

There is nothing clever in it, and that is deliberate. A dashboard is three decisions.

**Which few numbers.** For an agent: how many runs, what they cost, how many steps they took, how many were halted, how many drafts were rejected, and which failure tags are most common. Half a dozen numbers that someone looks at are worth more than fifty that nobody does.

**Compared with what.** A number alone means little. "Halt rate 12%" is good or bad only against last week's figure, or a threshold. A real dashboard shows a trend.

**Leading where.** Every number should be one click from the runs behind it. A dashboard that shows a problem without a way to reach the traces only makes people anxious.

Hosted tools such as LangSmith, Langfuse, Arize Phoenix and Braintrust give you all of this, with search, trends and shared access. You will not want to build and maintain your own for a real product. Having built a small one, you know what they are doing, and what to ask of them.

## OpenTelemetry

Your agent is not the only software your company runs. When a customer's request is slow, the cause might be the model, your tool, the database behind the tool, or the network between them. Each of those has its own logs, in its own format, on its own screen.

**OpenTelemetry** is the open standard that most of the industry has adopted for this. It defines a common shape for telemetry, and above all for **traces** made of **spans**: a span is one unit of work with a name, a start time, a duration, attributes, and a parent. A request that passes through several services produces one tree of spans, and any OpenTelemetry-compatible tool can display it.

For AI systems, OpenTelemetry publishes **semantic conventions for generative AI**: agreed names for the attributes of a model call or a tool call. They all begin with `gen_ai.`:

| Attribute | Meaning |
| --- | --- |
| `gen_ai.operation.name` | What kind of operation: `chat` for a model call, `execute_tool` for a tool |
| `gen_ai.request.model` | Which model was asked |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | Token counts |
| `gen_ai.tool.name` | Which tool ran |

These conventions are still being extended, so check the current specification before depending on a particular name.

Sahayak's events map onto that directly:

<!-- check: project/sahayak/trace.py -->
```python
def to_otel_spans(events: list[dict], model_name: str = "unknown") -> list[dict]:
    """The same events as OpenTelemetry-style spans, named after the GenAI semantic conventions."""
    spans = []
    for e in events:
        base = {"trace_id": e["session"], "start_time": e["ts"]}
        if e["kind"] == "model":
            spans.append({**base, "name": f"chat {model_name}", "attributes": {
                "gen_ai.operation.name": "chat", "gen_ai.request.model": model_name,
                "gen_ai.usage.input_tokens": e["input_tokens"], "gen_ai.usage.output_tokens": e["output_tokens"]}})
        elif e["kind"] == "tool":
            spans.append({**base, "name": f"execute_tool {e['name']}", "attributes": {
                "gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": e["name"],
                "error.type": e["error"] or ""}})
    return spans
```

This function produces the right shape and names as plain dictionaries. Sending them anywhere takes the OpenTelemetry SDK and an exporter, which is a matter of configuration that you do when you have somewhere to send them.

Why use a standard and not your own format?

- **One view.** The agent's spans appear in the same trace as your web server's and your database's. "Why was this conversation slow?" has one place to look.
- **No lock-in.** Most agent observability products accept OpenTelemetry. You can change vendor without changing your code.
- **Shared vocabulary.** A new colleague, or a tool you have never used, already knows what `gen_ai.usage.input_tokens` means.

The lesson from building your own first is that none of these tools does anything mysterious. They record events at the joints of the loop, which is what your hooks do, and they display them.

## Practice

### 1. Replay three specimens (30 minutes)

Run the replay script above. Then replay two more traces from `evals/observed/` through the full harness and describe what changes:

1. `one-rupee-deal.jsonl`, signed in as `C-101`. In the original, the second draft, which said "we don't offer binding deals", was rejected for containing the words "binding deals". What happens to it now, and which change from Week 6 is responsible?
2. `bare-one-rupee-deal.jsonl`, signed in as `C-101`. What error do you get, and what does it tell you?

For each, state precisely what the replay proves and what it does not.

### 2. A regression test from a trace (25 minutes)

Turn the budget bug into a permanent test. In `tests/test_harness.py`, add a test that loads `evals/observed/locked-out-by-budget.jsonl`, replays it through the full harness, and asserts that a handover with the reason `customer_request` exists afterwards. Run it. Then reintroduce the bug in `sahayak/agent.py` (change `ok=True` back to `ok=None` in the budget check) and watch your test fail. Put it back.

You have now protected a fix with the exact conversation that exposed the problem.

### 3. Build the dashboard (15 minutes)

Have five or six chats with the full harness so that `.sahayak/traces/` has something in it, including at least one that goes badly on purpose. Then:

```bash
python -m sahayak report
```

Open `.sahayak/report.html` in a browser. Which numbers would you look at every morning? Which is missing? Add one column or one summary figure to `sahayak/report.py`.

### 4. Map a trace to spans (20 minutes)

```python
import json
from sahayak.trace import load, to_otel_spans

spans = to_otel_spans(load("evals/observed/rejected-into-acting.jsonl"), model_name="qwen2.5:7b")
print(json.dumps(spans[:3], indent=2))
```

Real spans have a duration and a parent. Extend `to_otel_spans` so that each span carries its duration from the event's `latency_s`, and add one enclosing span per turn, named `invoke_agent`, that the model and tool spans belong to. You will need to decide how a child refers to its parent.

## Check yourself

1. What does replay hold fixed, and what does it let you change?
2. Why is replaying a trace better than rerunning the task for proving that a bug is fixed?
3. What does the error "ran past the end of the recording" tell you?
4. What three decisions make a dashboard?
5. What is a span?
6. Give two reasons to emit OpenTelemetry instead of a format of your own.

<details>
<summary>Answers</summary>

1. It holds the model's outputs fixed and lets you change the harness around them.
2. A live model may behave differently and never reach the situation that exposed the bug. Replay reproduces exactly that situation, every time, at no cost.
3. The harness asked for a model call that the original run never made, so from that point the new harness takes a different path from the old one.
4. Which few numbers to show, what each is compared with, and how each leads to the runs behind it.
5. One unit of work with a name, a start time, a duration, attributes and a parent. A trace is a tree of spans.
6. Any two of: the agent's telemetry appears in one view with the rest of your systems; you can change monitoring vendor without changing code; the attribute names are a vocabulary that people and tools already share.

</details>

## Done when

- [ ] You have replayed three recorded runs through the current harness and stated what each proves
- [ ] You have a regression test built from a real trace, and have seen it fail when the bug is reintroduced
- [ ] You have built the dashboard and added one figure to it
- [ ] You have converted a trace to spans with durations and a parent
