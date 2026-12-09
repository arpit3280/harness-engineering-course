# Sahayak

A customer-support agent harness for Tarang Audio, a fictional online audio store. It is the companion project for the Harness Engineering course in `../docs/`, and it is built to be read: about 2,600 lines of plain Python, standard library only.

## Quick start

```bash
python3 -m unittest discover -s tests        # 93 tests, no model needed
python3 -m evals.run --model reference       # every task's known-good solution, through the full harness
```

Then choose a model. Copy `.env.example` to `.env` and fill in one block: a hosted OpenAI-compatible endpoint, a free tier, or a local model through Ollama.

```bash
python3 -m sahayak chat --customer C-102                 # talk to the agent as Rohan
python3 -m sahayak chat --preset bare --customer C-102   # the same model with no harness
python3 -m sahayak state                                 # what the agent actually did to the shop
python3 -m sahayak spend                                 # how much of your budget is used
python3 -m evals.run --preset full                       # score the full harness on 24 tasks
```

## Layout

```text
sahayak/
  llm.py            model client (OpenAI-compatible), spend ledger, ScriptedModel for tests
  agent.py          the loop, and everything wired around it. Read Harness._run first
  config.py         one switch per harness piece, and a preset for each week of the course
  prompt.py         system prompt assembled from the layers in prompts/
  registry.py       tool registry and ToolError
  schema.py         a small JSON Schema validator
  tools.py          the ten tools
  retrieval.py      BM25 policy search, optional vector index
  context.py        token estimates and compaction
  memory.py         customer memory files, handoff notes
  retry.py          retry policy for model calls
  failures.py       loop guard and failure tags
  sandbox.py        workspace, network allowlist, sandboxed processes
  permissions.py    allow, deny and ask rules; approval queue; kill switch
  hooks.py          the hook bus
  verifiers.py      checks on a draft reply, and the reviewing agent
  trace.py          tracing, summaries, replay, OpenTelemetry-style spans
  report.py         alerts and a one-file dashboard
  store.py          the shop's database (deliberately naive)
  __main__.py       the command line
prompts/            the system prompt, one file per layer
kb/                 twelve policy documents
diagnostics/        a device-lookup script the agent runs in a sandbox
evals/
  tasks/golden/     24 graded tasks, each with a reference solution
  observed/         seven real traces, kept as specimens
  run.py, grade.py, simuser.py, regrade.py, ablate.py, gate.py
tests/              the specification. No test calls a real model
examples/           small standalone scripts used in the lessons, including a one-file harness
Dockerfile, .devcontainer/
```

## Presets

A preset reproduces the harness as it stood at the end of a week of the course.

| Preset | What is switched on |
| --- | --- |
| `bare` | Nothing: a one-line prompt and no tools |
| `week1` | One tool, `lookup_order` |
| `week2` | The layered system prompt |
| `week3` | All ten tools, argument validation, result shaping |
| `week4` | Policy search, scratchpad, customer memory, compaction |
| `week5` | Budgets, loop guard, retries, checkpoints, graceful halting |
| `week6` | Permission gates and verifiers |
| `week7`, `full` | Looking orders up before the model is asked |

Any single piece can be switched off for an experiment:

```bash
python3 -m evals.run --preset full --without gates
python3 -m evals.ablate
```

## Settings

| Variable | Meaning | Default |
| --- | --- | --- |
| `SAHAYAK_BASE_URL` | OpenAI-compatible endpoint | `http://localhost:11434/v1` |
| `SAHAYAK_API_KEY` | API key | `ollama` |
| `SAHAYAK_MODEL` | Model name | `qwen3:1.7b` |
| `SAHAYAK_PRICE_IN`, `SAHAYAK_PRICE_OUT` | US dollars per million tokens | `0.10`, `0.40` |
| `SAHAYAK_BUDGET_USD` | The harness stops calling the model at this total | `10` |
| `SAHAYAK_TIMEOUT` | Seconds to wait for a model call | `120` |
| `SAHAYAK_TEMPERATURE` | Sent only if set. Some models reject it | unset |
| `SAHAYAK_PROMPT_LAYERS` | Use only the prompt layers with these number prefixes, e.g. `10,20` | all |
| `SAHAYAK_CARRIER_URL` | Courier tracking service for `track_shipment` | unset: scans come from the database |

Run-time files (the shop database, traces, sessions, memory, the spend ledger and the kill-switch file) live in `.sahayak/`, which is ignored by git.

## Tested against

The harness was developed and run against Ollama's OpenAI-compatible endpoint with `qwen2.5:7b`, `qwen3:1.7b` and `llama3.2:3b`. It uses only standard Chat Completions fields. Hosted providers differ in small ways. If a provider rejects a request, see the troubleshooting table in `../docs/start/setup.md`.

The container image in `Dockerfile` was built and run with Docker 29. The optional MCP example needs `pip install "mcp>=2"` and was run with version 2.3.
