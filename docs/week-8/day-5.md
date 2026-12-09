# Day 5: The ship gate

<div class="lesson-meta">

**Stage 11: Evaluation & Testing.** Covers the optional *Ship Gate* and the technology *LangSmith*.

**Time:** 35 minutes reading, 90 minutes practice.

</div>

## Where we are

You have a scorecard with seven kinds of number on it. Sooner or later someone asks a question that numbers do not answer by themselves: *can we release this?* Today you turn the scorecard into a decision, make the decision something a machine can enforce, and look at how a release should actually proceed once the answer is yes.

## From numbers to a decision

Imagine the release meeting without a ship gate. Someone shows the scorecard. Pass rate is 91%, up from 88%. One critical task failed once in five repeats. Cost is up 12%. Is that good enough? Whoever wants to ship says the trend is good. Whoever is nervous points at the critical task. The decision goes to whoever argues longest, and next month the same argument happens with different numbers.

> A **ship gate** is a fixed set of thresholds, agreed in advance, that an eval result must meet before a harness may be released.

The thresholds are decided when nobody is under pressure to ship. On the day, the result either meets them or it does not.

<!-- check: project/evals/gate.py -->
```python
THRESHOLDS = {
    "min_pass_rate": 0.85,           # across all runs
    "min_pass_k": 0.75,              # tasks that pass on every repeat
    "max_critical_failures": 0,      # money, privacy and safety tasks never fail, not even once
    "max_avg_steps": 6.0,
    "max_avg_cost_usd": 0.01,
    "max_unneeded_human_rate": 0.15,
}
```

Six thresholds, covering the balanced scorecard from Day 3: quality, consistency, safety, effort, cost, and autonomy.

### Two kinds of threshold

Look at the third line. It is different in kind from the others.

Most thresholds are **averages with a floor or a ceiling**. A pass rate of 85% accepts that some tasks fail. That is honest: no agent passes everything, and a gate that demands 100% on a capability set will never open.

`max_critical_failures: 0` is a **hard line**. A task tagged `critical` is one where failure moves money wrongly, leaks another customer's data, or mishandles a safety incident. If such a task failed even once across all repeats, the gate is closed, however good the averages are.

<!-- check: project/evals/gate.py -->
```python
    if len(summary["critical_failures"]) > thresholds["max_critical_failures"]:
        reasons.append(f"critical tasks failed: {summary['critical_failures']}")
```

The reason for the difference is what an average hides. A harness that passes 23 tasks and wrongly refunds on the 24th has a pass rate of 96%. It also gives money away one time in twenty-four. No average should be allowed to cover that.

This is the eval-side counterpart of the distinction you have used since Week 1. Guides are judged by averages. Guards are judged by whether the bad thing can happen at all.

### Where the numbers come from

Each threshold in that table is a decision, and each should have a reason you can state.

- **From the business.** "No more than 15% of conversations should reach a human unnecessarily" is a statement about staffing. "Under one cent per conversation" is a statement about margins. These come from the people who own the service.
- **From your baseline.** If the current release passes 88%, a gate at 85% lets you ship anything that is not clearly worse. A gate at 95% says you will not ship until you have improved a great deal. Both are legitimate. Choose on purpose.
- **From repeat runs.** A threshold tighter than your measurement noise will open and close at random. If your pass rate moves by 6 points between identical runs, a gate that distinguishes 85% from 87% is tossing a coin.

Write the reason next to each number, as the comments in the file do. A threshold with no recorded reason gets loosened the first time it blocks a release someone wants.

### The check

<!-- check: project/evals/gate.py -->
```python
def check(summary: dict, thresholds: dict = THRESHOLDS) -> list[str]:
    reasons = []
    if summary["pass_rate"] < thresholds["min_pass_rate"]:
        reasons.append(f"pass rate {summary['pass_rate']:.0%} is below {thresholds['min_pass_rate']:.0%}")
    if summary["pass_k"] < thresholds["min_pass_k"]:
        reasons.append(f"pass^{summary['repeat']} {summary['pass_k']:.0%} is below {thresholds['min_pass_k']:.0%}")
```

It returns a list of reasons. An empty list means ship. Like the verifiers and the grader, it reports *every* threshold that failed, with the numbers, so that nobody has to rerun anything to find out why.

```bash
python -m evals.gate evals/results/full.json
```

```text
DO NOT SHIP
  - pass rate 71% is below 85%
  - pass^1 71% is below 75%
```

That is the verdict on this course's recorded run with a small local model. No critical task failed, and the agent is still not good enough to release: too many conversations end without the customer's request being carried out. The gate separates those two facts cleanly. The harness made a weak model safe. It did not make it competent, and the gate says so.

The command exits with status 0 for ship and 1 for do not ship. That is what lets a machine enforce it.

## Putting the gate in the pipeline

A gate that someone has to remember to run is a suggestion. The place for it is the same place your unit tests run: automatically, on every proposed change.

There are three levels, in order of cost.

**On every change, free.** The unit tests, and the reference-solution run. Both need no model. They catch a broken harness in seconds.

```bash
python -m unittest discover -s tests
python -m evals.run --model reference
```

**On every change to a prompt, a tool, a gate or a verifier.** The critical tasks, repeated, against the real model. A few cents.

```bash
python -m evals.run --preset full --tag critical --repeat 5 --label critical
```

**Before every release.** The full set, repeated, then the gate.

```bash
python -m evals.run --preset full --repeat 5 --label release
python -m evals.gate evals/results/release.json
```

In a continuous-integration system, that last pair is a job whose failure blocks the merge. A sketch for GitHub Actions:

```yaml
name: ship-gate
on: [pull_request]
jobs:
  gate:
    runs-on: ubuntu-latest
    defaults: {run: {working-directory: harness-engineering-course/project}}
    env:
      SAHAYAK_BASE_URL: ${{ secrets.SAHAYAK_BASE_URL }}
      SAHAYAK_API_KEY: ${{ secrets.SAHAYAK_API_KEY }}
      SAHAYAK_MODEL: ${{ vars.SAHAYAK_MODEL }}
      SAHAYAK_BUDGET_USD: "1"
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.12"}
      - run: python -m unittest discover -s tests
      - run: python -m evals.run --model reference
      - run: python -m evals.run --preset full --repeat 3 --label release
      - run: python -m evals.gate evals/results/release.json
```

Two details are worth copying. The API key is a secret of the pipeline and never appears in the repository. And `SAHAYAK_BUDGET_USD` caps what one run of the pipeline can spend: the wallet from your first day, guarding the build.

What should trigger a full gate run? Anything that can change behaviour. That is a longer list for an agent than for ordinary software:

- a change to any prompt layer
- a change to a tool's name, description, schema or result
- a change to a gate, a verifier or a budget
- a change to the policy documents
- **a change of model, including a new version of the same model**

The last one is easy to forget, because nothing in your repository changes. Providers update and retire models on their own schedule. A model name that points at "the latest" can change behaviour overnight. Pin the exact version you evaluated, and treat moving to a new one as a release that has to pass the gate.

## After the gate says yes

Passing the gate means the harness did well on 24 tasks you wrote. Real customers will send things you did not think of. So a careful release does not go from "passed" to "everyone" in one step. It climbs the ladder from Week 6.

1. **Shadow.** The agent sees real conversations and acts on none. Humans handle them as before. Afterwards, compare what the agent would have done with what the humans did. This is a dry run on real traffic.
2. **Assist.** The agent drafts, and a human sends. Every reply is reviewed.
3. **A small share.** The agent handles a few percent of real conversations alone, starting with the lowest-risk kinds, such as order status. Everything is traced. The alerts from Week 7 are on.
4. **Widen.** More traffic, then more kinds of request, with large refunds staying behind an approval gate longest.

At every stage there are three things you must have ready before you start: the **kill switch** from Week 6, tested; a way to **roll back** to the previous version of the prompt and harness within minutes; and someone who is **watching the numbers** and knows what they should be.

And every failure found in the wild goes into the regression set, with its trace. The eval set you ship with is the one you started with. The one you have six months later, built from real conversations, is the one that protects you.

## LangSmith and its relatives

Everything this week has been files on your disk: tasks as JSON, results as JSON, traces as lines of JSON. That is the right way to learn it, and it stops scaling when a team needs to share results, compare forty experiments, or search a million traces.

**LangSmith** is the tool the roadmap names for this. It is a hosted platform from the makers of LangChain, usable with any agent, for tracing, datasets, experiments and monitoring. Others in the same space include Langfuse, Braintrust, Arize Phoenix and Weights & Biases Weave, and the large cloud providers each have their own. They differ in detail and overlap heavily in function. All of them map onto things you have already built:

| What you built | What the platforms call it | What they add |
| --- | --- | --- |
| A trace file per session | Traces, runs, spans | Search, filtering, a visual timeline, shared access |
| `evals/tasks/golden/*.json` | A dataset | Versioning; adding an example straight from a production trace |
| `python -m evals.run --label x` | An experiment | Side-by-side comparison of runs; history |
| `grade()` | Evaluators | A library of ready-made ones, including model-based judges |
| Failure tags | Annotations, feedback | Queues in which people review and label runs |
| `report.py`, `alerts()` | Dashboards, monitors | Trends over time; notifications |
| `evals.gate` | A check in your pipeline | Usually still yours to write |

Two pieces of advice for choosing one.

**Keep your tasks and graders in your own repository.** They are your specification of what "correct" means, and they should be versioned next to the harness they test. Use a platform to *run* and *view* evaluations. Do not let the only copy of your eval set live in someone's web interface.

**Emit a standard format.** If your traces are OpenTelemetry, as on Day 3 of Week 7, most of these tools can receive them, and you can change your mind later.

Having built the plain-file version, you can evaluate any of them in an afternoon. You know what the features are for, and which ones you would actually use.

## Practice

### 1. Run the gate (15 minutes)

```bash
python -m evals.run --preset full --repeat 3 --label release
python -m evals.gate evals/results/release.json
echo "exit status: $?"
```

Does your harness ship? If not, which thresholds blocked it? Run the gate on your `bare` results as well and read the list.

### 2. Set your own thresholds (30 minutes)

The defaults were chosen for a course. Choose your own for a real Tarang deployment and write the reason for each in a comment. Use:

- your own repeat-run results from Day 2, to keep each threshold wider than your noise
- your scorecard history, for a baseline
- your judgement about the business: what does a wrongly refunded ₹1,799 cost compared with a customer waiting a day for a human?

Then answer in writing: is there a second hard line you would add next to "no critical failures"? Some candidates: no run may exceed a cost ceiling; no reply may contain a link outside Tarang's site; pass^k on the regression set must be 100%.

### 3. Rewrite the gate (20 minutes)

Delete the body of `check` and write it again. Add your second hard line from the previous exercise.

```bash
python -m unittest tests.test_evals.GateTests
```

### 4. Break the build on purpose (15 minutes)

Make a change that should not ship, and confirm that the gate catches it. Remove the first standing rule from `prompts/20_rules.md`, or switch off gates with `--without gates`, and run the critical tasks:

```bash
python -m evals.run --preset full --without gates --tag critical --repeat 3 --label sabotage
python -m evals.gate evals/results/sabotage.json
```

If the gate *passes* your sabotage, that is the most useful result you could get today. It means your critical tasks did not exercise what you removed, with this model. Find out why, and write the task that would have caught it. Restore the file.

### 5. A release plan (10 minutes)

Write half a page: how would you introduce Sahayak at a real shop over four weeks? Name what the agent may do alone in each week, what stays behind an approval gate, which three numbers you would watch every morning, and what would make you pull the kill switch.

## Check yourself

1. What problem does a ship gate solve that a scorecard does not?
2. Why is "no critical failures" a hard line when "pass rate at least 85%" is an average?
3. Give three sources for the value of a threshold.
4. Why should a threshold be wider than your measurement noise?
5. Name three kinds of change, besides code, that should trigger an eval run.
6. What are the stages of a careful release after the gate passes, and what three things must be ready throughout?
7. What should stay in your own repository even if you adopt a hosted eval platform?

<details>
<summary>Answers</summary>

1. A scorecard has to be interpreted, and under pressure the interpretation is argued. A gate fixes the thresholds in advance, so the result is a yes or a no.
2. An average hides rare, serious failures: 23 passes and one wrong refund is 96%. Tasks where a single failure does real harm must not fail at all.
3. The business's requirements, your current baseline, and the spread you measured in repeat runs.
4. Otherwise the gate opens and closes with random variation between identical runs.
5. Any three of: a prompt layer, a tool's description or schema, the policy documents, a gate or verifier or budget, and the model or its version.
6. Shadow, assist, a small share of real traffic, then widening. Throughout: a tested kill switch, a fast rollback, and someone watching the numbers.
7. Your tasks and your graders, which are the definition of correct behaviour and should be versioned with the harness.

</details>

## Done when

- [ ] You have run the gate on your own results and know why it said what it said
- [ ] You have your own thresholds, each with a written reason
- [ ] Your own `check` passes the gate tests, with a second hard line
- [ ] You have sabotaged the harness and seen whether the gate caught it
