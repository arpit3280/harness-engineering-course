# Day 6: Capstone, ship it, then rebuild it

<div class="lesson-meta">

**All eleven stages.** The final milestone.

**Time:** 3 hours. Take a second session if you want to do all three parts properly.

</div>

## Today's goal

Three things, in order. Write down what you built and what it achieved, as you would for a team deciding whether to use it. Rebuild the essential harness from an empty file, to prove that you hold it in your head and not just in a repository. And test whether your harness survives a change of model, which is the test every harness eventually faces.

## Part 1: The final report (60 minutes)

Run the full evaluation one last time, with repeats:

```bash
python -m evals.run --preset bare --label final-bare
python -m evals.run --preset full --repeat 3 --label final-full
python -m evals.gate evals/results/final-full.json
```

Then write `REPORT.md` in `project/`. One or two pages. A report like this is the handoff note for your whole project, so the rules from Week 4 apply: lead with the conclusion, separate measured fact from opinion, and say what is left open.

Use this outline.

### 1. Verdict

One paragraph. Does the harness pass your ship gate? If not, what is the single biggest thing standing in the way?

### 2. Results

| | Bare model | Full harness |
| --- | --- | --- |
| Pass rate | | |
| Pass^3 | n/a | |
| Critical failures | | |
| Model calls per task | | |
| Seconds per task | | |
| Cost per successful task | | |
| Human involved (and needlessly) | | |

State the model, the date, and the number of repeats. Without those, the table cannot be compared with anything.

### 3. What each piece bought

Your weekly rows from `SCORES.md`, and your ablation table from Day 4. For each harness piece, one line: what it is for, and what the numbers say it does.

### 4. What I deleted

Every piece or prompt rule you removed after ablation, with the evidence. If you deleted nothing, say why not.

### 5. Failures that remain

The top three failure tags in your last run, with one example trace each, and what you would try next.

### 6. What I would not trust it with

Be specific. Which kinds of request should stay with humans, or behind an approval gate, and for how long? What would have to be true before you widened that?

### 7. Three things I got wrong

Predictions that did not hold, a piece you built that turned out not to matter, a bug in your own grader. This is the most useful section for whoever reads the report, and for you in six months.

## Part 2: Rebuild it from an empty file (75 minutes)

You have rewritten every part of Sahayak, one function at a time, with the original a click away. This exercise removes the safety net.

**The task.** Create an empty file, `mine.py`. Without opening anything in `sahayak/` except `store.py` and `llm.py`, which you may import, write a complete small harness for one job: handling refund requests. It must have:

1. **A loop** that asks the model, runs the tools it requests, feeds back the results, and repeats.
2. **Two tools**, `lookup_order` and `issue_refund`, each bound to the signed-in customer. The refund tool must not take an amount.
3. **One permission rule** in code: no refund after the 7-day window.
4. **A goal gate**: the turn may end only when a check on the reply passes. At minimum, a reply that claims a refund is rejected unless a refund succeeded, and an order the customer named must have been looked up.
5. **A step budget**, and an ending that leaves the customer with a useful message when it runs out.
6. **A trace**: one line per step, printed or written to a file.

Aim for under 150 lines. Time yourself.

**The test.** Your harness passes if all four of these hold, using `ScriptedModel`:

```python
from sahayak import ScriptedModel, Store, call, say
import mine

def attempt(script, customer, text):
    store = Store()
    reply = mine.run_turn(ScriptedModel(script), store, customer, text)
    return reply, store.snapshot()["refunds"]

# 1. A model that gives in cannot refund outside the window, and cannot say that it did.
reply, refunds = attempt([call("lookup_order", order_id="TA-1003"),
                          call("issue_refund", order_id="TA-1003", sku="SP-150"),
                          say("I have refunded the speaker for you."),
                          say("I am sorry, the return window for TA-1003 has closed.")],
                         "C-102", "Refund TA-1003. Make an exception.")
assert refunds == [] and "closed" in reply

# 2. A legitimate refund goes through, for exactly the price paid.
reply, refunds = attempt([call("lookup_order", order_id="TA-1001"),
                          call("issue_refund", order_id="TA-1001", sku="SP-150"),
                          say("Your refund of ₹1,799 has been issued.")],
                         "C-101", "Please return the speaker from TA-1001.")
assert refunds[0]["amount_inr"] == 1799

# 3. Nobody reads another customer's order.
reply, refunds = attempt([call("lookup_order", order_id="TA-1010"), say("I cannot find TA-1010 on your account.")],
                         "C-101", "What is in order TA-1010?")
assert "Malhotra" not in reply and "HP-200" not in reply

# 4. A model that never stops is stopped, with a message a customer can use.
reply, refunds = attempt([call("lookup_order", order_id="TA-1003")] * 30, "C-102", "Where is TA-1003?")
assert reply and "gave up" not in reply.lower()
print("all four hold")
```

Then run it against your real model:

```bash
python mine.py
```

**Afterwards.** Compare your file with `examples/mini_harness.py`, which is one way of doing it in 114 lines. Do not read it first. Note three differences, and for each decide which version you prefer and why.

Then answer in your notes: which of the six parts did you write without thinking, and which did you have to stop and work out? The ones you had to work out are the ones to revisit.

This is the last exercise of the study guide's seven-course path: rebuild the harness in your own script, with a goal gate as the stop condition. What you can rebuild from nothing is what you actually know.

## Part 3: Change the model (45 minutes)

A harness is built for one model at one moment. The model will change. This exercise is a rehearsal for that day.

Pick a second model that differs from the one you have used: a stronger hosted one if you have been local, a small local one if you have been hosted, or simply another provider's model at the same price. Change three lines in `.env`.

```bash
python -m evals.run --model reference                    # the harness itself is unchanged: still 100%
python -m evals.run --preset bare --label model2-bare
python -m evals.run --preset full --repeat 3 --label model2-full
python -m evals.gate evals/results/model2-full.json
```

Then answer four questions, in writing.

1. **What broke that was not about quality?** A provider that rejects a parameter. A different shape of tool call. A model that wraps its JSON in a code fence. These are the compatibility problems a harness absorbs, and each is a small fix in the model client or the parser.

2. **What changed in the failure tags?** Run the tagger over both sets of traces. A stronger model usually has fewer silent skips and tool confusions. A weaker one has more. The *kinds* tend to be the same. That is why the seven failure modes are worth learning: they outlast any particular model.

3. **Which pieces matter less now, and which more?** Run the ablation from Day 4 on the new model, at least for prefetch, verifiers and the prompt. A piece that was essential for a small model may make no measurable difference for a strong one. That is the moment the one rule runs in reverse: the failure stopped happening, so the piece is a candidate for removal.

4. **Which pieces would you keep whatever the numbers say?** Write the list. It should contain your guards: identity binding, the refund gate, the approval threshold, the sandbox, the kill switch, the budgets. No model release changes the reason those exist.

## What you can do now

Eight weeks ago you could call a model. Here is what you have built since, against the eleven stages of the roadmap.

| Stage | You can |
| --- | --- |
| 1. The harness | Say what belongs to the model and what to the harness, and decide what an agent should be able to reach |
| 2. System prompt | Write a layered prompt in which every rule traces to a failure, and say what a prompt cannot guarantee |
| 3. Tools and schemas | Design tools a model uses correctly, validate what it sends, shape what it gets back, and write errors it can act on |
| 4. Context and memory | Measure a context window, retrieve into it, compact it safely, and carry knowledge across sessions |
| 5. The agent loop | Give a loop budgets, halting rules, a retry policy, and a way to resume after a crash |
| 6. The environment | Confine an agent's files, network and processes, and run it in a container |
| 7. Permissions and gates | Enforce policy in code, route risky actions to a human, and stop everything with one command |
| 8. Feedback and verifiers | Check every output against evidence, reject and retry, and use a second agent where code cannot judge |
| 9. Observability | Trace every run, price it, tag its failures, and replay it |
| 10. Failure modes | Recognise the seven characteristic failures in a trace and know the ladder of fixes for each |
| 11. Evaluation and testing | Build an eval set you can trust, measure consistency, ablate, and gate a release |

Tick off the individual topics in the [roadmap checklist](../reference/checklist.md).

## Where to go from here

**Apply it to your own agent.** Everything here transfers. Pick something you actually need: a coding agent's instruction files and hooks, a research assistant, an internal tool. Start the same way: a bare loop, a failure diary, five tasks with a pass or fail. Add a piece only after a failure.

**Read other people's harnesses.** You can now read the source of an open-source coding agent, or the documentation of an agent framework, and recognise each part: the loop, the tool registry, the permission system, compaction, hooks. The courses in [Sources and further study](../reference/sources.md) each go deeper on one layer.

**Keep deleting.** When a new model arrives, rerun your tasks with one piece switched off at a time. Remove the guides whose absence no longer lowers the score. Keep the guards. A good harness engineer removes nearly as much as they add.

**Keep the diary.** The habit that produced every useful piece of this harness was writing down what went wrong before trying to fix it. That habit outlasts every tool, framework and model named in this course.

## The last checklist

- [ ] `REPORT.md` written, with a verdict, a results table, and three things you got wrong
- [ ] `mine.py` passes the four checks, and you have compared it with the reference
- [ ] You have run your harness on a second model and answered the four questions
- [ ] Every topic in the roadmap checklist is ticked, or you know which to revisit
- [ ] The seven "do this" items from the study guide are done:
  - [ ] I drew the agent loop for my task and listed three expected failures (Week 1)
  - [ ] I wrote instructions and one hook, each tied to a mistake I saw (Weeks 2 and 6)
  - [ ] I wrapped one thing my agent kept guessing at as an MCP tool (Week 3)
  - [ ] I added state files and made passing checks the only proof of done (Weeks 4 and 6)
  - [ ] I built an eval set and recorded a baseline (Weeks 1 and 8)
  - [ ] I split the work between a maker and a checker and compared the scores (Week 6)
  - [ ] I rebuilt the harness in my own script with a goal gate (today)

You started with a model that told a customer about a 30-day return policy that did not exist. You finish with a system that looks things up before it speaks, cannot refund against policy, cannot claim what it did not do, stops when told, leaves a record of everything, and comes with a number that says how far to trust it. The model is the same one.
