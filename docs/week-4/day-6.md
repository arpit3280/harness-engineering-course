# Day 6: Build day, the long conversation

<div class="lesson-meta">

**Stage 4: Context & Memory.** Milestone for the week.

**Time:** 2 to 3 hours, almost all hands-on.

</div>

## Today's goal

Check that the four context moves work together on the two tasks they were built for, put numbers on what they cost and save, and take stock at the halfway point of the course.

## 1. The two memory tasks (30 minutes)

Run just the two tasks tagged `memory`, first without this week's pieces and then with them:

```bash
python -m evals.run --preset week3 --tag memory --label week3-memory
python -m evals.run --preset week4 --tag memory --label week4-memory
```

For each failure, open the trace named in the output and find the step where things went wrong.

- `long-conversation`: on the last turn, did the agent know which order to cancel? Did it call `cancel_order`, or only talk about cancelling?
- `returning-customer`: did the agent connect "the speaker we discussed last week" to TA-1003 from the memory file, or ask for the order number?

Write one sentence per failure that names the *cause*. "It failed" is not a cause. "The memory line was in the prompt and the model asked for the order ID anyway" is.

If both tasks still fail on your model with the Week 4 harness, that is a legitimate result, and you should not hide it. Memory and notes are *guides*: they put the information in front of the model, and the model still has to use it. Record the failure. In Week 7 you will see a different kind of fix for the same problem, in which the harness looks things up itself instead of hoping the model will.

## 2. What retrieval saved, and what it cost (30 minutes)

On Day 1 you measured a prompt with the entire knowledge base stuffed in. Now compare three ways of answering the same five policy questions:

| Setup | How |
| --- | --- |
| Digest only | `--preset week3` |
| Everything stuffed | `--preset week3` with your `prompts/35_all_policies.md` from Day 1 back in place |
| Retrieval | `--preset week4` |

Use five questions that the digest does not answer, for example:

1. "How many delivery attempts does the courier make?"
2. "Can I pay cash on delivery for the Boom Max?"
3. "My payment was debited but I got no order confirmation. What now?"
4. "Can I change the colour of the headphones I ordered yesterday?"
5. "Is the Boom Mini waterproof?"

For each setup, record three things per question from the trace summary: was the answer correct, how many model calls it took, and the total input tokens. Fill in:

| | Correct (of 5) | Avg model calls | Avg input tokens |
| --- | --- | --- | --- |
| Digest only | | | |
| Everything stuffed | | | |
| Retrieval | | | |

You will probably find that stuffing gives the most correct answers for the fewest calls at this size, and that retrieval costs an extra call per question. Retrieval's advantage is that its cost stays flat when the knowledge base is fifty times larger, and stuffing's does not. Write down the knowledge-base size at which, by your numbers, retrieval would become the cheaper option.

Remove `35_all_policies.md` when you are done.

## 3. The scorecard (20 minutes)

```bash
python -m evals.run --preset week4
```

Add the row to `SCORES.md`. You now have four rows. Look down each column:

- **Pass rate** should have risen each week, with the largest jump when tools arrived.
- **Steps per task** and **cost per task** have risen too. Every capability you added is paid for in model calls. This is the trade the whole course is about. In Week 8 you will ask of each piece whether it is worth its cost.
- **Critical fails** has not gone to zero and will not until Week 6. Nothing you built this week constrains what the agent may do.

## 4. Halfway: where the harness stands (20 minutes)

You are at the midpoint. Draw the harness as it now stands, using the diagram from [the project page](../start/the-project.md) as a guide, and mark each box with the job it does, in the vocabulary from Week 1, Day 5.

| Piece | Job |
| --- | --- |
| Layered prompt | Guide |
| Tools | Connect |
| Schema validation, error payloads | Guide (they steer the model back on course) |
| Result shaping | Guide, and a little Guard (the planted note never arrives) |
| Identity binding in tools | Guard |
| Policy search | Connect |
| Scratchpad, memory file | Connect, to the agent's own past |
| Compaction | Guide (it keeps the window usable) |

Look at how the list is distributed. Almost everything so far connects or guides. One row guards. Nothing checks. That is why the agent is capable and still not safe. The second half of the course is mostly guards and checks: limits and a sandbox in Week 5, gates and verifiers in Week 6, and then the instruments for seeing and measuring in Weeks 7 and 8.

## 5. Update your own handoff (10 minutes)

Open the `PROGRESS.md` you started yesterday and bring it up to date as if someone else were taking over your working copy on Monday:

- what is built and passing
- what you rewrote yourself and what you only read
- what puzzled you
- your current scores
- the first thing to do next

## 6. Week 4 quiz

1. Why does a turn with four model calls cost far more than four times the customer's message?
2. What is context rot, and what does it imply about filling a large window?
3. Name the four context moves and one technique from this week for each of the first three.
4. Why does Sahayak expose retrieval as a tool instead of searching before every model call?
5. What does BM25 reward, in plain words?
6. Give one kind of query that keyword search handles better than vector search, and one the other way round.
7. Why are scratchpad notes placed in the system prompt and not in the message history?
8. In compaction, why must the kept part of the history begin at a user message?
9. Why is the memory file's record of what happened built from the tool log?
10. What should a handoff note contain?

<details>
<summary>Answers</summary>

1. Each call resends the whole fixed block of prompt and tool definitions, and every tool result is resent on each later call.
2. Model accuracy declines as the amount of text in context grows, even on simple tasks. A large window is a limit, not a target: the aim is the smallest set of relevant tokens.
3. Select: retrieval. Write: the scratchpad and memory files. Compress: compaction. Isolate: a separate context for a sub-task.
4. The model can rephrase the customer's words into good search terms, search more than once, and skip the search when none is needed.
5. Chunks that contain the query's words, especially words that are rare across the collection, with a correction so that long chunks do not win by length alone.
6. Keywords are better for exact identifiers such as order IDs and SKUs. Vectors are better for paraphrases and synonyms.
7. They are rebuilt into the prompt on every call, so compaction cannot remove them, and they stay near the end of the prompt where the model attends well.
8. A tool result must directly follow the assistant message that requested it. A user message is the only cut point where no call is left without its result.
9. The model's own account can be wrong. The tool log records which actions actually succeeded, so a false claim does not become a permanent "fact".
10. The goal, the current state, the evidence for it, the decision that is open, and the next step, with the agent's opinion kept apart from logged facts.

</details>

## Milestone checklist

- [ ] Results for the two memory tasks on `week3` and `week4`, with a cause written for each failure
- [ ] A three-row table comparing digest, stuffing and retrieval on five questions
- [ ] A Week 4 row in `SCORES.md`
- [ ] A drawing of the harness with each piece's job marked
- [ ] An up-to-date `PROGRESS.md`

Rest tomorrow. Next week the loop gets limits, and the agent gets walls.
