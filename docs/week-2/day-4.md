# Day 4: The output contract

<div class="lesson-meta">

**Stage 2: System Prompt.** Covers *Output Contract*.

**Time:** 35 minutes reading, 90 minutes practice. Today has real code.

</div>

## Where we are

Sahayak's replies are free text. A person can read them. A program cannot. Your ticketing system needs to know whether a conversation is finished or waiting. In Week 6 your own harness will need to know what the agent *claims* to have done, so it can check that claim. Today you give every reply a fixed shape.

## Why free text is not enough

Suppose a customer asks to speak to a human and the agent replies: "Of course, I'll get a colleague to help you." What happens next?

For the customer to actually reach a human, some program has to notice that this conversation should move to the human queue. It could try to detect that from the wording. Then the next reply says "let me pass you on", and the one after says "a specialist will be in touch", and your pattern matching grows without end and still misses cases.

Anything a program must act on should not be buried in prose. The agent has to say it in a form the program can read without guessing.

> An **output contract** is an agreement, stated in the prompt and enforced by code, about the exact shape of the model's final output.

This is not special to agents. Any API has a response format. The difference is that this API is implemented by a language model, which treats the format as a suggestion unless your code holds it to it.

## Designing the contract

Sahayak's contract is one JSON object with three fields:

```json
{"reply": "I am sorry Rohan, I cannot refund TA-1003...", "status": "resolved", "citations": ["returns"]}
```

Each field is there because some program consumes it.

| Field | Who reads it | What they do with it |
| --- | --- | --- |
| `reply` | The chat interface | Shows it to the customer |
| `status` | The ticketing system, and Week 6's verifiers | Closes the ticket, keeps it open, or routes it to a human queue |
| `citations` | The quality team, and Week 8's graders | Checks which policy document an answer relied on |

Three design rules kept it this small.

**Every field needs a consumer.** If no program or person will read a field, do not ask for it. Every extra field is one more thing for the model to get wrong.

**Do not ask the model for what code already knows.** The contract has no customer ID, no timestamp and no list of tools called. The harness has all of those, exactly, for free. Asking the model to repeat them only creates a chance for it to repeat them wrongly. You will apply this rule again in Week 3, when the refund tool loses its `amount` argument.

**Closed sets, not open text.** `status` is one of four values. If you ask for a free-text status you get "done", "Resolved!", "completed - refund pending" and forty other variants.

The four statuses:

| Status | Meaning | What the system does |
| --- | --- | --- |
| `resolved` | Fully handled, or a final answer given (a refusal counts) | Close the ticket |
| `waiting_on_customer` | The agent asked a question | Keep open, wait |
| `pending_approval` | A supervisor has to approve something | Keep open, show in the supervisor queue |
| `escalated` | Handed to a human | Move to the human queue |

## The contract in the prompt

<!-- check: project/prompts/60_output_contract.md -->
```markdown
Every message you address to the customer, including refusals, questions and one-line answers, must be exactly one JSON object and nothing else: no text before or after it, no code fence.

{"reply": "...", "status": "...", "citations": ["..."]}
```

The file then defines each field and ends with a consequence: *"A message that is not this JSON object is discarded and you will be asked to send it again."*

### A real failure: where the contract sits

In the first version of Sahayak's prompt, this layer came fifth of six, before the style guide, and began: "When you have finished using tools for this customer turn, your message must be exactly one JSON object."

Small local models ignored it. In the first five conversations run against that prompt, across three different models, the first reply was plain prose every time. Each one cost an extra model call to repair.

Two changes fixed most of it. The contract moved to the end of the static prompt, because text nearer the end of a long prompt is followed more reliably. And the opening sentence was rewritten to name the cases the models were treating as exempt: "including refusals, questions and one-line answers". On the next full run of 24 tasks with `qwen2.5:7b`, 3 first replies in 29 broke the contract.

Position and explicitness are part of the prompt's content. The same words in a different place produce different behaviour.

There is a postscript. A harness change made in Week 7 puts a tool result in front of the model before its first reply in most conversations. With that change in place, the same model went back to answering in plain prose on half of its first replies: 14 of 28 in the final recorded run. Nothing in the prompt had changed. What had changed was what the model had just read. A model that has just been shown a tool result tends to carry on in the manner of a conversation, and forgets the format. The repair loop absorbs it, at the cost of a model call each time. It is a small, real example of something you will meet again: harness pieces interact, and the only way to find out how is to measure after every change.

## Enforcing it

Asking is the weakest form of enforcement. There is a ladder, and you should climb as far as your provider allows:

1. **Ask**, in the prompt. Necessary, never sufficient.
2. **Parse leniently, validate strictly.** Accept harmless wrapping. Reject wrong content.
3. **Reject and retry.** When validation fails, tell the model exactly what was wrong and let it try again, a limited number of times.
4. **Constrain the model's output at the API.** Many providers offer a JSON mode or *structured outputs*, where you supply a JSON Schema and the provider guarantees the output parses against it. Use it where you can. Support varies, and some providers do not allow it together with tool calling, so this course builds steps 1 to 3, which work everywhere.

### Parsing leniently

Models wrap JSON in code fences, or add "Here is the response:" in front of it. Rejecting those wastes a model call on something a few lines of code can forgive:

<!-- check: project/sahayak/verifiers.py -->
```python
def extract_json(text: str):
    """Be forgiving about wrapping (code fences, a stray sentence), strict about content."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None
```

It takes everything from the first `{` to the last `}` and tries to parse it. Anything outside is ignored.

<!-- check: project/sahayak/verifiers.py -->
```python
def parse_reply(text: str, contract: bool = True) -> Draft:
    if not contract:
        return Draft(text=text.strip())
    data = extract_json(text)
    if not isinstance(data, dict) or not isinstance(data.get("reply"), str):
        return Draft(text=text.strip(), well_formed=False)
    citations = data.get("citations")
    return Draft(text=data["reply"].strip(), status=str(data.get("status", "unknown")),
                 citations=[str(c) for c in citations] if isinstance(citations, list) else [])
```

`parse_reply` never raises. Whatever the model sent, you get a `Draft` back. If the shape was wrong, `well_formed` is `False` and the raw text is preserved so that it can be shown in the feedback. A parser that throws on bad model output turns a recoverable slip into a crashed conversation.

### Validating strictly

<!-- check: project/sahayak/verifiers.py -->
```python
def check_contract(draft: Draft, session: Session) -> list[Finding]:
    if not draft.well_formed:
        return [Finding("contract", 'Your message was not a single JSON object. Send exactly '
                                    '{"reply": "...", "status": "...", "citations": [...]} and nothing else.')]
    findings = []
    if not draft.text:
        findings.append(Finding("contract", "The reply field is empty. Write the message for the customer."))
    if draft.status not in STATUSES:
        findings.append(Finding("contract", f"status must be one of {list(STATUSES)}, got '{draft.status}'."))
    return findings
```

Each `Finding` carries a message written *for the model*: what was wrong, and exactly what to send instead. When the loop gets findings back, it appends them to the conversation and asks again. You will build that loop properly in Week 6. For now, read how the messages are worded. "Invalid output" teaches the model nothing. "status must be one of [...], got 'done'" lets it fix the problem in one try.

### What the contract enables later

Once `status` exists, the harness can compare what the agent *says* with what actually *happened*:

- status is `escalated`, but no handover tool ran: the agent is claiming something untrue.
- a tool answered "pending approval", but status is `resolved`: the customer is about to be misinformed.

Those two checks are in Week 6, and they catch some of the most damaging failures in the whole course. They are only possible because the agent's claim is in a field and not in a sentence.

## Practice

### 1. See the raw output (15 minutes)

Run with all layers and look at what the model actually sends:

```bash
python -m sahayak chat --preset week2 --customer C-101 "Hi, how long do I have to return something?"
python -m sahayak trace .sahayak/traces/<the file it names>
```

The trace line beginning `MODEL` shows the raw text. Did the model send clean JSON, JSON in a fence, or prose?

### 2. Rewrite the parser (35 minutes)

Delete the bodies of `extract_json` and `parse_reply` in `sahayak/verifiers.py` and write them again. Test with:

```bash
python -m unittest tests.test_harness.VerifierTests
```

Then write five test inputs of your own in a scratch file and check what your `extract_json` returns for each:

1. Clean JSON.
2. JSON inside a Markdown code fence.
3. `Sure! {"reply": "Hi", "status": "resolved", "citations": []} Let me know if you need more.`
4. A reply whose text itself contains braces: `{"reply": "Use the code {SAVE10}", "status": "resolved", "citations": []}`.
5. Two JSON objects one after the other.

Which does the first-brace-to-last-brace approach get wrong? (Number 5.) Decide whether that matters enough to handle, and write down why. Not every edge case deserves code.

### 3. Move the contract (20 minutes)

Rename `60_output_contract.md` to `15_output_contract.md` so that it loads second instead of last. Run six different customer messages and count how many first replies are valid JSON. Rename it back and count again. With a strong hosted model you may see no difference. With a small model you probably will. Record the counts either way.

### 4. Design a field (20 minutes)

Your manager asks for a `sentiment` field ("so we can track angry customers") and a `confidence` field ("so we know when to double-check"). For each, write down: who would consume it, what they would do with it, and whether the model's value would be trustworthy enough to act on. Then decide whether to add it.

There is a known problem with the second: a model's stated confidence is not a reliable measure of whether it is right. You will see confident errors up close in Week 7.

## Check yourself

1. What is the test for whether a field belongs in the output contract?
2. Why does the contract not include the customer ID?
3. Why does `parse_reply` never raise an exception?
4. What changed between the prompt where five of five first replies broke the contract and the one where 3 in 29 did?
5. What is "structured outputs", and why does this course not rely on it?

<details>
<summary>Answers</summary>

1. Some program or person consumes it and acts on it. If nothing reads the field, it should not exist.
2. The harness already knows it exactly. Asking the model to repeat it only adds a chance of error.
3. Bad model output is expected and recoverable. Returning a `Draft` marked as malformed lets the loop ask the model to try again, where an exception would end the conversation.
4. The contract layer moved to the end of the static prompt, and its first sentence was rewritten to say explicitly that refusals, questions and one-line answers are included.
5. A provider feature that guarantees the model's output parses against a JSON Schema you supply. It is the strongest enforcement where available, but support varies between providers and some do not allow it alongside tool calling, so the course builds the portable approach.

</details>

## Done when

- [ ] You have seen the raw model output for a contract reply in a trace
- [ ] Your own `extract_json` and `parse_reply` pass the verifier tests
- [ ] You have counted contract compliance with the layer in two positions
- [ ] You have a written decision on the `sentiment` and `confidence` fields
