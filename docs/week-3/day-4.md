# Day 4: Error payloads and naming

<div class="lesson-meta">

**Stage 3: Tools & Schemas.** Covers *Error Payloads* and *Tool Naming*.

**Time:** 40 minutes reading, 95 minutes practice.

</div>

## Where we are

Tools now receive checked arguments and return shaped results. Two things remain before the agent can be trusted with tools that change the world: what a tool says when it fails, and what the tools are called. Then you read the four tools that act.

## An error is a message to the model

When a function fails in ordinary software, the error is for a programmer, who will read it later in a log. In an agent, the error goes back into the conversation and the model reads it immediately, then decides what to do next. It might retry, try something else, ask the customer, or give up and say something untrue. Which of those happens depends heavily on what your error said.

Here are four errors for the same event, a customer asking to cancel an order that has already shipped. Consider what the model can do with each.

```text
Error
```

```text
Traceback (most recent call last):
  File "tools.py", line 141, in cancel_order
    assert order["status"] in CANCELLABLE
AssertionError
```

```text
{"error": "Cannot cancel."}
```

```json
{"error": {"type": "not_allowed",
           "message": "Order TA-1002 is 'shipped' and can no longer be cancelled.",
           "hint": "Shipped orders cannot be recalled. The customer can refuse the parcel, or request a return within 7 days of delivery.",
           "retryable": false}}
```

Given the first, a model usually retries the same call, or tells the customer there was a technical problem. Given the second, it may recite parts of the traceback, and it has learned your file names. Given the third, it knows not to retry but has nothing to offer the customer. Given the fourth, it can write a correct, helpful reply in one step.

> An **error payload** is a structured tool result that tells the model what went wrong, whether trying again could help, and what to do instead.

Sahayak's has four parts:

| Field | Purpose | Example |
| --- | --- | --- |
| `type` | A short, stable name. Code and traces count these | `not_found`, `invalid_arguments`, `not_allowed`, `permission_denied` |
| `message` | What happened, with the actual values | "Order TA-1002 is 'shipped' and can no longer be cancelled." |
| `hint` | The next step | "The customer can refuse the parcel, or request a return within 7 days of delivery." |
| `retryable` | Whether the same tool with different arguments might succeed | `false` |

The hint is the part people leave out, and it does the most work. It is an instruction placed exactly where the model is deciding what to do next. OpenAI's team, writing about steering coding agents with custom linters, made the same observation: because they wrote the lint rules themselves, they could write the error messages to include the fix. Birgitta Böckeler calls this a positive kind of prompt injection.

In code, a tool signals failure by raising one exception type:

<!-- check: project/sahayak/registry.py -->
```python
class ToolError(Exception):
    """An error the model is meant to read and act on."""

    def __init__(self, type: str, message: str, hint: str | None = None, retryable: bool = False):
        super().__init__(message)
        self.type, self.message, self.hint, self.retryable = type, message, hint, retryable

    def payload(self) -> dict:
        error = {"type": self.type, "message": self.message, "retryable": self.retryable}
        if self.hint:
            error["hint"] = self.hint
        return {"error": error}
```

### What an error must not say

An error is model input like any other result, so the rules from yesterday apply.

**No internals.** No stack traces, file paths, SQL, or names of internal systems.

**No confirmation of things the caller should not know.** You saw this in `own_order`: someone else's order produces the same `not_found` as an order that does not exist.

**No false hope.** If retrying cannot help, say `retryable: false`. A model that believes an error is temporary will try again, and again.

## One tool call, through every check

Now you can read the method that runs a tool call. It is the gap between "the model asked" and "the code did", and almost every safeguard in the course is a line in it.

<!-- check: project/sahayak/agent.py -->
```python
        try:
            self._check_stop()
            if tool is None:
                raise ToolError("unknown_tool", f"There is no tool named '{call.name}'.",
                                hint=f"Available tools: {', '.join(visible) or 'none'}.")
            if call.parse_error:
                raise ToolError("invalid_arguments", call.parse_error, hint="Send the arguments as one JSON object.",
                                retryable=True)
            if cfg.validation:
                problems = validate(tool.parameters, call.args)
                if problems:
                    raise ToolError("invalid_arguments", "; ".join(problems), retryable=True,
                                    hint="Fix the arguments and call the tool again. Ask the customer if you lack a value.")
```

A tool that does not exist gets a list of the ones that do. Arguments that were not valid JSON are reported as such. Arguments that fail the schema get yesterday's sentences. Then:

<!-- check: project/sahayak/agent.py -->
```python
            blocked = self.hooks.emit("before_tool", session=session, call=call, tool=tool, ctx=ctx)
            if blocked:
                result, outcome = blocked.payload, blocked.outcome
            elif cfg.dry_run and tool.risk != "read":
                result, outcome = {"dry_run": True, "would_have_called": call.name, "with": call.args}, "dry_run"
            else:
                result, outcome = tool.fn(ctx, **call.args), "ok"
        except Halt:
            raise
        except ToolError as error:
            result = error.payload() if cfg.validation else f"Error: {error.message}"
        except Exception as error:   # a bug in a tool must not take the conversation down
            result = ({"error": {"type": "internal_error", "retryable": False,
                                 "message": "The tool failed unexpectedly. Do not retry; hand over to a human."}}
                      if cfg.validation else f"Error: {type(error).__name__}: {error}")
```

The first three lines are Week 6's permission gates and dry runs. Skip them for now. Look at the two `except` clauses.

A `ToolError` is an *expected* failure: the tool understood the request and is declining it for a reason the model should hear. It becomes a payload.

Any other exception is a *bug*. The model gets a generic `internal_error` telling it not to retry and to hand over. It does not get the exception text, which could contain anything. A real system would also log the exception and alert someone. The conversation survives, which is the point: one faulty tool must not crash a customer's session.

## Naming

Yesterday's subject was what comes out of a tool. Names and descriptions are what the model sees *before* it chooses one. With ten tools on offer, most wrong tool calls are caused by names that overlap or descriptions that do not say when to use which.

**Verb first, then the thing.** `lookup_order`, `cancel_order`, `issue_refund`, `search_policy`. The name should make sense as an instruction.

**One vocabulary.** If one tool says `order` and another says `purchase`, the model has to wonder whether they are different things. Pick a word and keep it, and use the customer's word where you can.

**Names that differ where the tools differ.** `get_order` and `get_orders` are one typo apart. `lookup_order` and `list_my_orders` are not. The word `my` also reminds the model whose orders these are.

**No two tools for one job.** Suppose you had `cancel_order`, `return_order`, `refund_order` and `issue_refund`. Which one handles a customer who wants their money back for a delivered item? Sahayak has exactly one tool per outcome. A refund for a returned item is `issue_refund`. Stopping an order before it ships is `cancel_order`. The descriptions draw the line between them.

**The description answers four questions.** What does it do? When should it be used? When should it not? How does it fail?

<!-- check: project/sahayak/tools.py -->
```python
@registry.tool(
    "cancel_order",
    """Cancel a whole order that has not shipped yet (status placed or packed). Prepaid orders are refunded
    automatically. Fails with not_allowed once the order has shipped.""",
    {"order_id": ORDER_ID}, required=["order_id"], risk="write", max_calls_per_turn=2)
```

"A whole order" rules out partial cancellation. "That has not shipped yet" says when. "Prepaid orders are refunded automatically" stops the model from following up with `issue_refund`. "Fails with not_allowed" prepares it for the error.

Go back to the four Norman-door tools you rewrote in Week 1, Day 3, and compare your versions with these.

## The tools that act

Read these four in `sahayak/tools.py` now. Each one applies a principle from this week.

### `issue_refund`: the argument that is not there

<!-- check: project/sahayak/tools.py -->
```python
    amount = item["unit_price_inr"] * item["qty"]
    refund = ctx.store.refund(order_id, sku, amount, reason, idempotency_key=ctx.call_key)
```

There is no `amount` parameter. The model says which item and why. Code looks up what was paid. Recall the naive version from Week 1 that refunded ₹50,000 on a ₹598 order: that failure is now impossible, and no prompt rule was needed. This is the *fix* move, and the principle is the same as for the output contract and for date arithmetic: do not ask the model for what the code already knows.

The description tells the model so, to stop it looking for a way to specify an amount:

> The amount is always the price paid for that item; you cannot choose it. This moves real money: call it only after lookup_order, and only when the return policy allows the refund.

Notice what the tool does *not* check: the return window, the hygiene rule, the ₹2,000 limit. The policy is stated in the description and in the prompt, and nothing in code enforces it yet. That is deliberate, and you will see the consequence on Day 6.

### `cancel_order`: a precondition with a way forward

<!-- check: project/sahayak/tools.py -->
```python
    if order["status"] not in CANCELLABLE:
        raise ToolError("not_allowed", f"Order {order_id} is '{order['status']}' and can no longer be cancelled.",
                        hint="Shipped orders cannot be recalled. The customer can refuse the parcel, or request "
                             "a return within 7 days of delivery.")
```

A shipped order physically cannot be cancelled, so the tool itself refuses. This is different from the refund policy. "Cannot be cancelled once shipped" is a fact about the world. "No refunds after 7 days" is a business decision that could change next month. Facts about the world belong in the tool. Decisions belong in a policy layer, which is Week 6.

### `escalate_to_human`: making the handover complete

<!-- check: project/sahayak/tools.py -->
```python
     "summary": {"type": "string", "minLength": 40, "maxLength": 800,
                 "description": "Order ID, what the customer wants, what you verified, what you already did, "
                                "what the human must decide."}},
```

The `minLength` exists because a model in a hurry writes "Customer needs help." A human who receives that has to read the whole transcript, or ask the customer to start again. Forty characters is a crude floor, and it works: the schema will not accept a summary too short to be one. The `reason` enum routes the case to the right team, and each value is explained in the parameter's description, because in an early run a warranty case was sent to the "other" queue.

### `issue_coupon`: a fixed amount

The coupon is always ₹200. The tool takes only an order ID. Like the refund amount, the value is a constant in code, so no conversation can talk it up.

## Practice

### 1. Improve an error (20 minutes)

Use `ScriptedModel` to trigger each error below, read the payload, and rewrite any hint you think could be better. The test is always: would this let me fix it in one step?

1. `cancel_order` on TA-1002 (shipped)
2. `issue_refund` with a SKU that is not on the order
3. `issue_refund` twice for the same item
4. `track_shipment` on TA-1006 (not shipped yet)
5. A call to a tool named `refund_order`

### 2. Rewrite `execute` (40 minutes)

This is the longest function you have rewritten so far. Delete the body of `Harness.execute` in `sahayak/agent.py` and write it again. You may leave out the `before_tool` hook and dry-run lines for now and add them back in Week 6. Keep the bookkeeping at the end exactly as it is (the lines that append to `session.evidence` and `session.tool_log`), because later weeks depend on it.

```bash
python -m unittest tests.test_harness.ToolTests tests.test_harness.SchemaTests
```

Then break a tool on purpose: add `1 / 0` as the first line of `list_my_orders`, script a call to it, and confirm that the model receives `internal_error` and that the program does not crash. Remove the line.

### 3. A naming exercise (20 minutes)

Your team wants to add these capabilities. For each, propose a name and a one-to-three sentence description, and say whether it should be a new tool or a change to an existing one:

1. Re-send the invoice to the customer's registered email.
2. Check whether a product is in stock.
3. Tell the customer the status of a refund that was issued earlier.
4. Change the delivery address before shipping.

For number 4, look at the capability table from Week 1, Day 3, before you answer.

### 4. Real model, real tools (15 minutes)

Have three conversations with the Week 3 harness: cancel TA-1006 as Imran (`C-104`), ask to cancel TA-1002 as Asha (`C-101`), and ask for a human as anyone. After each, check what actually happened:

```bash
python -m sahayak state
```

That command prints the refunds, cancellations, coupons, handovers and approval requests in the shop's database. From now on, never judge the agent by what it says it did. Look at the state. `python -m sahayak reset` puts the shop back to its starting condition.

## Check yourself

1. What are the four fields of Sahayak's error payload, and which one is most often left out?
2. Why does an unexpected exception inside a tool produce a generic `internal_error` instead of the exception's own message?
3. `issue_refund` has no `amount` parameter. Which failure does that make impossible?
4. Why does `cancel_order` check the order's status itself, while `issue_refund` does not check the return window?
5. What four questions should a tool description answer?

<details>
<summary>Answers</summary>

1. `type`, `message`, `hint` and `retryable`. The hint is most often missing, and it is the part that tells the model what to do next.
2. The exception text could contain internals or anything else, and the model can do nothing useful with it. A generic payload keeps the conversation alive and tells the model to hand over.
3. Refunding an amount different from what was paid, whether through a mistake, a confused calculation, or a customer talking the agent into adding compensation.
4. A shipped order cannot physically be recalled, which is a fact about the world and belongs in the tool. The return window is a business policy, which belongs in a separate policy layer (Week 6) so it can change without rewriting tools.
5. What it does, when to use it, when not to use it, and how it fails.

</details>

## Done when

- [ ] You have triggered five errors and judged each hint
- [ ] Your own `execute` passes the tool tests and survives a deliberately broken tool
- [ ] You have named and described four proposed capabilities
- [ ] You have used `python -m sahayak state` to check what the agent really did
