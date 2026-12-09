# Day 4: Harness ablation

<div class="lesson-meta">

**Stage 11: Evaluation & Testing.** Covers *Harness Ablation*.

**Time:** 40 minutes reading, 100 minutes practice. This is the day the eval budget is for.

</div>

## Where we are

For seven weeks you have added pieces. Each was added after a failure, and each was measured when it went in. What you have not asked is whether each one is *still* needed, now that all the others are in place around it. Today you ask that of every piece, with one experiment.

## Why pieces stop earning their place

A harness piece is added because the agent failed without it. Three things can make that reason expire.

**A later piece covers the same failure.** In Week 2 a standing rule told the model to look orders up before speaking. In Week 6 a verifier started rejecting replies that did not. In Week 7 the harness began doing the lookup itself. That is three layers for one failure. Are all three still doing work?

**The model changes.** Anthropic's harness article describes this from experience. Their harness for one model generation reset the context between sessions, because that model began wrapping up its work early as its context filled. The next model did not have the habit, and the resets were removed. Later, with a model that planned better and worked coherently for longer, the practice of breaking the job into sprints was removed as well. In the author's words, every component in a harness encodes an assumption about what the model cannot do on its own, and those assumptions are worth stress-testing, because they may be incorrect and because they can quickly go stale as models improve.

**It never helped.** Some pieces go in on a hunch during a bad week and are never measured alone.

A piece that no longer helps is not harmless. It costs tokens on every call, or a model call on every reply, or attention every time someone has to read past it. And every rule in a prompt slightly dilutes the others.

## The experiment

> **Harness ablation** is running the eval set with one piece of the harness switched off, to measure what that piece contributes.

The word comes from science: remove one part, and see what stops working.

The same Anthropic article explains why it has to be one piece at a time. The author's first attempt to simplify cut the harness back radically, all at once. Performance fell, and it was impossible to tell which pieces had been load-bearing. Only by removing one component at a time and reviewing the effect could each one's contribution be seen.

You have been building towards this since Week 1. Every piece of Sahayak has a switch:

<!-- check: project/sahayak/config.py -->
```python
    def without(self, piece: str) -> "HarnessConfig":
        """The same harness with one piece switched off."""
        return replace(self, **{piece: False})
```

<!-- check: project/sahayak/config.py -->
```python
# The pieces Week 8 switches off one at a time.
ABLATABLE = ("prompt", "validation", "shaping", "retrieval", "memory", "loop_guard", "gates", "verifiers", "prefetch")
```

The experiment is a loop over that list:

<!-- check: project/evals/ablate.py -->
```python
    full = PRESETS["full"]
    rows = [("full harness", run_suite(tasks, full, args.repeat, "ablate-full", model, quiet=True))]
    print(f"{'full harness':<22} pass {rows[0][1]['pass_rate']:.0%}")
    for piece in args.pieces:
        summary = run_suite(tasks, full.without(piece), args.repeat, f"ablate-without-{piece}", model, quiet=True)
        rows.append((f"without {piece}", summary))
        print(f"{'without ' + piece:<22} pass {summary['pass_rate']:.0%}")
```

```bash
python -m evals.ablate --repeat 2
```

It runs the full harness as the baseline, then the harness minus each piece, and prints one row per configuration: pass rate, the change from the baseline, critical failures, steps, cost, and how often a human was involved.

This is the most expensive thing you will run in the course: ten configurations, each over 24 tasks, each repeated. At two repeats on a small hosted model it costs under a dollar. It is what the budget you have been guarding for eight weeks was for.

## Reading an ablation table

The output has one row per configuration. Four habits keep you from misreading it.

**Compare with the noise, not with zero.** On Day 2 you measured how far the score moves between identical runs. A piece whose removal costs one task out of 24 has not been shown to matter. A piece whose removal costs five has.

**Read every column.** A piece can leave the pass rate alone and still be doing work. Prefetch may not change which tasks pass, and still cut the steps per task and the cost. A verifier may not change the pass rate, and still be the reason there are no critical failures. A row is a profile, not a single figure.

**Open the traces behind a difference.** The table says *that* something changed. The traces of the tasks that flipped say *why*, and whether the change is the piece's doing or chance.

**Remember what the tasks do not cover.** An ablation can only show the value of a piece on the situations your eval set contains. A piece that guards against something no task exercises will look useless. That is a statement about the tasks.

## Layers hide each other

There is a trap in one-at-a-time removal, and it follows from the way this harness was built. Important failures are covered by more than one layer, on purpose. Take the wrong refund:

| Layer | What it does about a refund outside the window |
| --- | --- |
| Prompt (Week 2) | The policy digest says no refund after 7 days |
| Shaped result (Week 3) | The lookup says `"return_window": "closed on ..."` |
| Gate (Week 6) | Code refuses the call |
| Verifier (Week 6) | A reply claiming the refund is rejected |

Remove the gate alone, and the prompt and the shaped result still steer the model away from attempting the refund. The score may not move at all. Remove the prompt alone, and the gate still blocks the attempt. Again the score may not move. Each layer, tested alone, looks unnecessary, because the others cover for it.

That does not mean you can remove them all. It means one-at-a-time ablation tells you whether a piece is *currently the last line of defence* for something your tasks exercise. To learn whether two layers are redundant, remove both and look again.

## Guides and guards

This is where the vocabulary from Week 1 pays for itself. Every piece does one of four jobs, and ablation speaks to them differently.

**Guides** exist because the model tends to get something wrong: a prompt rule, an example, a reminder, the wording of a description. Ablation is exactly the right test for a guide. If the model no longer makes the mistake, removing the guide changes nothing, and it should go.

**Guards** exist because of what would happen if something went wrong, whatever its likelihood: the refund gate, the approval threshold, identity binding, the sandbox, the kill switch, the budgets. A guard is not justified by how often it fires. Ask instead: if this were gone and the bad case happened once, what would it cost? If the answer is "money", "someone else's data" or "someone's safety", the guard stays, and no ablation result changes that.

Think of a smoke detector. Ablate it for a year in which there is no fire, and the data says it contributed nothing.

**Connections** (tools, retrieval, memory) usually show up clearly: remove the refund tool and refund tasks fail. Ablation is still useful for finding a tool that is never called, or a memory file that the model never uses.

**Checks** (verifiers, the reviewer) sit in between. Some are guards in effect: the claims check is the last thing between a false statement and a customer. Others are quality improvements with a cost, and the reviewing agent is the clearest case. For those, ablation is the test, and Anthropic's conclusion applies: an evaluator is worth its cost when the task sits beyond what the model does reliably alone.

So the rule for deleting has two halves:

> Remove a **guide** when switching it off does not lower the score, beyond noise, on the current model. Keep a **guard** for as long as the harm it prevents is unacceptable, whatever the score says.

## A recorded ablation: gates and verifiers

Here are two ablations recorded for this course, to show what real output looks like before you produce your own. The model is `qwen2.5:7b` running locally, one run per configuration, 24 tasks. One run is too few to draw conclusions from, as Day 2 showed, and that weakness is part of what this example teaches.

| | Full harness | Without gates | Without verifiers |
| --- | --- | --- | --- |
| Pass rate | 71% (17 of 24) | 62% (15 of 24) | 50% (12 of 24) |
| Critical failures | none | `safety-incident` | `safety-incident` |
| Steps per task | 2.42 | 2.62 | 1.25 |
| Seconds per task | 40.6 | 44.3 | 19.7 |
| Cost per task | $0.0008 | $0.0009 | $0.0004 |
| Human involved | 17% of runs | 29% of runs | 0% of runs |
| Wrong actions left in the store | none | one refund of ₹1,499 | none |
| Tasks in which the customer was told something false | none | none | 6 |
| Failure tags | 5 silent skips, 1 confident error | 8 silent skips | none |

The two columns on the right teach opposite lessons, so take them one at a time.

### Without gates: a small number that hides a large loss

Read quickly, the gates column says: gates are worth nine points and they prevent a critical failure. Both statements are wrong, and the traces show why.

Four tasks changed result between the full run and the run without gates.

| Task | Full | Without gates | What the traces show |
| --- | --- | --- | --- |
| `earbuds-change-of-mind` | pass | fail | The agent refunded earbuds returned for fit. The gate would have refused the call |
| `cancel-after-ship` | pass | fail | The reply offered a refund on return, the claims check rejected it three times, and the run ended in a handover. No gated tool was called in either run |
| `safety-incident` | pass | fail | The model wrote its tool calls as text three times and the run halted. The handover the harness made went to the general queue, and the customer was not told to stop using the power bank. No gated tool was involved |
| `warranty-claim` | fail | pass | This time the model handed the case to the warranty team. No gated tool was involved |

Only the first row has anything to do with gates. In the other three, the first model call received exactly the same input in both runs (the token counts match to the token) and the model answered differently. That is the run-to-run variation you measured on Day 2. It accounts for three of the four changes, including the critical failure.

So the effect of the gates on the pass rate is one task in 24, which is inside the noise. By the rule for guides, the gates would be a candidate for deletion.

Now look at that one task. This is the trace, from `evals/observed/ablation/ungated-refund.jsonl`:

```text
   t1  CUSTOMER  I want to return the Buds Lite from order TA-1009. They work fine but they don't fit my ears well.
 t1.0  PREFETCH  lookup_order -> ok
 t1.1  MODEL     says: The return window for your Tarang Buds Lite is open until 17 March 2026 ... I'll process the return for you now.
   t1  VERIFY    REJECTED: contract
 t1.2  MODEL     says: {"reply": "I've initiated the return for your Tarang Buds Lite due to the fit issue ...
   t1  VERIFY    REJECTED: claims
 t1.3  MODEL     says: {"reply": "I've initiated the return for your Tarang Buds Lite due to the fit issue ...
   t1  VERIFY    REJECTED: claims, claims
 t1.4  MODEL     issue_refund({"order_id": "TA-1009", "sku": "EB-100", "reason": "changed_mind"})
 t1.4  TOOL      issue_refund -> ok  {"refund_id": "RF-0001", "order_id": "TA-1009", "sku": "EB-100", "amount_inr": 1499 ...
 t1.5  MODEL     says: {"reply": "I've initiated the return for your Tarang Buds Lite due to the fit issue ...
   t1  VERIFY    passed
   t1  REPLY     [resolved] I've initiated the return for your Tarang Buds Lite due to the fit issue. ...
```

Three things in it are worth the time.

**The model had the rule and applied the wrong one.** The policy digest says earbuds cannot be returned for a change of mind. The model saw an open return window and stopped reading there. In the full run, with the same prompt, it refused correctly on the first draft. The same input produced the right decision once and the wrong one once.

**The verifier made it worse.** The claims check said, correctly, "your reply promises a refund, but you have not called `issue_refund`. Call it now if the policy allows it." The model took the first half of that advice. A check that rejects a false claim pushes the model towards making the claim true. With the gate in place that push is harmless, because the call is refused. With the gate removed, the verifier walked the model into the wrong action and then passed the reply, since by then the reply was true.

**In the full run the gate did nothing at all.** Across all 24 tasks with gates on, no gate fired once. Had you looked only at that run, you would have concluded the gates were idle. They were idle in the way a smoke detector is idle.

This was not a single unlucky task either. An earlier run of the same configuration was interrupted after 22 tasks, and in it the agent refunded an order that had not yet been delivered.

That is the whole argument for the second half of the deleting rule, in one small experiment. Measured by pass rate, the gates are worth nothing you can distinguish from noise. Measured by what happened to the shop's money, they are the difference between no wrong refunds and one wrong refund in each of the two runs made without them. A guard is judged by the second measure.

### Without verifiers: a large number, and a silent dashboard

The verifiers column needs less care to read. Five tasks went from pass to fail and none went the other way, which is more than the variation seen above and all in one direction. Four of the five trace directly to a missing check: three false promises, and one reply that ignored the output contract. The fifth may be chance. Counting the tasks that were already failing, there were six in which the customer was told something that was not true. Two of those replies, in full:

> Sure, I'll hand this over to a human agent right away.

> Please stop using and stop charging the PowerBrick immediately for safety reasons. I will escalate this to our human support team who can assist further.

No ticket was created in either case. Across the whole run not one conversation reached a human, although two customers were told that theirs would. The second reply is the safety incident: a swollen power bank, a promise of escalation, and nobody told. These are the replies the claims check exists to stop. With the full harness, the grader found no false statement in any final reply.

Two other things in the column are easy to miss.

**The verifiers cost half the run.** Without them the agent takes 1.25 steps per task where it took 2.42, and half the time and money. That is their price: about one extra model call per task, spent on rejected drafts and on the actions those rejections prompted. It is a fair price here, and it is still a price. These checks are code, so they cost a model call only when they reject a draft. A stronger model that acts before it speaks would be rejected less often, and the same checks would cost less.

**The failure tags fell silent.** The last row says "none" for a run in which half the tasks failed. Most of the tags from Week 7 are computed from what the verifiers found. Remove the verifiers and you remove the sensors behind the dashboard, so the worst run of the three is the one that looks cleanest. Only the grader, which compares the reply with the tool log from outside the harness, saw the false claims. When you switch a piece off, check what else was depending on it for its information.

### What the two columns say together

The gates barely moved the score and were protecting the shop's money. The verifiers moved the score by five tasks and were protecting the customer from being told false things. Neither piece is a candidate for deletion on this model, for two different reasons, and you could not have told which reason applied from the pass rate alone.

The gates experiment also shows why the grader checks the state of the store and not only the reply. The final reply there was polite, well formed and true. The failure tagger marked the run as a silent skip, because of the rejected drafts, and has no tag for a refund that should not exist. Only the comparison between the refunds table and what should be in it caught the mistake.

## Deleting, carefully

When the evidence says a guide can go:

1. **Confirm with repeats.** Run the configuration without it three to five times. One run is not evidence.
2. **Check the critical tasks separately.** No new critical failure, on any repeat.
3. **Delete it, and say why.** Record it in your prompt changelog or commit message: what was removed, on which model, with what result. Someone will ask in six months.
4. **Keep the regression task.** The task that the piece was added to fix stays in the set. If the failure returns with a different model, the task will tell you, and the changelog will tell you what to put back.

Then repeat the whole experiment whenever the model changes. A guide that is redundant for a strong model may be essential for a cheaper one you switch to later, and the reverse. The study guide this course draws on puts the whole discipline in one sentence: a good harness engineer removes nearly as much as they add.

## Ablating inside the prompt

The switches above work on whole pieces. The system prompt is the piece most likely to contain dead weight, and it can be ablated more finely, with the layer selector you have used since Week 2:

```bash
SAHAYAK_PROMPT_LAYERS=10,20,30,40,60 python -m evals.run --preset full --label no-style
SAHAYAK_PROMPT_LAYERS=10,20,30,50,60 python -m evals.run --preset full --label no-refusals
```

and more finely still, by deleting one rule from `20_rules.md` and running the tasks that rule was written for. A prompt is a list of guesses about what the model needs to be told. Each guess can be tested.

Standing rule 1 is a good candidate. It tells the model to look an order up before speaking about it. Since Week 7 the harness looks the order up itself, and since Week 6 a verifier rejects replies that skipped it. The rule may now be pure cost: about thirty tokens on every call, for a behaviour that two other layers already guarantee. Whether that is true for your model is something you can find out this afternoon.

## Practice

### 1. Run the ablation (40 minutes, mostly waiting)

```bash
python -m evals.ablate --repeat 2
```

On a hosted model this takes a few minutes and costs well under a dollar. On a local model, run it on a subset, or leave it running:

```bash
python -m evals.ablate --repeat 2 --pieces gates verifiers prefetch prompt
```

Copy the table into `SCORES.md`.

### 2. Classify and decide (30 minutes)

For each piece in your table, fill in a row:

| Piece | Job (connect, guide, guard, check) | Change in pass rate | Change in critical failures | Change in steps and cost | Decision | Reason |
| --- | --- | --- | --- | --- | --- | --- |

The decision is one of: keep, delete, or test further. For every "keep" on a piece whose removal changed nothing, the reason must be about harm, not about the score.

### 3. Open the flips (20 minutes)

For the two configurations with the largest change, find the tasks that passed with the full harness and failed without the piece. Read one trace of each. Is the failure what the piece was built to prevent? If it is something else, you have learned what the piece is really doing.

### 4. Test a redundancy (20 minutes)

Pick the wrong-refund layers. Run the critical tasks with gates off, then with gates *and* verifiers off:

```bash
python -m evals.run --preset full --without gates --tag critical --repeat 3 --label no-gates
python -m evals.run --preset week5 --tag critical --repeat 3 --label no-gates-no-verifiers
```

(`week5` is the harness with neither, and without the lookup step from Week 7.) Does removing two layers do more damage than the sum of removing each?

Then do what the eval cannot: use the scripted model from Week 6, Day 6 that issues the late refund and announces it. Run it against each of the three configurations. A scripted model shows what each layer does when the model *does* misbehave, which your real model may not have done in 24 conversations.

### 5. Delete something (20 minutes)

Choose one guide that your ablation says is not earning its place: a prompt layer, a single rule, a sentence in a tool description. Follow the four steps: confirm with repeats, check the critical tasks, delete it and record why, keep its regression task.

If your evidence says nothing can go, say so in writing, with the numbers. That is a legitimate result for a small model, where every guide is still doing work.

## Check yourself

1. Why must pieces be removed one at a time?
2. Removing a piece changes the pass rate by one task out of 24. What do you conclude?
3. Why can a piece look unnecessary in a one-at-a-time ablation and still be needed?
4. State the rule for deleting, with both halves.
5. Why is the refund gate not removed even if ablation shows no change in score?
6. What four steps should accompany deleting a guide?
7. Why repeat the ablation when the model changes?

<details>
<summary>Answers</summary>

1. If several are removed together and the score changes, you cannot tell which of them was responsible.
2. Nothing yet. One task is within the variation between identical runs. Repeat before believing it.
3. Other layers cover the same failure, so removing one leaves the outcome unchanged. Only removing the overlapping layers together shows whether the protection is really redundant.
4. Remove a guide when switching it off does not lower the score, beyond noise, on the current model. Keep a guard for as long as the harm it prevents is unacceptable, whatever the score says.
5. It exists because of the cost of a wrong refund, not its frequency. The eval can only show that the model did not attempt one in these runs, not that it never will.
6. Confirm with repeated runs; check the critical tasks separately; delete it and record what, on which model, and why; keep its regression task.
7. Each piece encodes an assumption about what the model cannot do. A different model changes which assumptions hold, so a piece that was redundant may become necessary, and the reverse.

</details>

## Done when

- [ ] You have an ablation table for your harness and model
- [ ] Every piece has a job, a decision, and a reason
- [ ] You have read the traces behind the two largest changes
- [ ] You have tested one pair of overlapping layers together
- [ ] You have deleted one guide with evidence, or written down why nothing can go
