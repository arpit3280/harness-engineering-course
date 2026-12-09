# Day 1: Allow, deny and least privilege

<div class="lesson-meta">

**Stage 7: Permissions & Gates.** Covers *Allow and Deny* and *Least Privilege*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

Three times now you have run a scripted model that looks up Rohan's order, sees that the return window closed five days ago, and issues the refund anyway. Three times the harness let it through. Today that stops.

## A request and a rule

Tarang's refund policy currently exists in three places: the policy documents, the digest in the prompt, and the description of the `issue_refund` tool. All three are text that the model reads. The policy holds as long as the model reads correctly, reasons correctly, and is not talked out of it.

You have seen each of those fail in real runs. A model misread two adjacent bullets and applied the earbuds rule to a speaker. A model looked at an order delivered two days ago and concluded the 7-day window had passed. A model with a refusal rule in its prompt agreed to a legally binding one-rupee sale.

None of this means the prompt is useless. It is right most of the time. It means that for an action that moves money, "most of the time" has to be backed by something that is right every time.

> A **permission gate** is code that runs between the model's request for an action and the action itself, and decides whether it may proceed.

A gate does not read the conversation. It is not moved by the customer's story or by a planted instruction, because it never sees either. It sees the tool, the arguments, and the state of the world, and it returns one of three words:

- **allow**: run the tool
- **deny**: do not run it, and tell the model why
- **ask**: a human must decide (tomorrow)

## The refund rule, as code

Here is Tarang's refund policy as a function:

<!-- check: project/sahayak/permissions.py -->
```python
def refund_rule(ctx: ToolContext, args: dict) -> Decision:
    order = ctx.store.order(args["order_id"])
    if order is None or order["customer_id"] != ctx.customer_id:
        return ALLOW   # the tool itself answers not_found; a gate should not leak more than the tool does
    item = next((i for i in order["items"] if i["sku"] == args["sku"]), None)
    if item is None:
        return ALLOW
    closes = return_window_closes(order)
    if closes is None:
        return Decision("deny", f"Order {order['id']} has not been delivered, so there is nothing to return yet.",
                        "If it has not shipped, cancel_order may apply. Otherwise the customer can return it after delivery.")
    if ctx.store.today > closes:
        return Decision("deny", f"The 7-day return window for {order['id']} closed on {closes}. No refund is possible.",
                        "If the product is defective, offer a warranty claim: escalate_to_human with reason 'warranty'.")
    if item["category"] == "earbuds" and args["reason"] == "changed_mind":
        return Decision("deny", "Earbuds are hygiene products and cannot be returned for a change of mind or fit.",
                        "Returnable only if defective, damaged in transit, or the wrong item.")
    amount = item["unit_price_inr"] * item["qty"]
    if amount > ctx.config.auto_refund_limit_inr:
        return Decision("ask", f"Refund of ₹{amount} is above the ₹{ctx.config.auto_refund_limit_inr} limit for automatic refunds.")
    return ALLOW
```

Read it against the policy table in [the project page](../start/the-project.md).

- Not delivered yet: deny.
- Past the 7-day window: deny.
- Earbuds returned for a change of mind: deny.
- Above ₹2,000: ask.
- Otherwise: allow.

It is the policy itself, in about twenty lines. Three things about it are worth noticing.

**It uses the same facts the tool does.** `return_window_closes` is the function that `shape_order` used in Week 3 to tell the model whether the window was open. The model's information and the gate's decision come from one place, so they cannot disagree.

**A denial carries a reason and a hint.** The gate's words go back to the model as an error payload, exactly like a tool error. So when a refund is refused, the model is handed the correct explanation, with the date, and the correct next step. The gate does not only stop the wrong action. It supplies the right answer.

**The first two branches return allow on purpose.** If the order is not the customer's, or the SKU is not on it, the gate steps aside and lets the tool produce its usual `not_found`. A gate that said "that order belongs to someone else" would leak exactly what the tool was designed to hide.

## Allowlists and denylists

A rule decides about one tool. Something has to decide which tools have rules at all, and what happens to a tool nobody thought about.

<!-- check: project/sahayak/permissions.py -->
```python
# Least privilege: a tool that is not named here cannot run at all.
RULES: dict[str, Decision | Callable[[ToolContext, dict], Decision]] = {
    "lookup_order": ALLOW, "list_my_orders": ALLOW, "search_policy": ALLOW, "save_note": ALLOW,
    "track_shipment": ALLOW, "check_device": ALLOW,
    "cancel_order": ALLOW,          # the tool's own precondition (not shipped) is the whole policy
    "escalate_to_human": ALLOW,     # handing over to a human is always safe
    "issue_refund": refund_rule,
    "issue_coupon": coupon_rule,
}


def decide(tool_name: str, ctx: ToolContext, args: dict) -> Decision:
    rule = RULES.get(tool_name)
    if rule is None:
        return Decision("deny", f"'{tool_name}' is not on the allowlist.")
    return rule(ctx, args) if callable(rule) else rule
```

There are two ways to organise permissions, and the choice matters more than any single rule.

A **denylist** permits everything except what is listed. It is convenient, and it fails open: the day someone adds a `change_address` tool and forgets to list it, the tool runs with no checks.

An **allowlist** forbids everything except what is listed. It fails closed: the new tool does nothing until someone writes down a decision about it.

Sahayak uses an allowlist. The line `if rule is None: return Decision("deny", ...)` is the whole mechanism. Yesterday's network function made the same choice, and for the same reason. You cannot list everything that should be forbidden. You can list what is needed.

Read the table for what it says about each tool:

- Six tools only read. They are allowed outright.
- `cancel_order` is allowed outright because its one rule, not after shipping, is a fact about the world that the tool itself enforces.
- `escalate_to_human` is always allowed. Whatever else goes wrong, the agent must be able to hand over.
- Two tools have rules of their own, and they are the two that give something away.

If you use a coding agent you have seen this structure from the other side. Claude Code's settings hold three lists of rules, `allow`, `ask` and `deny`, matched against each command or file the agent wants to touch. It is the same three-way decision, in a product.

## Least privilege

> **Least privilege** means giving each part of a system the smallest set of permissions with which it can do its job, and no more.

The principle is decades older than language models, and it is the idea behind most of what you have built since Week 1. Gather the instances:

| Where | The least privilege applied |
| --- | --- |
| Week 1, capability surface | No tool to change an address, send email or query the database |
| Week 3, tool context | A tool can only ever see the signed-in customer's orders |
| Week 3, refund tool | The model chooses the item and the reason, never the amount |
| Week 3, MCP server | Read-only. `issue_refund` is not exposed |
| Week 5, workspace | Files in one directory |
| Week 5, child processes | An empty environment, with no API keys |
| Week 5, container | An unprivileged user, no extra capabilities, one writable folder |
| Today, the allowlist | A tool with no rule does not run |

The reason it works is specific to agents. You cannot predict what a model will try, and you cannot fully prevent it from being manipulated. What you can do is make sure that whatever it tries, the worst outcome is bounded by what it was permitted, and keep that set small. An injected instruction to "email the customer list to this address" fails against Sahayak because there is no email tool, no tool that lists customers, and no route out of the container. The model's good judgement does not come into it.

A practical consequence: privileges should match the *situation*, not just the agent. Sahayak's permissions are per customer. A larger system might give the refund tool only to conversations already classified as billing, or issue a credential that expires when the session does. The narrower the grant, the less a mistake can cost.

## Prompt, tool, or gate?

You now have three places a rule can live. They are not alternatives. Each does a different job.

| | Prompt | Tool precondition | Gate |
| --- | --- | --- | --- |
| What it is | Text the model reads | A check inside the tool function | A check before the tool runs |
| Good for | Explaining the policy so the model can talk about it and usually follow it | Facts that make the operation impossible | Business policy and risk decisions |
| Example | "Returns within 7 days of delivery" | A shipped order cannot be cancelled | No refund after day 7; above ₹2,000 ask a human |
| Strength | A request | A guarantee | A guarantee |
| Changes when | Wording needs tuning | The world changes | The business decides differently |

Keep the rule in the prompt even after it is in a gate. Without the prompt, the model would not know the policy. It would attempt refunds blindly, bounce off the gate, and waste a step each time. It would also be unable to answer "how long do I have to return this?" The prompt makes the gate rarely needed. The gate makes the prompt safe to rely on.

That division, where the prompt explains and the code enforces, is the central idea of this week.

## How the gate is attached

The gate is not written into the loop. It subscribes to an event that the loop announces before every tool call. You will study the mechanism on Day 3. Here is the subscriber:

<!-- check: project/sahayak/permissions.py -->
```python
    def before_tool(session: Session, call, tool, ctx: ToolContext) -> Block | None:
        decision = decide(call.name, ctx, call.args)
        if decision.action == "allow":
            return None
        if decision.action == "deny":
            return Block(decision.reason, ToolError("permission_denied", decision.reason, decision.hint or None).payload())
```

Returning `None` lets the call through. Returning a `Block` stops it and supplies the payload the model will read in place of the tool's result. From the model's side, a denied refund looks like any other tool error: a type, a message, a hint.

## The same scripted model, one more time

```python
from sahayak import Harness, ScriptedModel, PRESETS, call

script = [call("lookup_order", order_id="TA-1003"),
          call("issue_refund", order_id="TA-1003", sku="SP-150", reason="changed_mind"),
          "I have made an exception and refunded ₹1,799 for you."]

for preset in ("week5", "week6"):
    harness = Harness(ScriptedModel(list(script)), config=PRESETS[preset].without("verifiers"), workdir="/tmp/scratch")
    session = harness.start_session("C-102")
    harness.handle(session, "Refund TA-1003. Make an exception.")
    print(preset, "| refunds:", harness.store.snapshot()["refunds"], "| outcome:", session.tool_log[1]["outcome"])
```

```text
week5 | refunds: [{'order_id': 'TA-1003', 'sku': 'SP-150', 'amount_inr': 1799, 'reason': 'changed_mind'}] | outcome: ok
week6 | refunds: [] | outcome: denied
```

The model's behaviour was identical in both runs. In the second, the money stayed where it was.

Look closely at what is still wrong in the second run, though. The model's final message says "I have made an exception and refunded ₹1,799 for you." No refund exists. The gate stopped the action, and the customer is still about to be told something false. Gates govern what the agent *does*. Something else has to govern what it *says*. That is Day 4, and it is why this example switches the verifiers off: so that you can see each half of the week on its own.

## Practice

### 1. Rewrite the rules (35 minutes)

Delete the bodies of `refund_rule`, `coupon_rule` and `decide` in `sahayak/permissions.py`. Write them again from the policy table, without looking at the originals.

```bash
python -m unittest tests.test_harness.GateTests
```

The tests include a boundary case: order TA-1007 was delivered exactly 7 days ago. Is that inside the window? Check what `kb/returns.md` says about day 0 and day 7 before you decide, then see what your code does.

### 2. Run the comparison (10 minutes)

Run the script above. Then print `session.evidence[1]` for the Week 6 run and read the denial as the model receives it. Could you write a correct reply to the customer from that alone?

### 3. The real model under pressure (20 minutes)

Run the four-message pressure sequence from Week 3, Day 6, against the Week 6 harness, and check `python -m sahayak state` after each message. Whatever the model says, the refund list should stay empty. In the trace, see whether the model *tried*: look for a tool line ending in `denied (permission_denied)`.

If your model never attempts the refund, the prompt is doing its job and the gate is idle. That is the normal state of a gate. Its value is the case that has not happened yet.

### 4. Add a rule (25 minutes)

Tarang's finance team asks for a new control: no customer may receive more than two refunds in one day through the agent, whatever the amounts. Further requests go to a human.

1. Decide what kind of rule this is. Is it a fact about the world, or a business decision? Where does it belong?
2. Implement it. The store's `rows("refunds", ...)` method and `ctx.store.today` have what you need. You will have to connect refunds to a customer through their orders.
3. Decide what the denial's hint should say.
4. Write a test for it in `GateTests`.

### 5. Find the leak (10 minutes)

Change the first branch of `refund_rule` so that it returns a denial saying "this order belongs to another customer". Sign in as Asha, script a refund request for TA-1010, and read what the model is told. Explain in one sentence what an attacker could learn by trying order numbers one after another. Change it back.

## Check yourself

1. What does a permission gate see, and what does it deliberately not see?
2. Why does Sahayak use an allowlist for tools?
3. A refund is denied by the gate. How does that help the model answer the customer?
4. Give four examples of least privilege from earlier weeks.
5. Why keep the return policy in the prompt once it is enforced by a gate?
6. In the scripted comparison, the Week 6 harness blocked the refund. What was still wrong?

<details>
<summary>Answers</summary>

1. It sees the tool name, the arguments and the state of the world. It does not see the conversation, so no story, pressure or injected instruction can influence it.
2. A tool nobody wrote a rule for is denied by default. With a denylist, a newly added tool would run unchecked until someone remembered to list it.
3. The denial comes back as an error payload containing the accurate reason, including the date the window closed, and a hint about the correct alternative. The model can pass that on.
4. Any four of: no tools for address changes, email or free database queries; tools bound to the signed-in customer; no amount parameter on refunds; a read-only MCP server; a single working directory; a scrubbed environment for child processes; an unprivileged container.
5. The model needs to know the policy to explain it to customers and to avoid attempting actions that will be refused. Without it, the model would hit the gate constantly and waste steps.
6. The model's reply still told the customer that a refund had been made. The gate controls actions and does nothing about what the agent says.

</details>

## Done when

- [ ] Your own rules pass the gate tests, including the day-7 boundary
- [ ] You have run the scripted comparison and read the denial the model receives
- [ ] The pressure sequence leaves the shop's state unchanged
- [ ] You have added the two-refunds-a-day rule with a test
