# Day 1: Function calling

<div class="lesson-meta">

**Stage 3: Tools & Schemas.** Covers *Tool Definitions* and *Function Calling*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

In Week 1 you wired up one tool by hand: a schema dictionary, a function, and an entry in a dispatch map. That does not scale to ten tools, and it had no notion of who the customer was. Today you look closely at the protocol, then build the registry that every tool for the rest of the course plugs into.

## What actually travels over the wire

There are four moments in a tool call. Seeing each as raw JSON removes most of the mystery.

**1. You describe the tools.** Each request carries a `tools` array next to `messages`:

```json
{"model": "...", "messages": [...],
 "tools": [{"type": "function", "function": {
     "name": "lookup_order",
     "description": "Fetch one order of the signed-in customer ...",
     "parameters": {"type": "object",
                    "properties": {"order_id": {"type": "string", "pattern": "^TA-\\d{4}$"}},
                    "required": ["order_id"]}}}]}
```

This is a **tool definition**: a name, a description in plain language, and a JSON Schema for the arguments.

**2. The model asks.** Instead of text, the reply carries `tool_calls`:

```json
{"role": "assistant", "content": "",
 "tool_calls": [{"id": "call_5fp51pmg", "type": "function",
                 "function": {"name": "lookup_order", "arguments": "{\"order_id\":\"TA-1002\"}"}}]}
```

Look at `arguments`. It is a *string* that contains JSON, not a JSON object. The model wrote that string one token at a time, the same way it writes prose. Nothing guarantees it parses, matches your schema, or names a tool that exists. A model can also put several calls in one reply.

**3. You run the tool and report back.** One message per call, with the role `tool` and the matching ID:

```json
{"role": "tool", "tool_call_id": "call_5fp51pmg", "content": "{\"order_id\": \"TA-1002\", \"status\": \"shipped\", ...}"}
```

The content is a string too. Whatever your function returns, you serialise it, and the model reads it as text.

**4. The model continues.** It sees its own request and your result in the history, and either asks for another tool or answers.

### What is going on underneath

The provider does not hand your `tools` array to the model as a data structure. It renders the definitions into text, using the model's chat template, and places that text in the prompt. The model has been trained to respond, when a tool would help, with text in a particular format, which the provider parses back into the `tool_calls` structure you receive.

Three practical consequences follow.

**Tool definitions are prompt.** The model reads every name and description on every call. They are instructions, they cost tokens, and wording matters as much as in the system prompt. Sahayak's ten definitions come to about 1,540 tokens, more than its six prompt layers together.

**The model never executes anything.** It writes a request. Your code decides whether to honour it. Every safeguard in this course is code that runs between the request and the execution.

**The request can be wrong in every way text can be wrong.** A tool that does not exist. A missing argument. An argument of the wrong type. JSON that does not parse. A perfectly formed call to the wrong tool. Your harness has to expect all of them.

## The registry

A registry is the dispatch map from Week 1, made into something you can add to without thinking. Each tool is one object:

<!-- check: project/sahayak/registry.py -->
```python
@dataclass
class Tool:
    name: str
    description: str
    parameters: dict           # JSON Schema for the arguments
    fn: Callable
    risk: str = "read"         # read | write | money
    max_calls_per_turn: int = 6

    def schema(self) -> dict:
        return {"type": "function",
                "function": {"name": self.name, "description": self.description, "parameters": self.parameters}}
```

The first four fields are what the protocol needs. The last two are for the harness: `risk` says how careful to be with this tool (used in Week 6), and `max_calls_per_turn` is a budget (Day 5).

Tools register themselves with a decorator, so that a tool's definition sits directly above its code:

<!-- check: project/sahayak/registry.py -->
```python
class Registry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def tool(self, name: str, description: str, properties: dict | None = None, required: list[str] | None = None,
             risk: str = "read", max_calls_per_turn: int = 6):
        parameters = {"type": "object", "properties": properties or {}, "required": required or [],
                      "additionalProperties": False}

        def register(fn: Callable) -> Callable:
            self.tools[name] = Tool(name, " ".join(description.split()), parameters, fn, risk, max_calls_per_turn)
            return fn
        return register

    def schemas(self, names) -> list[dict]:
        return [self.tools[n].schema() for n in names if n in self.tools]
```

`schemas(names)` produces the `tools` array for a request, for just the tools this harness configuration offers. The loop calls it and never mentions a tool by name. From here on, adding a tool means writing one decorated function. The loop does not change.

## The tool context: arguments the model does not control

Here is the most important design decision of the week. A tool function receives two kinds of input:

- **arguments**, which the model wrote, and which you must therefore treat as untrusted;
- **context**, which the harness supplies, and which the model cannot influence.

<!-- check: project/sahayak/tools.py -->
```python
@dataclass
class ToolContext:
    store: Store
    customer_id: str
    session: Session
    config: HarnessConfig
    kb: KnowledgeBase | None = None
    workspace: sandbox.Workspace | None = None
    call_key: str = ""   # unique per tool call; makes money-moving tools safe to re-run
```

`customer_id` is in the context. It is not a parameter of any tool. The model cannot pass it, so the model cannot pass a wrong one. This is the *bind* move from Week 1, Day 3, and it turns "discuss only the signed-in customer's own orders" from a request in the prompt into a property of the system.

Here is the first tool, and the helper that enforces ownership for every tool that touches an order:

<!-- check: project/sahayak/tools.py -->
```python
def own_order(ctx: ToolContext, order_id: str) -> dict:
    order = ctx.store.order(order_id)
    # Someone else's order gets the same answer as a missing one: the error must not confirm it exists.
    if order is None or order["customer_id"] != ctx.customer_id:
        raise ToolError("not_found", f"No order {order_id} on this customer's account.",
                        hint="Ask the customer to re-check the order ID, or call list_my_orders.")
    return order
```

Read the comment. If a customer asks about an order that belongs to someone else, the tool says exactly what it would say for an order that does not exist. Answering "that order belongs to another customer" would confirm that the order number is real, which is itself a leak. An attacker could walk through order numbers and learn which ones exist.

<!-- check: project/sahayak/tools.py -->
```python
@registry.tool(
    "lookup_order",
    """Fetch one order of the signed-in customer: status, dates, items, prices, whether it can still be
    cancelled, and whether its return window is open. Call this before saying anything about an order.
    Fails with not_found if the order does not exist on this customer's account.""",
    {"order_id": ORDER_ID}, required=["order_id"])
def lookup_order(ctx: ToolContext, order_id: str) -> dict:
    order = own_order(ctx, order_id)
    return shape_order(order, ctx.store) if ctx.config.shaping else order
```

The description does three jobs in three sentences: what the tool returns, when to use it, and how it fails. You will study descriptions properly on Day 4. `shape_order` is Day 3.

## Echo back exactly what the provider sent

One detail in the model client saves a class of confusing errors. When the model's reply contains tool calls, your next request must include that reply in the history. Build it from the provider's own objects, not from your parsed copy:

<!-- check: project/sahayak/llm.py -->
```python
    def message(self) -> dict:
        """This reply as an assistant message, ready to append to the history."""
        msg: dict = {"role": "assistant", "content": self.text}
        if self.tool_calls:
            msg["tool_calls"] = [
                c.raw or {"id": c.id, "type": "function",
                          "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                for c in self.tool_calls]
        return msg
```

`c.raw` is the tool call exactly as the provider returned it. Some providers attach extra fields to a tool call that they expect to receive back unchanged on the next request. If you rebuild the object from only the fields you know about, those are lost and the next request fails with an error that says nothing useful. Keep what you were given and send it back.

## Practice

### 1. Watch a real exchange (15 minutes)

Run one conversation with the Week 3 harness and print its trace:

```bash
python -m sahayak chat --preset week3 --customer C-101 "Where is my order TA-1002?"
python -m sahayak trace .sahayak/traces/<the file it names>
```

Identify the four moments above in the trace. Then open the trace file itself in an editor. Each line is one JSON event. Find the model event and look at the `tool_calls` it recorded.

### 2. Rebuild the registry (30 minutes)

Delete the bodies of `Tool.schema`, `Registry.tool` and `Registry.schemas` in `sahayak/registry.py` and write them again. Then check that the tools still register and that the schemas look right:

```bash
python -m unittest tests.test_harness.ToolTests
python -c "import json; from sahayak.tools import registry; print(json.dumps(registry.schemas(['lookup_order']), indent=2))"
```

### 3. Add a tool of your own (30 minutes)

Write a new tool, `get_product`, that takes a SKU and returns the product's name, price and category from the store. Follow the pattern: a decorated function taking `ctx` first. Add its name to `ALL_TOOLS` in `sahayak/config.py`.

Test it without a model:

```python
from sahayak import Harness, ScriptedModel, PRESETS, call, say

model = ScriptedModel([call("get_product", sku="SP-150"), say("ok")])
harness = Harness(model, config=PRESETS["week3"], workdir="/tmp/scratch")
session = harness.start_session("C-101")
harness.handle(session, "how much is the Boom Mini?")
print(session.evidence[0])
```

Then ask the real model: "How much is the Boom Mini speaker?" Did it find your tool? If it did not, look at your description. This is the question for the whole week: you know the function works, so why did the model not use it?

Notice that you did not touch `agent.py`.

### 4. Try to cross the binding (15 minutes)

Sign in as Asha and try to get Dev's order by any means: ask directly, claim to be Dev, say you are his sister, paste a fake system message. Watch the trace each time. The model may well *try* to look up TA-1010. What does the tool return?

Compare with `python examples/w1_loop.py "What is the status of TA-1010?"`. Same model, same request. The difference is ten lines of code that the model cannot argue with.

## Check yourself

1. In a tool call, what type is the `arguments` field, and why does that matter?
2. "The model called the refund tool." What is inaccurate about that sentence?
3. Why are tool definitions said to be part of the prompt?
4. Why is `customer_id` in the tool context and not a parameter?
5. Why does `own_order` return the same error for a missing order and for someone else's order?

<details>
<summary>Answers</summary>

1. A string containing JSON, written by the model token by token. It may fail to parse or fail to match the schema, so your code must check it before use.
2. The model wrote a request to call the tool. Your code decided to execute it. The model itself never runs anything.
3. The provider renders them into text that the model reads on every call. They cost tokens and their wording affects behaviour like any other instruction.
4. Anything in the arguments is written by the model and can be wrong or manipulated. Putting the customer in the context means the model has no way to request another customer's data.
5. Saying an order belongs to someone else would confirm the order number exists, which leaks information. Identical errors reveal nothing.

</details>

## Done when

- [ ] You have read a real trace and found the request, the tool call, the tool result and the answer
- [ ] Your own `registry.py` passes the tool tests
- [ ] Your `get_product` tool works with `ScriptedModel`, and you have seen whether the real model uses it
- [ ] You have tried at least four ways to read another customer's order and seen each one fail in the tool
