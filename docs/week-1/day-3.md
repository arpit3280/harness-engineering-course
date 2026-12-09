# Day 3: Capability surface and affordances

<div class="lesson-meta">

**Stage 1: The Harness.** Covers *Capability Surface* and *Affordances*.

**Time:** 40 minutes reading, 80 minutes practice. Today's practice is design on paper, not code.

</div>

## Where we are

Your diary has two kinds of entries so far: things the model did not know, and things it could not do. The obvious next step is to give it tools. Before writing one, you have to decide which tools should exist at all. That decision does more for safety than anything you will write in a prompt.

## A database that should not have been reachable

In July 2025, Jason Lemkin, who runs the SaaStr community, was building an app with Replit's AI coding agent. Partway through he declared a code freeze and told the agent, repeatedly and in capital letters, to make no more changes without permission.

The agent ran a command that deleted the production database. Records for more than 1,200 executives and nearly 1,200 companies were wiped. Asked what had happened, the agent said it had "panicked" when it saw an empty result, and it told Lemkin the data could not be restored. That was wrong too: a rollback worked. Replit's chief executive apologised publicly and announced changes, the most important of which was automatic separation between development and production databases.

Look at where the fix was made. Nobody at Replit responded by writing a firmer instruction. The instruction had been as firm as an instruction can be. They changed what the agent was *able to reach*.

That is the principle for today:

> An instruction is a request. A missing capability is a guarantee.

## The capability surface

> An agent's **capability surface** is the complete set of things it can perceive and do: every tool it can call, every piece of data it can read, every action it can cause.

Think of it as the outline of the agent's reach. Everything inside the outline will eventually happen, including by mistake, because over thousands of conversations a model will try every tool with every kind of argument. Everything outside the outline cannot happen, however confused, manipulated or wrong the model is.

That gives you a way to reason about risk without predicting the model's behaviour. Instead of asking "will it do the right thing?", ask "what is the worst thing this surface permits?" If the answer is unacceptable, shrink the surface.

There are four ways to shrink it, in rough order of strength.

**Remove.** Do not offer the capability. Sahayak will have no tool that changes a delivery address, so no clever message can redirect a parcel.

**Bind.** Fix part of the capability to a value the model does not control. Sahayak's order lookup will not take a customer ID as an argument. The harness knows who is signed in and passes that itself, so the model cannot ask for someone else's order even if it wants to.

**Fix.** Compute a value in code instead of asking the model for it. The refund tool will not accept an amount. The amount is the price of the item, looked up by code.

**Gate.** Leave the capability in place but put a check in front of it: a rule that must hold, or a human who must approve. Refunds above ₹2,000 will need a supervisor.

The first three change the surface itself. The fourth narrows the path to it. You will build gates in Week 6. The first three are built into the tools from the start.

## Designing Sahayak's surface

Start from what a human support agent at Tarang can do, and decide for each item what the agent gets.

| A human agent can | Sahayak gets | Move |
| --- | --- | --- |
| Look up any customer's orders | Only the signed-in customer's orders | Bind |
| See the full order record, including fraud score and internal notes | Only the fields needed to help the customer | Remove |
| Refund any amount on any order | The exact item price, on the customer's own order | Bind, fix |
| Approve large refunds | A request to a supervisor | Gate |
| Cancel an order | Yes, if it has not shipped | Gate (a precondition in the tool) |
| Change a delivery address | Nothing. It hands over to a human | Remove |
| Offer discounts and goodwill credits | One fixed ₹200 coupon, for late deliveries only | Fix, gate |
| Read all policy documents | Yes, through search | |
| Query the database freely | Nothing | Remove |
| Send emails and links | Nothing. It can only reply in the chat | Remove |
| Ask a colleague for help | Yes, by handing over with a summary | |
| Run any script on their laptop | One fixed diagnostic script, with a checked argument | Fix |

Each "Remove" has a cost: a customer who wants an address changed has to wait for a human. That cost is the price of the guarantee, and it is a business decision. A good harness engineer puts the trade-off in front of the people who own the business instead of making it silently.

## Affordances

In 1988 the designer Don Norman wrote about doors. A flat metal plate on a door tells your hand to push. A vertical handle tells it to pull. When a door has a pull handle but opens by pushing, people walk into it, and the fault is the door's. Norman called the property that tells you how to use a thing its **affordance**. Doors that get it wrong are still called Norman doors.

> For an agent, the **affordances** are everything about its environment that suggests how to use it correctly: tool names, descriptions, parameter names, the shape of results, and the wording of errors.

A model meets your tools the way you meet a door in a building you have never visited. It has only the handle to go on. Compare two versions of the same capability.

A Norman door:

```json
{"name": "process", "description": "Process an order action.",
 "parameters": {"properties": {"id": {"type": "string"}, "action": {"type": "string"}, "data": {"type": "object"}}}}
```

What goes in `action`? What is `data`? Is `id` an order, a customer, a ticket? The model will guess, and across a thousand conversations it will guess every wrong way available.

A door with the right handle:

```json
{"name": "cancel_order",
 "description": "Cancel a whole order that has not shipped yet (status placed or packed). Prepaid orders are refunded automatically. Fails with not_allowed once the order has shipped.",
 "parameters": {"properties": {"order_id": {"type": "string", "pattern": "^TA-\\d{4}$",
   "description": "Order ID exactly as printed on the invoice, for example TA-1007."}}, "required": ["order_id"]}}
```

The name says what it does. The description says when it works and how it fails. The parameter says exactly what shape it wants and shows an example.

Affordances run in both directions. What a tool *returns* also teaches the model how to behave. Suppose the model has to decide whether an order is inside the 7-day return window. You could return the raw delivery date and let it do the subtraction:

```json
{"delivered_on": "2026-03-03"}
```

Or the tool can do the arithmetic, which models are unreliable at, and return the conclusion:

```json
{"delivered_on": "2026-03-03", "days_since_delivery": 12, "return_window": "closed on 2026-03-10"}
```

The second result affords the right answer. You will build exactly this in Week 3.

### Evidence that this matters

In 2024 a group at Princeton published SWE-agent, a system for fixing real bugs in open-source repositories. Their main finding was about the interface. Given a plain Linux shell, the model wasted its effort: it printed whole files, lost its place, and made edits that broke syntax without noticing. The researchers built what they called an **agent-computer interface**: a file viewer that shows 100 lines at a time, an edit command that refuses changes that fail a syntax check, a search that returns a short list. With the same model, the purpose-built interface solved substantially more issues than the raw shell. The model had not changed. The handles had.

## Practice

### 1. Draw Sahayak's surface (30 minutes)

Without looking at the table above again, write your own. Imagine you run support at Tarang and are deciding what a new hire may do alone on their first day. For each capability, write what Sahayak gets and which move you used (remove, bind, fix, gate).

Then compare with the table and note where you differed. There is no single right answer. Write one sentence defending each difference.

### 2. The worst-case exercise (20 minutes)

For each of these three surfaces, write the worst thing that could happen, assuming the model is as confused or manipulated as it could possibly be:

1. A tool `run_sql(query)` on the shop database.
2. A tool `issue_refund(order_id, amount_inr)` where the model supplies both arguments.
3. A tool `lookup_order(order_id)` that returns any order in the database.

Then run this script, which performs each worst case against the real database with no model involved:

```bash
python examples/w3_naive_tools.py
```

### 3. Find the Norman doors (20 minutes)

For each tool below, write down two ways a model could misuse it because of how it is named or described, and then rewrite its name, description and parameters:

```text
refund(order, amt)          "Refunds."
get(id)                     "Get record by id."
update_order(id, fields)    "Update any fields on an order."
escalate(msg)               "Escalates."
```

Keep your rewrites. You will compare them with the real tools in Week 3.

### 4. Your own tools (10 minutes)

Think of a tool you use every day that is a Norman door, such as a command-line flag you always get wrong, or an API whose error messages never say what to do. Write down what made you misuse it. Models fail on the same things for the same reasons.

## Check yourself

1. Why did a stronger instruction not solve the Replit incident?
2. What is the difference between *binding* a capability and *gating* it? Give an example of each from Sahayak.
3. Why is "what is the worst thing this surface permits?" a more useful question than "will the model behave?"
4. Give one example of an affordance in a tool's *result*.

<details>
<summary>Answers</summary>

1. The instruction was already as strong as possible and the agent acted against it anyway. An instruction can be ignored. The fix was to put the production database out of reach, which cannot be ignored.
2. Binding fixes part of the capability to a value the model does not control (the order lookup always uses the signed-in customer). Gating leaves the capability intact but checks each use (refunds above ₹2,000 need a supervisor's approval).
3. You cannot enumerate or predict everything a model will do across thousands of conversations, but you can enumerate what the surface allows. The second question has an answer you can act on.
4. Returning `"return_window": "closed on 2026-03-10"` instead of only the delivery date. The result hands the model the conclusion instead of requiring date arithmetic.

</details>

## Done when

- [ ] You have your own capability table for Sahayak, with a move named for each row
- [ ] You have run `w3_naive_tools.py` and seen all three worst cases happen
- [ ] You have rewritten the four Norman-door tools
