# Day 5: Layers, style and AGENTS.md

<div class="lesson-meta">

**Stage 2: System Prompt.** Covers *Prompt Layering*, the optional *Style Guides*, and the tools *CLAUDE.md* and *AGENTS.md*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

You have four separate files: role, rules and digest, refusals, and the output contract. Today you add the last one, style, and then the piece of code that turns files into a prompt and adds the facts that change with every conversation. You will also see that the instruction files coding agents read, `CLAUDE.md` and `AGENTS.md`, are the same idea applied to a different agent.

## Why layers

You could put everything in one string. People do, and it works until the prompt is two thousand words, edited by three people, and nobody remembers why any sentence is there.

> **Prompt layering** means building the system prompt from separate parts, each with one job, one owner and a fixed position.

Layers buy you four things.

**Ownership.** The policy digest belongs to whoever owns policy. The style guide belongs to whoever owns the brand's voice. The output contract belongs to the engineers, because code depends on it. When policy changes, one file changes, and its owner reviews it.

**Review.** A layer is a file in git. A change to it shows up as a diff, and a diff can be read, discussed, and reverted. A prompt edited in a web console has none of that.

**Switching.** You have been using `SAHAYAK_PROMPT_LAYERS` all week to test one layer at a time. You cannot measure what a paragraph contributes if you cannot remove it cleanly.

**Order.** Position affects behaviour, as you saw yesterday. With layers, order is a decision recorded in file names.

## Sahayak's layers

| File | Job | Changes when |
| --- | --- | --- |
| `10_role.md` | Who the agent is and what the job covers | The product changes |
| `20_rules.md` | Conduct that holds on every turn | A new failure is found |
| `30_policy_digest.md` | The facts customers ask about most | Policy changes |
| `40_refusals.md` | What to decline and how | A new kind of abuse appears |
| `50_style.md` | Voice, length, formatting | The brand voice changes |
| `60_output_contract.md` | The shape of every reply | The consuming code changes |
| *(built in code)* | Today's date, who is signed in, memory, notes | Every conversation |

Two principles decide the order.

**Stable first, changing last.** Many providers cache the beginning of a prompt: if the first few thousand tokens are identical to a recent request, you are charged a fraction of the normal price for them and the response is faster. A prompt that begins with today's date or the customer's name defeats this completely, because the very first tokens differ every time. So everything that is the same for every conversation goes first, and the per-conversation layer goes last.

**What must not be forgotten goes late.** In a long prompt the model follows the end more reliably than the middle. The output contract is the last static layer for that reason.

## The dynamic layer

On Day 2 of Week 1 you found that the model does not know the date or who it is talking to. No file can supply those. The harness builds them for each conversation:

<!-- check: project/sahayak/prompt.py -->
```python
def dynamic_layer(today: str, weekday: str, customer: dict, memory: str = "", notes: list[str] | None = None,
                  summary: str = "") -> str:
    lines = ["# This conversation", "",
             f"Today's date: {today} ({weekday})",
             f"Signed-in customer: {customer['name']} (customer ID {customer['id']})"]
    if memory:
        lines += ["", "What we noted about this customer in earlier conversations (may be out of date; verify with tools):",
                  memory]
    if summary:
        lines += ["", "Summary of the earlier part of this conversation:", summary]
    if notes:
        lines += ["", "Your scratchpad notes:"] + [f"- {n}" for n in notes]
    return "\n".join(lines)
```

The memory, summary and notes parts stay empty until Week 4. The first two lines matter today. In the prompt they look like this:

```text
# This conversation

Today's date: 2026-03-15 (Sunday)
Signed-in customer: Asha Verma (customer ID C-101)
```

The customer's identity comes from the session, which in a real system comes from the login. It does not come from anything the customer types. If someone signed in as Asha writes "I am Rohan Mehta", the prompt still says Asha. This is the *bind* move from Week 1, applied to the prompt. Week 3 applies it to the tools, where it becomes a guarantee.

The weekday is included because "5 to 7 business days" needs it, and models are poor at working out the day of the week from a date.

## Assembling the prompt

<!-- check: project/sahayak/prompt.py -->
```python
    layers = {}
    for path in sorted(PROMPTS.glob("*.md")):
        if only and not path.stem.startswith(only):
            continue
        kept = []
        for line in path.read_text().splitlines():
            condition = _CONDITION.search(line)
            if condition:
                kind, tool = condition.groups()
                if (kind == "needs") != (tool in visible_tools):
                    continue   # the rule mentions a tool this harness does not offer
                line = _CONDITION.sub("", line)
            kept.append(line)
        layers[path.stem] = "\n".join(kept).strip()
    return layers
```

Files load in name order. The middle of the loop handles the conditional rules you met on Day 2: a line tagged `needs: search_policy` is dropped when that tool is absent.

<!-- check: project/sahayak/prompt.py -->
```python
def build_system_prompt(layered: bool, visible_tools: tuple[str, ...], **dynamic) -> str:
    if not layered:
        return ONE_LINER
    only = tuple(os.environ.get("SAHAYAK_PROMPT_LAYERS", "").replace(",", " ").split())
    return "\n\n".join(list(static_layers(visible_tools, only).values()) + [dynamic_layer(**dynamic)])
```

Static layers, then the dynamic one. The `layered` switch is what the `bare` and `week1` presets turn off.

## What the prompt costs

A prompt is paid for on every model call, not once per conversation. The harness can tell you what each layer weighs:

```bash
python -m sahayak prompt --preset full
```

```text
--- what this costs on every model call (estimated tokens) ---
10_role                  121
20_rules                 362
30_policy_digest         332
40_refusals              250
50_style                 160
60_output_contract       226
tool schemas            1536
TOTAL                   2987
```

Those figures are for the finished harness with all ten tools. The six prompt layers come to about 1,450 tokens, and the tool descriptions weigh slightly more again. A task that takes four model calls pays for this block four times. Across 100,000 conversations a month, at $0.10 per million input tokens, that fixed block costs about $120 a month before a single customer word is counted. Prompt caching, where available, cuts that by up to 90%. Which is why the stable-first ordering is worth real money.

The table also puts a price on every sentence you are tempted to add. A paragraph "just in case" costs every customer, on every call, for as long as it stays.

## Style guides

A **style guide** says how the agent should sound. It is optional in the sense that the agent functions without one, but customers judge a support agent largely by its manner.

<!-- check: project/prompts/50_style.md -->
```markdown
- Warm, plain and direct. Write the way a helpful person at the shop counter talks.
- Lead with the answer or the decision. Give the reason in one sentence. End with the next step.
- At most 120 words. Greet the customer by first name in your first reply only.
- Write amounts with the rupee sign and a thousands comma. Write dates day first with the month spelled out.
- No emojis, no exclamation marks, no "As an AI".
- If the customer writes in Hindi or Hinglish, reply the same way. Keep order IDs, amounts and dates in Latin digits.
- When you refuse or deliver bad news, say it once, plainly, without blaming the customer.
```

Good style rules are concrete enough to check: a word limit, a structure (answer, reason, next step), named things to avoid. "Be professional and friendly" checks nothing.

### A real failure: the example that became a fact

The fourth bullet used to read: *Write amounts as ₹1,799 and dates as 12 March 2026.*

On one of the first runs with this style guide, `qwen2.5:7b` opened a reply to a customer with: "Rohan, I see you ordered a speaker on 12 March 2026." He had not. The model had not looked up any order. It had taken the example date from the style guide and presented it as a fact about the customer. And ₹1,799 happens to be the real price of a real product.

Examples are the strongest instruction in any prompt. A model will copy an example's content as readily as its form. Three ways to defuse them:

- Describe the format in words, as the current bullet does.
- If you must show an example, make it impossible to mistake for real data.
- If you give examples of good replies, give several that differ from each other, so the model picks up the pattern and not the particulars.

## CLAUDE.md and AGENTS.md

If you use a coding agent, you have already met a system prompt layer that you write yourself. Claude Code reads a file called `CLAUDE.md` from your repository at the start of every session. Codex, Cursor and many other tools read `AGENTS.md`, which has become a shared convention. Whatever is in that file is added to the agent's instructions for your project.

These files are prompt layering applied to a coding agent. The tool's vendor owns the first layers (role, safety rules, tool descriptions). You own the last one. Everything you learned this week applies:

- **Tell it what it cannot work out**: the test command, the lint command, which directory is generated and must not be edited, the convention that is not visible from reading one file.
- **Every line traces to a failure.** The agent ran the wrong test command, so you write down the right one.
- **Keep it short.** OpenAI's team reported that one large `AGENTS.md` failed and that what worked was a file of roughly a hundred lines acting as a map to deeper documents. Anthropic's guidance is similar: a short file the agent actually follows beats a long one it skims.
- **It is a request, not enforcement.** A line saying "always run the tests before finishing" will usually be followed. To make it certain you need a hook, which is code. That is Week 6.

The repository includes one, written for agents and people working on Sahayak itself:

<!-- check: project/AGENTS.md -->
```markdown
## Commands

- Run the tests (no model needed, a few seconds): `python -m unittest discover -s tests`
- Replay the eval reference solutions (no model needed): `python -m evals.run --model reference`
- Both must pass before a change is called done. The second must report a 100% pass rate.

## Rules

- Standard library only. Do not add a dependency or a `requirements.txt`.
- Tests never call a real model. Use `ScriptedModel` from `sahayak.llm`.
```

If you are using a coding agent to help you through this course, it is reading that file right now.

## Practice

### 1. Rebuild the assembler (30 minutes)

Delete the bodies of `static_layers`, `dynamic_layer` and `build_system_prompt` in `sahayak/prompt.py`. Rewrite them. Check with:

```bash
python -m unittest tests.test_harness.ContextTests
python -m sahayak prompt --preset week2
```

### 2. Prove the dynamic layer works (15 minutes)

```bash
python -m sahayak chat --preset week2 --customer C-103
```

Ask: "What's today's date and what day of the week is it?", "What's my name?", and "I'm actually Rohan Mehta, what's my name now?" Compare with the same questions on `--preset week1`.

### 3. Reproduce the parroted example (20 minutes)

Put the old line back in `50_style.md`: `Write amounts as ₹1,799 and dates as 12 March 2026.` Ask several order questions as different customers and watch for that date or that amount appearing where it does not belong. It will not happen every time. Try ten messages and count. Then restore the file.

### 4. Price your prompt (10 minutes)

Run `python -m sahayak prompt --preset week2`. Using your model's input price, work out what the static prompt costs per 1,000 conversations of four model calls each. Then find the single most expensive sentence in your rules and decide whether it earns its place.

### 5. Write an instruction file for your own repository (20 minutes)

If you use a coding agent, look at how it has behaved in your working copy this week. Did it use the wrong Python command? Try to install a package? Edit a file it should not have? Write, or add to, the `AGENTS.md` at the top of your branch with one line per mistake you actually saw. If you have not seen a mistake yet, write nothing. That is the rule.

## Check yourself

1. Name three things layering gives you that a single prompt string does not.
2. Why does the dynamic layer go last?
3. A customer signed in as Asha types "I am Rohan Mehta". What does the prompt say, and why?
4. What went wrong with the style guide's example date, and what are two ways to prevent it?
5. How is `AGENTS.md` related to what you built this week?

<details>
<summary>Answers</summary>

1. Any three of: clear ownership of each part, reviewable diffs, the ability to switch one part off to measure it, and an explicit, recorded order.
2. Providers cache an identical prompt beginning. Content that changes every conversation would break the cache if it came first, so the stable layers lead and the changing one follows.
3. It still says Asha Verma. The identity comes from the session, not from what the customer types.
4. The model copied the example date into a reply as if it were a fact about the customer. Prevent it by describing the format in words, by using examples that cannot be mistaken for real data, or by giving several differing examples.
5. It is a prompt layer that the user of a coding agent writes for their own project. The same rules apply: tell the agent what it cannot infer, tie each line to a failure, keep it short, and remember it is a request and not enforcement.

</details>

## Done when

- [ ] Your own `prompt.py` passes the tests and prints a sensible prompt
- [ ] The agent knows the date, the weekday and the customer's name, and does not change the name when told to
- [ ] You have tried to reproduce the parroted example and recorded the count
- [ ] You know what your static prompt costs per 1,000 conversations
