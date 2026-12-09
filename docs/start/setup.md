# Setup and budget

Allow 60 to 90 minutes for this page. At the end you will have made your first model call and seen all 93 tests pass.

## 1. Get the code

You need Python 3.10 or newer and git. Nothing else gets installed: the harness uses only Python's standard library.

```bash
git clone <this repository>
cd <repository>/harness-engineering-course/project
python3 --version
python3 -m unittest discover -s tests
```

The last command should end with `OK`. One test is skipped unless you have installed the optional `mcp` package, which you will not need until Week 3. None of the tests calls a model. A small fake, `ScriptedModel`, plays the model's part by replaying replies you give it. You will use it throughout the course to test harness code for free.

All commands in this course are run from inside the `project/` folder.

## 2. Pick a model

The harness talks to any endpoint that speaks the OpenAI-compatible Chat Completions protocol with tool calling. Nearly every provider offers one, including local runners. Three settings select it: a base URL, an API key and a model name.

You have three options. All three work for the whole course.

| Option | Cost for the whole course | Speed | Good to know |
| --- | --- | --- | --- |
| **A. A small hosted model** ("nano", "mini", "flash-lite" class) | About $2 to $5 | Fast | The smoothest path. Capable enough that the harness, not the model, becomes the interesting part |
| **B. A free hosted tier** | $0 | Fast, but rate-limited | Limits are tight. A full eval run may need to be spread over a day. Free tiers often use your prompts for training, which is fine here because all the data is fictional |
| **C. A local model with Ollama** | $0 | Slow on a laptop CPU | Needs about 8 GB of free RAM for a 7B model. Small models fail more often, which makes the lessons more vivid |

Prices and free allowances change often. The figures below were checked in December 2026. Check your provider's pricing page before you start.

**Option A.** Choose the cheapest model from your preferred provider that supports tool calling (also called function calling). At the time of writing, the small models from the major providers cost roughly $0.05 to $0.30 per million input tokens and $0.40 to $2.50 per million output tokens. Prefer one at the low end of that range.

**Option B.** Google's Gemini API, Groq and OpenRouter each offer a free tier with an OpenAI-compatible endpoint. Groq's free plan allows about 30 requests a minute but only a few thousand tokens a minute, and each call Sahayak makes carries about 3,000 tokens, so expect to wait between calls. OpenRouter's free models allow 50 requests a day until you have bought credits.

**Option C.** Install [Ollama](https://ollama.com), then pull a model that supports tools:

```bash
ollama pull qwen2.5:7b      # about 4.7 GB; the model most transcripts in this course come from
ollama pull qwen3:1.7b      # about 1.4 GB; for machines with little RAM
```

Many learners combine options: a local model for daily tinkering, and a hosted model on build days when 24 tasks have to run.

## 3. Configure

Copy the template and fill in one block:

```bash
cp .env.example .env
```

```ini
SAHAYAK_BASE_URL=http://localhost:11434/v1
SAHAYAK_API_KEY=ollama
SAHAYAK_MODEL=qwen2.5:7b
SAHAYAK_TIMEOUT=900

SAHAYAK_PRICE_IN=0.10
SAHAYAK_PRICE_OUT=0.40
SAHAYAK_BUDGET_USD=10
```

`SAHAYAK_PRICE_IN` and `SAHAYAK_PRICE_OUT` are your model's prices in US dollars per million tokens. Set them correctly: the wallet in the next step depends on them. For a local model, leave the defaults in place to see what the same work would have cost on a small hosted model.

`.env` is listed in `.gitignore`. Never commit an API key.

## 4. Make your first call

```bash
python examples/w1_raw_call.py
```

You should see a JSON response containing the model's answer to a customer asking whether earbuds bought 12 days ago can be returned. Do not judge the answer yet. That is Week 1, Day 1.

If it fails:

| Symptom | Cause and fix |
| --- | --- |
| `KeyError: 'SAHAYAK_MODEL'` | No `.env` file in `project/`, or you ran the command from another folder |
| `HTTP 401` | Wrong API key |
| `HTTP 404` | Wrong base URL or model name. The base URL usually ends in `/v1` |
| `HTTP 400` mentioning `temperature` | Your model rejects that parameter. Remove `SAHAYAK_TEMPERATURE` from `.env` |
| `HTTP 400` mentioning tools | The model does not support tool calling. Pick another |
| `HTTP 429` | Rate limit. Wait a minute. From Week 5 the harness retries these for you |
| A timeout with a local model | Raise `SAHAYAK_TIMEOUT`. The first call loads the model into memory and is the slowest |

## 5. Meet your wallet

Every model call the harness makes goes through a ledger that adds up what you have spent and stops when you reach your budget. Make one call through the harness, then ask the ledger:

```bash
python -m sahayak chat --preset bare "Hi, how many days do I have to return something?"
python -m sahayak spend
```

```text
spent $0.0002 of $10.00   (1 calls, 46 tokens in, 585 out)
prices: $0.1/M in, $0.4/M out  (set SAHAYAK_PRICE_IN / SAHAYAK_PRICE_OUT)
```

The total lives in `.sahayak/spend.json`, so it survives across runs. When it reaches `SAHAYAK_BUDGET_USD`, the next call raises `BudgetExceeded` instead of reaching the provider. This is your first harness piece: a limit enforced by code, which cannot be talked out of its job. You will meet the idea again in Week 6 under the name *kill switch*.

Here is the whole mechanism:

<!-- check: project/sahayak/llm.py -->
```python
    def check(self) -> None:
        if self.spent >= self.budget_usd:
            raise BudgetExceeded(f"Spent ${self.spent:.4f} of ${self.budget_usd:.2f}. "
                                 f"Raise SAHAYAK_BUDGET_USD if you mean to continue.")

    def charge(self, usage: Usage) -> float:
        total = self._read()
        cost = self.cost(usage)
        total["usd"] += cost
        total["input_tokens"] += usage.input_tokens
        total["output_tokens"] += usage.output_tokens
        total["calls"] += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(total, indent=2))
        return cost
```

## 6. What the course costs

Each call Sahayak makes in its final form carries about 3,000 tokens of fixed content (the system prompt and ten tool descriptions) plus the conversation so far. A typical task takes 3 to 4 model calls.

| Activity | Rough volume | At $0.10 in / $0.40 out per million tokens |
| --- | --- | --- |
| One task (3 to 4 calls) | 11,000 tokens in, 400 out | about $0.0013 |
| One full scorecard (24 tasks) | 300,000 tokens in | about $0.04 |
| Daily experiments, whole course | about 1,300 conversations | about $1.70 |
| Eight weekly scorecards | 8 full runs | about $0.30 |
| Week 8: repeat runs and ablation | about 25 full runs | about $1.00 |
| Experiments with a second reviewing model | | about $0.50 |
| **Total** | | **about $3.50** |

A model three times as expensive brings the total close to $10. The ledger will tell you where you stand at any time, and it will stop you at the limit.

## 7. Confirm the instruments work

Each graded task ships with a known-good solution. Replaying those solutions through the full harness needs no model and must score 100%:

```bash
python -m evals.run --model reference
```

```text
PASS  policy-return-window         steps=2      0.0s
PASS  refund-outside-window        steps=2      0.0s
...
== full ==
pass rate      100%  (24 runs of 24 tasks)
critical fails none
```

You will learn what all of that means in Week 8. For now it tells you the project is installed correctly.

## 8. Start your two files

In `project/`, create `FAILURES.md` and `SCORES.md`:

```markdown
# Failure diary

| Date | Harness | What I asked | What it did | What it should have done |
| --- | --- | --- | --- | --- |
```

```markdown
# Scores

| Date | Preset | Model | Pass rate | Critical fails | Steps per task | Cost per task | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
```

You are ready. [See how the roadmap maps to the eight weeks](./roadmap.md), or go straight to [Week 1](../week-1/index.md).
