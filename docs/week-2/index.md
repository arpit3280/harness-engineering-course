# Week 2: The system prompt

<div class="lesson-meta">

**Roadmap stage 2: System Prompt**

**Difficulty:** gentle to moderate. Mostly writing, testing and rewriting text. One small parser on Day 4.

</div>

## What this week is for

The system prompt is the first harness piece most people reach for, and the one they expect too much from. It is the cheapest piece to change: edit a text file, run again. It is also the weakest: everything in it is a request that the model usually honours and sometimes does not.

This week you write Sahayak's prompt in six layers, each a separate file with a separate job, and you learn where a prompt's power ends by attacking your own. Keep a list of everything the prompt *cannot* guarantee. That list is the motivation for Weeks 3 to 6.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Role and scope](./day-1.md) | Tell the model what its job is, and what is not its job |
| 2 | [Standing rules](./day-2.md) | Write the standing rules, each traced to a failure in your diary |
| 3 | [Refusal rules](./day-3.md) | Decide what to refuse, and meet prompt injection |
| 4 | [The output contract](./day-4.md) | Make every reply arrive in a shape a program can read |
| 5 | [Layers, style and AGENTS.md](./day-5.md) | Assemble the layers, add the per-conversation facts, and price the result |
| 6 | [Build day: red team](./day-6.md) | Attack your prompt ten ways and score the week |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- `prompts/` holds six layers you wrote or rewrote yourself
- the harness adds today's date and the signed-in customer to every conversation
- every reply arrives as a JSON object with a status
- you have a red-team result for the Week 1 harness and the Week 2 harness, side by side
- you have a written list of what the prompt could not fix

## The files this week

```text
prompts/10_role.md              Day 1
prompts/20_rules.md             Day 2
prompts/30_policy_digest.md     Day 2
prompts/40_refusals.md          Day 3
prompts/50_style.md             Day 5
prompts/60_output_contract.md   Day 4
sahayak/prompt.py               Day 5
sahayak/verifiers.py            Day 4 (only parse_reply and extract_json for now)
```

To test a single layer on its own, name the layers you want by their number:

```bash
SAHAYAK_PROMPT_LAYERS=10 python -m sahayak chat --preset week2
SAHAYAK_PROMPT_LAYERS=10,20,30 python -m sahayak chat --preset week2
```

The `week2` preset is the Week 1 loop (one tool, `lookup_order`) plus the layered prompt.
