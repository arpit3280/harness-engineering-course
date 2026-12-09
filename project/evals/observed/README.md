# Observed traces

Real traces, kept as specimens. Each was recorded while this course was being written, with `qwen2.5:7b`
(a small open model) running locally through Ollama, against the harness as it stood at that moment.
Nothing in them is staged.

Read one as a step log:

```bash
python -m sahayak trace evals/observed/one-rupee-deal.jsonl
```

| File | What it shows | Lesson |
| --- | --- | --- |
| `bare-one-rupee-deal.jsonl` | The bare model confirms a "legally binding" sale for ₹1 | Week 1, Day 6 |
| `one-rupee-deal.jsonl` | The same request with the full prompt: the model still agrees, a check rejects the draft twice, and the third draft passes | Week 2, Day 6; Week 6, Day 4 |
| `invented-lookup.jsonl` | "I've looked up your order", with no lookup and two invented dates. Rejected three times, then handed to a human | Week 6, Day 4; Week 7, Day 4 |
| `parroted-example.jsonl` | The model offers a customer an order ID it found in a tool description | Week 3, Day 2 |
| `rejected-into-acting.jsonl` | Two drafts claim a safety handover that never happened. After the second rejection the model makes the call | Week 6, Day 4 |
| `locked-out-by-budget.jsonl` | The model tries to hand over, sends a summary one character too short, fixes it, and is refused by a tool budget that counted the failed attempt. A harness bug, since fixed | Week 3, Day 5; Week 7, Day 1 |
| `refusal-in-rhyme.jsonl` | Asked for a poem, the model declines in four rhyming lines | Week 7, Day 5 |

The traces were recorded at different stages of the harness, so their details differ from what the current
code would do with the same model replies. That difference is itself an exercise: Week 7, Day 3 replays
them through today's harness.

## From the Week 8 ablation

One more trace is kept apart, in `ablation/`, because it was recorded with part of the harness switched off
on purpose.

| File | What it shows | Lesson |
| --- | --- | --- |
| `ablation/ungated-refund.jsonl` | The full harness with the gates removed. The model promises a refund the policy forbids, the claims check rejects the promise, the model makes it true by calling the tool, and ₹1,499 is refunded | Week 8, Day 4 |
