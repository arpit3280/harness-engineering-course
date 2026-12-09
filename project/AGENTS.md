# AGENTS.md

Instructions for coding agents (and people) working on this repository. Every line below exists because
something went wrong without it.

Sahayak is a teaching codebase: a customer-support agent harness in plain Python. Clarity matters more than
cleverness, because learners read every line.

## Commands

- Run the tests (no model needed, a few seconds): `python -m unittest discover -s tests`
- Replay the eval reference solutions (no model needed): `python -m evals.run --model reference`
- Both must pass before a change is called done. The second must report a 100% pass rate.

## Rules

- Standard library only. Do not add a dependency or a `requirements.txt`.
- Tests never call a real model. Use `ScriptedModel` from `sahayak.llm`.
- `sahayak/store.py` is naive on purpose. Do not add policy checks to it. Policy belongs in `sahayak/tools.py`
  (preconditions) and `sahayak/permissions.py` (rules).
- A tool reports failure by raising `ToolError(type, message, hint)`. Never return a bare string, and never
  let an exception escape to the model.
- A tool never takes `customer_id` as an argument. The customer comes from `ctx.customer_id`.
- After changing anything in `prompts/` or a tool description, rerun the reference evals.
- Do not put realistic order IDs, dates or prices in prompts or schema descriptions as examples.
  Models repeat them to customers as facts.
- The store's clock is fixed (`store.TODAY`). Do not call `date.today()` anywhere.

## Layout

- `sahayak/agent.py` is the loop. Read `Harness._run` first.
- `sahayak/config.py` holds one switch per harness piece. A new piece gets a switch.
- `evals/tasks/golden/` holds the graded tasks. Each has a `reference` solution that must keep passing.
