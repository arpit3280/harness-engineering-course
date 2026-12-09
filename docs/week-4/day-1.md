# Day 1: The context window

<div class="lesson-meta">

**Stage 4: Context & Memory.** Covers *Context Window*.

**Time:** 35 minutes reading, 85 minutes practice.

</div>

## Where we are

For three weeks you have been adding things for the model to read: six prompt layers, ten tool definitions, tool results. Each was justified. Together they have a size and a price, and you have not yet looked at either. Today you measure.

## What the window is

> The **context window** is everything the model can read during one call: the system prompt, the tool definitions, the whole conversation so far including tool results, and the reply it is writing.

It is measured in **tokens**, the pieces of text a model works in. A token is roughly four characters of English, or about three-quarters of a word. Other things cost more than you would guess. JSON is heavy, because every brace, quote and comma is a token. Text in Devanagari and other non-Latin scripts usually takes more tokens per word than English, sometimes several times more.

Every model has a maximum window. In 2026 that is commonly between a hundred thousand and a million tokens or more. A whole support conversation fits many times over. So why manage it at all?

## Three reasons a large window is not enough

### 1. You pay for all of it, every step

Recall the loop. Each step sends the entire history. Here is a single customer turn in which the agent looks up an order, searches the policy, issues a refund and replies. That is four model calls:

| Call | What is sent | Approximate input tokens |
| --- | --- | --- |
| 1 | prompt + tools + customer message | 3,050 |
| 2 | all of that + lookup call and result | 3,200 |
| 3 | all of that + search call and result | 3,500 |
| 4 | all of that + refund call and result | 3,650 |
| **Total** | | **13,400** |

The customer wrote perhaps twenty words. You paid for more than thirteen thousand tokens, because the fixed block of prompt and tools was sent four times and each tool result was resent on every later call.

Now add turns. In a conversation of *n* turns, turn *n* resends turns 1 to *n* − 1. Total tokens grow roughly with the square of the conversation's length. A ten-turn conversation does not cost ten times a one-turn conversation. It costs closer to fifty times.

### 2. More context makes the model worse

This is the surprising one. You might expect that a model given more information answers at least as well. Measurements say otherwise.

In 2025 the research team at Chroma tested eighteen leading models on tasks where the only thing that changed was the amount of text in the context. Performance fell as input grew, on every model, even on simple tasks such as repeating a short piece of text or finding one fact. They called the effect **context rot**. Irrelevant text that resembles the answer is especially harmful. A model searching 50,000 tokens of old conversation for the one order number that matters is more likely to pick a wrong one than a model given 500 tokens.

Anthropic's guidance on context engineering frames it as a budget: a model has a finite amount of attention, each added token spends some of it, and the goal is the smallest set of high-signal tokens that gets the job done.

In practice, a model at 10% of its window is working at its best. At 80% it is slower, costs more, and makes mistakes it would not otherwise make, long before it hits any hard limit.

### 3. The window is all there is

Whatever is not in the window does not exist for the model on that call. It has no other memory. The customer's name, the policy, what the agent did two steps ago: each is known only if it is in the window right now. That makes the window the single place where you decide what the model knows.

## Four moves

Everything this week, and most of what is called *context engineering*, is one of four moves:

| Move | Idea | This week |
| --- | --- | --- |
| **Select** | Bring in only what this step needs | Retrieval (Days 2 and 3) |
| **Write** | Save information outside the window so it is not lost | Scratchpad (Day 4), memory files (Day 5) |
| **Compress** | Replace long history with a shorter version | Compaction (Day 4) |
| **Isolate** | Give a sub-task its own separate window | Mentioned on Day 4, used in Week 6 by the reviewing agent |

## Measuring

You cannot manage what you have not measured. Two functions are enough to start:

<!-- check: project/sahayak/context.py -->
```python
def estimate_tokens(text: str) -> int:
    """About 4 characters per token for English. Good enough to decide when to compact."""
    return len(text) // 4 + 1


def messages_tokens(messages: list[dict]) -> int:
    return sum(estimate_tokens(json.dumps(m, ensure_ascii=False)) for m in messages)
```

This is an estimate. The exact count comes back from the provider in every response, in the `usage` field, and the harness records both. The estimate exists because you need a number *before* you send a request, to decide whether to shrink the history first.

Here is where Sahayak's context goes on the first step of a conversation:

| Part | Tokens | Sent on |
| --- | --- | --- |
| Six prompt layers | about 1,450 | every call |
| Ten tool definitions | about 1,540 | every call |
| The dynamic layer | about 40 | every call |
| The customer's message | about 30 | every call from then on |

Nearly 99% of the first request is text you wrote. That is typical, and it is why trimming the fixed block is usually worth more than anything you do to the conversation itself.

## Caching the prefix

Most providers offer **prompt caching**. If the beginning of a request matches the beginning of a recent one exactly, the provider reuses its earlier computation for that part, bills it at a fraction of the normal input price (often a tenth), and responds faster.

Sahayak's first 3,000 tokens or so are identical on every call of every conversation. That is ideal for caching, and it is why Week 2 put the stable layers first and the per-conversation layer last.

Three rules keep a cache working:

1. **Stable content first.** The cache matches from the start. One changed character early on invalidates everything after it.
2. **Append, do not rewrite.** A history that only grows keeps its cached prefix. Editing an early message throws the cache away.
3. **No timestamps or random IDs near the top.** A system prompt beginning "Current time: 14:32:07" is never cached. Sahayak's date changes once a day and sits after the static layers.

Rule 2 is in tension with compaction, which rewrites history on purpose. You will weigh that on Day 4. For a local model with Ollama the effect shows up as time, not money: the second call of a conversation is much faster than the first because the model has already processed the shared prefix.

## Stuffing or selecting

Tarang's twelve policy documents come to about 2,500 tokens in total. The simplest way to make the agent know all of it is to put all of it in the prompt. This is called **stuffing**. Should you?

Do the arithmetic. Stuffing adds about 2,200 tokens to every call beyond the digest that is already there. At four calls a task and $0.10 per million tokens, that is under a tenth of a cent per task, or less than a dollar per thousand tasks, and far less with caching. At this size, stuffing is a perfectly reasonable engineering decision. It is simpler, and it has no retrieval step that can miss.

It stops being reasonable as the knowledge base grows. A real company's help centre runs to hundreds of thousands of tokens. At that size stuffing costs dollars per conversation, and the answer the customer needs is one paragraph in a haystack, which is exactly the situation context rot describes.

So tomorrow you build retrieval. Sahayak does not strictly need it at twelve documents. The knowledge base you will meet at work does. Keep the arithmetic in mind, though: when someone proposes a retrieval system for forty pages of text, the right first question is whether the forty pages simply fit.

## Practice

### 1. Watch the window grow (25 minutes)

Have a five-turn conversation with the Week 3 harness about one order: ask where it is, ask about the return policy, ask to return it, ask how long the refund takes, say thank you. Then read the trace:

```bash
python -m sahayak chat --preset week3 --customer C-101
python -m sahayak trace .sahayak/traces/<file>
```

Each `MODEL` line shows input and output tokens for that call. Make a table of input tokens per call. Then compute:

1. the total input tokens for the conversation
2. what fraction of that total was the fixed block of prompt and tools, sent again each time
3. the cost at your model's price, with and without a cache that bills repeated prefix tokens at a tenth

### 2. Find the heaviest thing (20 minutes)

Open the trace file in an editor. Among the tool results, which is largest? Use `estimate_tokens` on it. Then answer: for how many later calls was that result resent?

### 3. Stuff the knowledge base (25 minutes)

Measure the alternative to retrieval directly:

```python
from pathlib import Path
from sahayak.context import estimate_tokens

docs = "\n\n".join(p.read_text() for p in sorted(Path("kb").glob("*.md")))
print(estimate_tokens(docs), "tokens")
```

Now try it. Copy the whole of `docs` into a new file `prompts/35_all_policies.md`, start `python -m sahayak chat --preset week3`, and ask five policy questions that the digest does not cover, such as "How many delivery attempts does the courier make?" and "Can I pay cash on delivery for a ₹7,999 speaker?" Note the answers and the tokens per call.

Delete the file afterwards. Keep your numbers: tomorrow you compare them with retrieval.

### 4. Break a cache (15 minutes)

If your provider reports cached tokens in `usage`, or you are running a local model and can time calls, try this. Run the same question twice and note the second call's cached tokens or latency. Then add a line containing the current time in seconds to the *top* of `prompts/10_role.md` and run it twice more. Remove the line.

If you cannot observe caching, do it on paper: which of your prompt layers would invalidate the cache most often if it moved to the top?

## Check yourself

1. A customer writes twenty words and the turn costs about 13,400 input tokens. Where did they come from?
2. Why does the cost of a conversation grow roughly with the square of its length?
3. What is context rot?
4. Name the four context moves.
5. Why must stable content come first for prompt caching to work?
6. Tarang's whole knowledge base is about 2,500 tokens. Give one argument for stuffing it into the prompt and one against.

<details>
<summary>Answers</summary>

1. The fixed block of prompt and tool definitions was sent on each of four model calls, and each tool result was resent on every call after it.
2. Every turn resends all earlier turns, so the total is the sum of a growing series.
3. The measured decline in a model's accuracy as the amount of text in its context grows, even when the task is simple and the text fits easily.
4. Select, write, compress, isolate.
5. A cache matches requests from their first token. Anything that changes near the start invalidates everything that follows it.
6. For: it is simple, it costs under a tenth of a cent per task at this size, and nothing can fail to be retrieved. Against: it does not scale to a real knowledge base, and surrounding the needed paragraph with irrelevant text makes the model more likely to use the wrong one.

</details>

## Done when

- [ ] You have a table of input tokens per call for a five-turn conversation, with the total and its cost
- [ ] You know which tool result was largest and how often it was resent
- [ ] You have measured the stuffed knowledge base and tried five questions against it
