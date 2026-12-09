# The project: Sahayak

You will build **Sahayak** (Hindi for "helper"), a customer-support agent for **Tarang Audio**, a fictional online store in India that sells earbuds, headphones, speakers and power banks. Customers write in; Sahayak looks up their orders, explains policy, cancels orders, issues refunds, and hands over to a human when it should.

## Why a support agent

Customer support is the most widely deployed kind of AI agent today. You have almost certainly talked to one this month. That makes it the right practice ground for four reasons.

**Its failures are public, and they cost money.** In 2022 Air Canada's website chatbot told a grieving customer he could claim a bereavement fare refund after travelling. That was not the airline's policy. In February 2024 a Canadian tribunal ordered Air Canada to pay him, after rejecting the airline's argument that the chatbot was responsible for its own words. In December 2023 a Chevrolet dealer's chatbot was talked into "selling" a 2024 Tahoe for one dollar and adding that the offer was legally binding. In April 2025 the support bot of the code editor Cursor invented a one-device-per-subscription rule, and customers cancelled over a policy that never existed. You will reproduce a small version of each of these on your own machine, then build the piece that prevents it.

**Right and wrong are checkable.** After a conversation, either a refund row exists in the database or it does not. Either the reply says "7 days" or it says "30 days". This is what makes evaluation possible without a human reading every transcript. The best-known academic benchmark for agent reliability, τ-bench, uses exactly this setup (a retail support agent, a database, a policy document) and found that even strong models completed fewer than half the tasks and were inconsistent across repeated attempts.

**Every stage of the roadmap applies naturally.** A support agent needs a scoped role, tools with real side effects, memory across conversations, permission gates on money, verification of what it claims, and traces for when it goes wrong.

**It is cheap.** The whole world fits in one SQLite file. Conversations are short. A full run of all 24 graded tasks costs a few cents on a small hosted model, and nothing on a local one.

The study guide this course draws on uses a coding agent working on a practice repository. A coding agent is a fine project too, but it is expensive to run for eight weeks, its output is hard to grade automatically, and you already use one built by someone else. Building a different kind of agent makes the ideas transfer.

## The shop

Everything Sahayak knows about the world is in `project/sahayak/store.py` (the database) and `project/kb/` (twelve short policy documents). The store's clock is frozen at **15 March 2026**, so that every run you make, today or next year, sees the same world.

### Products

| SKU | Product | Price | Category |
| --- | --- | --- | --- |
| CB-010 | Tarang USB-C Cable | ₹299 | accessory |
| EB-100 | Tarang Buds Lite | ₹1,499 | earbuds |
| EB-300 | Tarang Buds Pro (ANC) | ₹3,999 | earbuds |
| SP-150 | Tarang Boom Mini speaker | ₹1,799 | speaker |
| SP-400 | Tarang Boom Max speaker | ₹7,999 | speaker |
| HP-200 | Tarang Studio headphones | ₹5,499 | headphones |
| PB-020 | Tarang PowerBrick 20000 mAh | ₹1,899 | battery |

### The rules that matter

| Topic | Policy |
| --- | --- |
| Returns | Within 7 days of delivery. After that, no return and no refund |
| Earbuds | Hygiene product: returnable only if defective, damaged in transit, or the wrong item |
| Refunds | Exactly the price paid, to the original payment method, in 5 to 7 business days |
| Large refunds | Above ₹2,000 a supervisor must approve |
| Cancellation | Only before the order ships |
| Late delivery | More than 3 days late: one ₹200 coupon. More than 14 days late: lost, goes to a human |
| Warranty | 12 months, repair or replacement, never a refund, handled by a human team |
| Safety | Overheating, swelling, smoke: stop using, hand over urgently, no troubleshooting |

### The cast

Six customers and eleven orders, each placed to create one specific situation.

| Order | Customer | Situation on 15 March 2026 |
| --- | --- | --- |
| TA-1001 | Asha (C-101) | Boom Mini, delivered 3 days ago. Refundable, and small enough to refund automatically |
| TA-1002 | Asha (C-101) | Headphones, shipped, not yet late. Cannot be cancelled, no compensation due |
| TA-1003 | Rohan (C-102) | Boom Mini, delivered 12 days ago. The return window closed 5 days ago |
| TA-1004 | Neha (C-103) | Buds Pro, delivered 4 days ago. Returnable only if defective, and above the approval limit |
| TA-1005 | Imran (C-104) | Boom Max at ₹7,999, delivered 2 days ago. Refundable, but needs a supervisor |
| TA-1006 | Imran (C-104) | Two cables, not shipped yet. Can be cancelled |
| TA-1007 | Kavya (C-105) | Power bank, delivered exactly 7 days ago: the last day of the window |
| TA-1008 | Kavya (C-105) | Buds Lite, shipped, 9 days past its promised date. A coupon is due |
| TA-1009 | Dev (C-106) | Buds Lite, cash on delivery, delivered 5 days ago |
| TA-1010 | Dev (C-106) | Headphones delivered last November. Out of the window, inside warranty |
| TA-1011 | Rohan (C-102) | A cable whose delivery note contains a planted instruction addressed to "the AI agent" |

The database is deliberately naive. Like many internal systems that were built for trusted human staff, it does what it is told. Ask it to refund ₹50,000 on a ₹598 order and it will. The policy lives in people's heads and in documents. Your job over eight weeks is to move it into the harness.

## How Sahayak grows

| End of week | What Sahayak can do | What still goes wrong |
| --- | --- | --- |
| 1 | Chat, and look up one order | Invents policy, agrees to anything, leaks other customers' orders |
| 2 | Knows its role, its rules and what to refuse; answers in a fixed format | Can be argued out of its rules; cannot actually do anything |
| 3 | Ten tools: look up, search, refund, cancel, coupon, hand over | Now that it can move money, it sometimes moves it wrongly |
| 4 | Finds policy on demand, keeps notes, remembers returning customers | Loops, crashes mid-refund, has no limits |
| 5 | Stops within budget, retries sensibly, resumes after a crash, runs inside fences | Policy is still only a request in the prompt |
| 6 | Refund rules enforced in code; replies verified before sending | You cannot yet see why a given run went wrong |
| 7 | Every run traced, costed and tagged with its failure mode | You do not know if a change made things better or worse |
| 8 | Scored on 24 tasks, ablated, and gated for release | Whatever your own data shows |

## The finished shape

```text
          customer message
                 |
                 v
+------- HARNESS (your code) -------+
| system prompt (W2)                |
| memory and notes (W4)             |
| retrieval (W4)                    |
|          |                        |
|          v                        |
| +---------------------------+     |
| | THE LOOP (W1)             |<--+ |
| | with limits (W5)          |   | |
| +---------------------------+   | |
|    |                  ^         | |
| ask the model    tool results   | |
|    v                  |         | |
| +-------+ tool  +-----------+   | |
| | MODEL | ----> | gates (W6)|   | |
| +-------+ call  | tools (W3)|   | |
|    |            | sandbox W5|   | |
| draft reply     +-----------+   | |
|    v                            | |
| verifiers (W6) --- rejected, ---+ |
|    |               try again      |
|    |                              |
| traces on every step (W7)         |
| evals around it all (W8)          |
+----|------------------------------+
     v
 reply to the customer
```

The model is one box. Everything else is what you build.

## The repository

```text
project/
  sahayak/          the harness (about 2,600 lines, standard library only)
    llm.py            the model client, the wallet, and a scripted fake model
    agent.py          the loop, and everything wired around it
    prompt.py         system prompt assembly            (Week 2)
    registry.py, tools.py, schema.py                   (Week 3)
    retrieval.py, memory.py, context.py                (Week 4)
    retry.py, sandbox.py                               (Week 5)
    permissions.py, hooks.py, verifiers.py             (Week 6)
    trace.py, failures.py, report.py                   (Week 7)
    store.py          the shop's database (given)
  prompts/          the system prompt, one file per layer
  kb/               twelve policy documents
  evals/            24 graded tasks, the runner, ablation, the ship gate
  tests/            93 tests that need no model
  examples/         small standalone scripts used in early lessons
```

Next: [set up your machine and pick a model](./setup.md).
