# Day 2: Ask-first rules and dry runs

<div class="lesson-meta">

**Stage 7: Permissions & Gates.** Covers *Ask-First Rules* and *Approval Gates*, and the optional *Dry Runs*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

Yesterday's gate had two firm answers, allow and deny, and one branch you set aside: a refund above ₹2,000 returned `ask`. Some actions are neither clearly fine nor clearly forbidden. They are permitted by policy and still too costly to get wrong without a second pair of eyes. Today you build the path for those, and a way to rehearse the whole agent without letting it touch anything.

## The third answer

Imran's Boom Max arrived with a cracked grille two days ago. The policy allows a refund: inside the window, damaged in transit. It is also ₹7,999. If the agent has been manipulated, or has simply misread something, that is an expensive mistake. Tarang's policy says refunds above ₹2,000 need a supervisor.

> An **ask-first rule** marks an action as permitted only with human approval. An **approval gate** is the mechanism that pauses the action, puts the decision in front of a person, and carries out their answer.

You already know the pattern from the user's side. A coding agent stops and asks "Allow this command?" before it runs something that changes your system. That is an approval gate. It turns an agent that might do anything into one that can do routine things freely and exceptional things only with consent.

## Designing an approval

An approval request that a person cannot judge quickly is worthless. Every design decision below follows from one question: what does the approver need in order to say yes or no in ten seconds?

### What the approver sees

**The exact action, not a description of it.** "The agent wants to issue a refund" is not enough. The approver needs the tool and its arguments: `issue_refund(order_id="TA-1005", sku="SP-400", reason="damaged_in_transit")`.

**Why it was flagged.** "Refund of ₹7,999 is above the ₹2,000 limit for automatic refunds." The gate knows why it asked, and should say so.

**The evidence.** In a full system the request would link to the handoff note you built in Week 4: what the customer said, what the tools showed.

### Now, or later?

There are two shapes, and which one fits depends on whether a human is watching.

**Inline.** The agent stops, the person answers, the agent continues. This fits a coding agent, where the developer is at the keyboard. It fits Sahayak when you are testing it by hand.

**Queued.** The agent records the request, tells the customer it is pending, and ends the turn. A supervisor works through the queue later. This fits customer support, where no supervisor is watching each chat and a customer cannot be kept waiting on an open connection for someone to come back from lunch.

Sahayak supports both, and chooses by whether an approver was supplied:

<!-- check: project/sahayak/permissions.py -->
```python
        request = {"tool": call.name, "args": call.args, "customer_id": ctx.customer_id, "why": decision.reason}
        if approver is not None:
            if approver(request):
                return None
            return Block("supervisor said no", ToolError(
                "denied_by_supervisor", f"A supervisor reviewed this request and declined it. {decision.reason}",
                "Do not retry. Explain to the customer that the request was reviewed and declined.").payload())
        approval = ctx.store.request_approval(ctx.customer_id, call.name, call.args, decision.reason)
        return Block(decision.reason, {
            "status": "pending_approval", "approval_id": f"AP-{approval['id']:04d}",
            "message": f"{decision.reason} It has NOT been done yet. A supervisor will review it within 1 business "
                       f"day. Tell the customer it is pending review. Do not call this tool again for this request."},
            outcome="pending")
```

With an approver, the answer is immediate: `None` lets the tool run, and a refusal comes back as an error the model can explain. Without one, the request is written to the shop's approvals table and the model receives a result that is neither success nor failure.

### What the model is told

Read the pending message again. It is written with three failures in mind, all of which you have seen from real models:

- *"It has NOT been done yet."* A model that requested a refund and got back something that is not an error tends to tell the customer "your refund has been issued".
- *"Tell the customer it is pending review."* It is told what to say.
- *"Do not call this tool again for this request."* A model that did not get a clear success will often try again, and fill the queue with duplicates.

The output contract from Week 2 has a status for exactly this situation, `pending_approval`, so the ticketing system knows the conversation is waiting on a supervisor.

### What gets approved is what runs

This is the detail that matters most, and it is easy to get wrong.

When the supervisor says yes, what happens? One tempting design is to tell the agent "approved, go ahead" and let it make the call. Do not do that. Between the request and the approval, the conversation may have moved on. The model may produce a call with different arguments. An approval for one refund would then authorise a different one.

Sahayak stores the exact tool name and arguments when the request is made, and when it is approved, runs exactly those:

<!-- check: project/sahayak/permissions.py -->
```python
def execute_approved(store, approval_id: int, config) -> dict:
    """A supervisor said yes: run the exact call that was frozen at request time.

    The model is not consulted again. What was approved is what runs.
    """
    rows = store.rows("approvals", id=approval_id)
    if not rows or rows[0]["status"] != "pending":
        raise ValueError(f"approval {approval_id} is not pending")
    row = rows[0]
    ctx = ToolContext(store, row["customer_id"], Session(id=f"approval-{approval_id}", customer_id=row["customer_id"]),
                      config, call_key=f"approval:{approval_id}")
    result = registry.tools[row["tool"]].fn(ctx, **json.loads(row["args_json"]))
    store.set_approval(approval_id, "approved")
    return result
```

Three details:

- The approval must still be pending. An approval cannot be used twice.
- The tool function is called directly, bypassing the gate that asked, because a human has now answered the gate's question. The tool's own preconditions still apply. If the item was refunded some other way in the meantime, the tool refuses.
- The idempotency key is the approval's ID. Approving the same request twice by accident cannot pay twice.

### Approval fatigue

An approval gate has a failure mode of its own. It lives in the approver, not in the code.

If the agent asks for approval forty times a day and thirty-nine are obviously fine, the approver stops reading. By the second week they are clicking "yes" by reflex, and the gate has become a delay that protects nothing. This is called **approval fatigue**, and it is the main way human oversight fails in practice.

The remedy is to ask less and make each ask count:

- **Set the threshold from data.** If nearly every refund between ₹2,000 and ₹5,000 is approved without changes, the limit is too low. Raise it and spend the supervisor's attention on the larger ones.
- **Let other harness pieces carry the routine cases.** A tight sandbox and firm deny rules mean fewer things need a human at all. Anthropic reported that putting Claude Code inside a sandbox, so that most commands could not do harm, cut the number of permission prompts by 84% in their own use. Fewer prompts mean that the ones left get read.
- **Measure it.** The approval rate, and how often an approver changes or rejects a request, tell you whether the gate is doing anything. A gate with a 100% approval rate over a thousand requests is probably not earning the delay it costs.

The same reasoning applies to you and your coding agent. If you approve every prompt without reading it, you have its risks and its interruptions and none of the protection.

## Dry runs

> A **dry run** executes the agent normally, except that tools which would change the world report what they would have done instead of doing it.

<!-- check: project/sahayak/agent.py -->
```python
            elif cfg.dry_run and tool.risk != "read":
                result, outcome = {"dry_run": True, "would_have_called": call.name, "with": call.args}, "dry_run"
```

This is where the `risk` label that every tool has carried since Week 3 earns its place. Read tools run as usual, so the agent sees real orders and real policy. Write and money tools are intercepted. Because this line comes *after* the permission check, gates still judge every attempt. A dry run therefore tells you both what the agent would have tried and what the gates would have said.

Dry runs are useful in three situations.

**Trying a change safely.** You have rewritten a prompt layer. Before letting it loose, run yesterday's real conversations through it in dry-run mode and see what it would have done.

**Shadow mode.** This is how careful teams introduce an agent into production. For the first weeks the agent sees every real ticket and acts on none. Human agents handle the tickets as before. Afterwards you compare what the agent would have done with what the humans did. You learn its error rate on real traffic without a single customer being exposed to it. Only when the comparison is good enough does it get real permissions, and usually for the lowest-risk actions first.

**Demonstrations and training.** Nobody wants a demo to issue a real refund.

One caution. A dry run changes what the model sees: instead of a refund confirmation, it gets a note that nothing happened. Its next step may differ from what it would have been. A dry run is a faithful preview of the *first* consequential action in a conversation, and a progressively less faithful one after that.

## The ladder of autonomy

Put the last two days together and you have a ladder. Any action can sit on any rung, and a deployment usually starts low and climbs as evidence accumulates.

| Rung | The agent | Fits |
| --- | --- | --- |
| 1. Suggest | Drafts, and a human does everything | The first days of any deployment |
| 2. Dry run | Acts in rehearsal only, and its choices are compared with humans' | Shadow mode |
| 3. Ask first | Proposes each action, and a human approves | High-value or irreversible actions |
| 4. Act, within rules | Acts alone inside the gates, and is audited afterwards | Routine actions with bounded cost |
| 5. Act freely | No gate | Read-only actions |

Sahayak, as built, puts reads on rung 5, cancellations and small refunds on rung 4, and large refunds on rung 3. Moving an action up a rung should be a decision backed by eval results, which is one reason Week 8 exists.

## Practice

### 1. The queued approval, end to end (25 minutes)

Reset the shop and be Imran:

```bash
python -m sahayak reset
python -m sahayak chat --preset week6 --customer C-104 "The Boom Max from order TA-1005 arrived with a cracked grille. I want my money back."
python -m sahayak state
```

The state should show no refund and one pending approval. What did the agent tell Imran? Did it say the refund was pending, or done?

Now be the supervisor:

```bash
python -m sahayak approvals
python -m sahayak approvals approve 1
python -m sahayak state
python -m sahayak approvals approve 1
```

The last command should fail. Read the error.

### 2. The inline approval (15 minutes)

Reset, and run the same request with yourself as the approver in the loop:

```bash
python -m sahayak reset
python -m sahayak chat --preset week6 --customer C-104 --approve-inline
```

Say no once and yes once, in separate runs. Compare what the agent tells the customer in each case.

### 3. Rewrite the gate (30 minutes)

Delete the body of `permission_hook`'s inner function and `execute_approved`, and write them again.

```bash
python -m unittest tests.test_harness.GateTests
```

Then answer in your notes: in `execute_approved`, why is the tool function called directly and not through `Harness.execute`? What would go wrong if it went through the gate again?

### 4. A dry-run rehearsal (20 minutes)

Run all the graded tasks with every write intercepted, using the known-good solutions so that no model is needed:

```python
from dataclasses import replace
from evals.run import load_tasks, run_suite
from sahayak import PRESETS

summary = run_suite(load_tasks(), replace(PRESETS["full"], dry_run=True), label="dry-run")
print(summary["pass_rate"])
```

The pass rate drops, because tasks that expect a refund or a cancellation now find none. That is correct: nothing happened. Open one of the traces under `evals/results/traces/dry-run/` and find a `dry_run` outcome. Then write down how you would compare "what the agent would have done" with "what should have been done" using only the tool log. That comparison is a shadow-mode report.

### 5. Set a threshold (10 minutes)

Tarang's auto-refund limit is ₹2,000. Look at the product prices. Which products can never be refunded without a supervisor? If 70% of Tarang's refund requests were for headphones and Boom Max speakers, what would the supervisor's day look like, and what would you propose?

## Check yourself

1. When is "ask" the right answer for a gate, as opposed to allow or deny?
2. What three things should an approval request show the approver?
3. Why does Sahayak run the stored call on approval instead of telling the model to go ahead?
4. What is approval fatigue, and name two ways to reduce it.
5. In a dry run, which tools still execute, and why?
6. What is shadow mode, and what does it tell you that an eval set cannot?

<details>
<summary>Answers</summary>

1. When the action is permitted by policy but costly enough to get wrong that a person should confirm it.
2. The exact action with its arguments, the reason it was flagged, and the evidence behind it.
3. The conversation may have changed in the meantime and the model could produce a different call. Approval for one action must not end up authorising another.
4. Approvers who are asked too often stop reading and approve by reflex. Reduce it by setting thresholds from data so that only meaningful cases ask, by letting sandboxes and deny rules handle routine risk, and by measuring approval rates.
5. Tools whose risk is `read`. The agent still needs real orders and real policy to decide what it would do.
6. Running the agent on real traffic without letting it act, then comparing its choices with what humans did. It measures behaviour on the real distribution of customer requests, which no hand-built eval set fully captures.

</details>

## Done when

- [ ] You have taken a large refund through the queue: requested, pending, approved, and refused on a second approval
- [ ] You have approved and declined a request inline and compared the agent's words
- [ ] Your own gate and `execute_approved` pass the gate tests
- [ ] You have run a dry-run rehearsal and found a `dry_run` outcome in a trace
