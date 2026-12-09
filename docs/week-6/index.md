# Week 6: Gates and verifiers

<div class="lesson-meta">

**Roadmap stages 7 and 8: Permissions & Gates, and Feedback & Verifiers**

**Difficulty:** hard. This is the week where the harness stops trusting the model.

</div>

## What this week is for

At the end of Week 3 a scripted model issued a refund five days outside the return window, and every check you had built passed. At the end of Week 5 it still did. The refund policy lives in a paragraph of the prompt, and the agent's replies go to customers unread.

This week closes both gaps with code.

**Permissions and gates** stand in front of every action. Before a tool runs, code decides: allow, deny, or ask a human. The refund policy becomes a function that cannot be persuaded.

**Feedback and verifiers** stand in front of every reply. Before the customer sees a message, code checks that it has the right shape, claims nothing that did not happen, and states no figure the agent never read. When a check fails, the model is told why and tries again. A second model reviews what code cannot judge.

The model still does all the talking and all the deciding. The difference is that neither its actions nor its words reach the world unchecked.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Allow, deny and least privilege](./day-1.md) | Move the refund policy from the prompt into code |
| 2 | [Ask-first rules and dry runs](./day-2.md) | Route large refunds to a supervisor, and rehearse without acting |
| 3 | [Kill switch and hooks](./day-3.md) | Stop everything with one command, and extend the loop without editing it |
| 4 | [Tests, linters and types](./day-4.md) | Check every reply against the evidence before it is sent |
| 5 | [The second agent](./day-5.md) | Add a reviewer for what code cannot judge, and decide whether it earns its cost |
| 6 | [Build day: the full harness](./day-6.md) | Check your Week 1 predictions and score the complete harness |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- the scripted model that gives in can no longer issue the wrong refund
- a refund above ₹2,000 waits in a queue until you approve it, and the exact call you approved is the one that runs
- one command stops every running conversation
- a reply that claims an action which never happened is rejected before sending
- you have measured what a reviewing agent adds and what it costs

## The files this week

```text
sahayak/permissions.py   Days 1-3   rules, the approval queue, the kill switch
sahayak/hooks.py         Day 3      the hook bus
sahayak/verifiers.py     Days 4-5   deterministic checks, feedback, the reviewer
sahayak/agent.py         Days 3-4   where gates and verifiers attach to the loop
```

The `week6` preset is the complete harness except for one piece added in Week 7.
