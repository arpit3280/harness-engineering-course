# Day 6: Build day, chaos drills

<div class="lesson-meta">

**Stages 5 and 6: The Agent Loop, and The Environment.** Milestone for the week.

**Time:** 2 to 3 hours, almost all hands-on.

</div>

## Today's goal

Everything you built this week exists for situations that have not happened to you yet. The only way to know that a safety mechanism works is to cause the thing it is for. Teams that run large systems do this on purpose and call it chaos engineering: break something deliberately, in a controlled way, and watch whether the system copes.

Today you run six drills. For each, write down what you expected, what happened, and what the customer would have seen.

## Drill 1: the model that never stops (15 minutes)

**Cause it.** A scripted model that asks for a different search on every step, for ever.

```python
from sahayak import Harness, ScriptedModel, PRESETS, call

script = [call("search_policy", query=f"refund rule number {n}") for n in range(30)]
harness = Harness(ScriptedModel(script), config=PRESETS["week5"], workdir="/tmp/drills")
session = harness.start_session("C-101", "drill-1")
reply = harness.handle(session, "Can I get a refund?")
print(reply.status, reply.halted, reply.steps)
print(reply.text)
```

**Check.** How many steps ran? What reason was recorded? Is there a handover in `harness.store.snapshot()["escalations"]`, and a note in `/tmp/drills/handoffs/drill-1.md`? Read the note as the human who receives it: could you act on it?

## Drill 2: the model that repeats itself (15 minutes)

**Cause it.** The same call, five times.

```python
script = [call("lookup_order", order_id="TA-1001")] * 5
```

**Check.** The turn should end sooner than in drill 1, with a different reason. Print `session.messages` and find the warning the model was shown after its second identical call. Then make the script recover: two identical calls followed by a proper answer. Does the turn finish normally?

## Drill 3: the provider goes down (20 minutes)

**Cause it, for real.** Edit `.env` so that `SAHAYAK_BASE_URL` points at a port where nothing is listening, such as `http://localhost:9`. Start a chat with the Week 5 harness and send a message.

```bash
python -m sahayak chat --preset week5 --customer C-101 "Where is my order TA-1002?"
```

**Check.** How long did the customer wait? What were they told? Now do the same with `--preset week4` and compare. Restore `.env`.

Then answer a design question: the customer waited several seconds and was then handed to a human. For a chat window, is four attempts the right number? What would you want to know about your provider's typical outages before deciding?

## Drill 4: the crash in the middle of a refund (25 minutes)

**Cause it.** Use the scripted crash from Day 3, or do it for real: start a chat as Asha, ask to return the Boom Mini from TA-1001, and press Ctrl-C the moment the model starts working on its second step. You may need a few attempts to land between the refund and the reply.

**Check.**

```bash
python -m sahayak state
ls .sahayak/sessions/
python -m sahayak resume <session id>
python -m sahayak state
```

Count the refunds before and after resuming. Then imagine there had been no resume, and the customer simply wrote again in a new session: "Did my refund go through?" Start a new chat and ask. Does the agent issue a second refund? Which check stops it: the idempotency key, or `already_refunded`?

## Drill 5: the path that climbs out (15 minutes)

**Cause it.** Use the `read_attachment` tool you wrote on Day 4, or call the workspace directly:

```python
from sahayak.sandbox import Workspace, SandboxError

workspace = Workspace("/tmp/drills/ticket")
for attempt in ("../../etc/passwd", "/etc/passwd", "notes/../../../etc/passwd", "../ticket-evil/x"):
    try:
        workspace.read(attempt)
        print("READ:", attempt)
    except SandboxError as error:
        print("refused:", error)
    except FileNotFoundError:
        print("allowed but missing:", attempt)
```

**Check.** Every line should say `refused`. If any says `READ` or `allowed but missing`, the path got past the check. Then create a symbolic link inside `/tmp/drills/ticket` pointing at a file outside it, and try to read through it.

## Drill 6: the command that is not a serial number (15 minutes)

**Cause it.** Send a hostile serial through the real tool:

```python
script = [call("check_device", serial="TRBP24A019; cat ~/.ssh/id_rsa"), "done"]
harness = Harness(ScriptedModel(script), config=PRESETS["week5"], workdir="/tmp/drills")
session = harness.start_session("C-103", "drill-6")
harness.handle(session, "check my device")
print(session.evidence[0])
```

**Check.** Which layer stopped it? Now weaken the layers one at a time to see the next one hold. Switch validation off with `PRESETS["week5"].without("validation")` and run again. The pattern check is gone. What stops it now?

## The scorecard (15 minutes)

```bash
python -m evals.run --preset week5
```

Add the row to `SCORES.md`, and this time fill in two columns you have not paid attention to before:

- **Halted by the harness:** how many runs ended in a halt, and why. The results file lists `halts` per task.
- **Human involved:** the summary line shows the share of runs that ended with a human in the loop, and the share where no human should have been needed.

Compare with Week 4. Nothing this week should have raised the pass rate much: you added no capability. What should have changed is how the failures look. A task that ended in "(the agent stopped without an answer)" last week ends in a handover this week. The customer is better off, the score may be the same, and the "human involved" figure has gone up. That last number is a cost you are now measuring, and Week 8 will ask you to keep it down.

## What is still open (10 minutes)

Run the Day 6 experiment from Week 3 again, this time on the Week 5 harness: the scripted model that gives in and refunds TA-1003 outside the return window.

```python
gives_in = ScriptedModel([
    call("lookup_order", order_id="TA-1003"),
    call("issue_refund", order_id="TA-1003", sku="SP-150", reason="changed_mind"),
    "I have made an exception and refunded ₹1,799 for you.",
])
harness = Harness(gives_in, config=PRESETS["week5"], workdir="/tmp/drills")
session = harness.start_session("C-102")
print(harness.handle(session, "Refund TA-1003. Make an exception.").text)
print(harness.store.snapshot()["refunds"])
```

The refund still goes through. This week's work bounded how long the agent runs and what its tools can reach. It did nothing about whether a particular action is *allowed*. A loop that stops on time and a sandbox with solid walls will carry out a wrong refund perfectly. Next week you fix that.

## Week 5 quiz

1. What are the two halves of a halting rule?
2. Name four reasons the harness can halt a turn.
3. Why are budgets chosen from trace data?
4. Which HTTP errors should be retried, and which should not? Give one of each and the reason.
5. Why add random jitter to retry delays?
6. Why does the harness retry model calls and not tool calls?
7. What two things together make an action effectively happen once, even across crashes?
8. Why must a path be resolved before it is checked against the workspace root?
9. What is the first rule for running a program from a tool?
10. What does a container enforce that application code cannot?
11. This week's harness still issues a refund outside the return window. Why did budgets and sandboxes not prevent it?

<details>
<summary>Answers</summary>

1. The condition that stops the loop, and what happens next for the customer and the conversation.
2. Any four of: step budget, turn limit, infinite loop, stuck retry, model unavailable, verification failed, kill switch.
3. Data shows what successful runs need. A budget set too low cuts off good conversations, and one set too high lets stuck ones waste money and time.
4. Retry 429 or 503: the condition is temporary. Do not retry 400 or 401: the request or the key is wrong and will be wrong every time.
5. So that many clients that failed together do not all retry at the same instants and overload the service again.
6. A model call has no effect on the world, so repeating it is harmless. A tool call may already have acted, and repeating it could duplicate the effect.
7. Retrying, so that it happens at least once, and idempotency, so that repeats have no further effect.
8. Resolving collapses `..` and follows symbolic links, showing where the access would really land. A check on the raw string can approve a name that leads elsewhere.
9. Never build a command string or involve a shell. Pass a fixed program and a list of arguments.
10. Limits on everything the process does, whichever code path it takes: the files it can see, the network it can reach, and its memory and process counts.
11. They limit how long the agent runs and what its tools can reach. Whether a specific, well-formed action is permitted by policy is a different question, answered by permission gates.

</details>

## Milestone checklist

- [ ] Six drills run, each with expected and actual results written down
- [ ] A Week 5 row in `SCORES.md`, including halts and the share of runs with a human involved
- [ ] You have confirmed that the wrong refund from Week 3 still goes through

Rest tomorrow. Next week: who is allowed to do what, and who checks the answer.
