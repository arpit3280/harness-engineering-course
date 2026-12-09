# Day 5: Tool budgets and MCP

<div class="lesson-meta">

**Stage 3: Tools & Schemas.** Covers the optional *Tool Budgets* and the technology *MCP Servers*.

**Time:** 40 minutes reading, 90 minutes practice.

</div>

## Where we are

Sahayak has ten tools. Today has two halves. The first asks how many tools an agent should have and how often it may use them. The second looks at the Model Context Protocol, the standard way to make tools usable by agents other than your own.

## Part one: tool budgets

> A **tool budget** is a limit on tool use: how many tools the model sees, how often it may call each one, and how much each may return.

Tools have three costs, and each has a budget.

### The cost of offering a tool

Every tool definition is sent on every model call. Sahayak's ten come to about 1,540 tokens, more than the six prompt layers together:

```bash
python -m sahayak prompt --preset full
```

Tokens are the smaller cost. The larger one is **choice**. Each added tool is one more thing the model can pick by mistake, and the more tools overlap, the worse it gets. Research and field reports agree that tool selection gets less reliable as the list grows, and small models degrade soonest.

Three ways to stay inside this budget:

**Fewer, broader tools.** Anthropic's guidance on writing tools for agents is to build a few that match how the work is actually done, not one per API endpoint. Instead of `get_customer`, `get_orders_for_customer` and `get_items_for_order`, Sahayak has `lookup_order`, which returns the order with its items.

**Offer only what this task could need.** A harness can show different tools in different situations. Sahayak does a simple version: tools belonging to a harness piece that is switched off are hidden.

<!-- check: project/sahayak/config.py -->
```python
    def visible_tools(self) -> tuple[str, ...]:
        hidden = set()
        if not self.retrieval:
            hidden.add("search_policy")
        if not self.memory:
            hidden.add("save_note")
        return tuple(t for t in self.tools if t not in hidden)
```

A larger system might show refund tools only in conversations that a router has classified as billing. The principle is the capability surface again: what the model cannot see, it cannot misuse.

**Every tool traces to a need.** The admission test for prompt rules applies here too. If no customer request in your diary needed a tool, do not add it.

### The cost of calling a tool

A confused model can call the same tool again and again. Each call costs a model step, and for tools with side effects each call is a risk. So every tool carries a per-turn limit:

<!-- check: project/sahayak/agent.py -->
```python
                # Only calls that ran count. A call rejected for bad arguments must not use up the budget.
                if len(session.calls(call.name, ok=True, turn=session.turn)) >= tool.max_calls_per_turn:
                    raise ToolError("tool_budget_exceeded", f"{call.name} already ran "
                                    f"{tool.max_calls_per_turn} times in this turn.", hint="Work with the results you have.")
```

The default is six. Tools that move money get tighter limits, set where they are registered: `issue_refund` and `cancel_order` allow two calls per turn, `issue_coupon` and `escalate_to_human` allow one. There is no legitimate reason to hand one conversation to a human twice in the same turn.

When the limit is reached, the model is told, with a hint about what to do. A budget that fails silently teaches nothing.

The comment in that snippet records a bug. The first version counted every *attempt*, including calls that validation had rejected. In a recorded run, a model tried to hand a customer over to a human with a summary one character too short. Validation refused it, correctly. The model fixed the summary and tried again, and was told the handover tool had "already been called 1 times in this turn". It had no way left to do the right thing. The harness had locked the door on it. You will meet this trace again in Week 7. A budget should count what was done, not what was tried.

### The cost of a result

You met this yesterday: the 3,000-character cap with a truncation notice. A result budget is a tool budget.

Week 5 adds the overall budget, the number of steps a whole turn may take. The per-tool limits here are finer-grained. They stop one tool being hammered even when the turn as a whole is within bounds.

## Part two: the Model Context Protocol

### The problem it solves

You have written ten tools as Python functions inside your own harness. Suppose the people who build Tarang's internal dashboard want their coding agent to be able to look up orders. Or you want to use Sahayak's policy search from Claude Code while you work. Each of those is a different harness, with its own way of defining tools. Without a standard, every tool has to be rewritten for every harness.

The **Model Context Protocol (MCP)** is an open standard, published by Anthropic in late 2024 and since adopted across the industry, that separates the two sides:

- An **MCP server** exposes capabilities. It knows nothing about any particular model or agent.
- An **MCP client** is part of a harness. It connects to servers, asks what they offer, and makes those offerings available to its model.

People compare it to USB: before it, every device needed its own cable for every computer.

```text
          your harness
       +---------------+
       |     model     |
       |       ^       |
       |       |       |
       |  MCP client   |
       +---------------+
          ^         ^
          |         |    list tools,
          v         v    call tool
+----------------+ +---------------+
| tarang-support | | some other    |
|  lookup_order  | | server        |
|  search_policy | |               |
+----------------+ +---------------+
            MCP servers
```

The two sides exchange JSON messages. The server can run as a local program that the client starts and talks to over standard input and output, or as a remote service over HTTP.

### What a server can offer

| Offering | What it is | Who decides to use it | Sahayak example |
| --- | --- | --- | --- |
| **Tools** | Functions the model can call | The model | `lookup_order`, `search_policy` |
| **Resources** | Data that can be read, addressed by a URI | The application or the user | The full text of a policy document |
| **Prompts** | Reusable prompt templates | The user | "Draft a reply to this complaint" |

Tools are what you have been building all week. The protocol's tool definitions are the same three things: a name, a description, and a JSON Schema.

### A server for Sahayak

This is the only place in the course that needs a package installed:

```bash
pip install "mcp>=2"
```

The server wraps two of the tools you already have. It does not reimplement them:

<!-- check: project/examples/mcp_server.py -->
```python
def context() -> ToolContext:
    # Who is signed in comes from the server's own configuration, never from a tool argument.
    customer = os.environ.get("SAHAYAK_CUSTOMER", "C-101")
    # A fresh database connection per call: the server runs tools on worker threads, and a SQLite
    # connection must stay on the thread that opened it.
    return ToolContext(Store(), customer, Session(id="mcp", customer_id=customer), HarnessConfig(), kb=kb)


def run(name: str, **args) -> dict:
    """Call one of Sahayak's existing tools. Errors come back as readable payloads, as they do in the harness."""
    try:
        return registry.tools[name].fn(context(), **args)
    except ToolError as error:
        return error.payload()


@server.tool(description=registry.tools["lookup_order"].description)
def lookup_order(order_id: str) -> dict:
    return run("lookup_order", order_id=order_id)
```

Three things carry over from this week unchanged.

**Binding.** The customer comes from the server's own configuration. There is still no `customer_id` parameter. An MCP server that accepts identity as a tool argument has put the lock on the wrong side of the door.

**Descriptions.** The server reuses the description you wrote. It matters just as much here, because some other team's model will read it with no other context.

**Error payloads.** A failure comes back as the same readable payload.

The SDK builds the JSON Schema from the function's type hints. `order_id: str` becomes a string parameter. Look at what was lost on the way: the pattern. The MCP tool accepts any string, where your registry demanded `TA-` and four digits. The tool still rejects a bad ID, because `own_order` finds nothing, but the model is no longer told the format up front. When you expose a tool through any framework, check what schema it actually publishes.

A resource, for contrast:

<!-- check: project/examples/mcp_server.py -->
```python
@server.resource("policy://{doc}", description="One policy document in full, for example policy://returns")
def policy(doc: str) -> str:
    known = {path.stem: path for path in KB_DIR.glob("*.md")}
    if doc not in known:     # the name is looked up in a fixed set, so it can never be a path
        return f"No such document. Available: {', '.join(sorted(known))}"
    return known[doc].read_text()
```

Note the lookup in a fixed set. `doc` arrives from outside. If the function built a file path from it directly, a request for `policy://../../.env` could read a file outside the policy folder. That attack is called path traversal, and Week 5 returns to it.

### Trying it

The official **MCP Inspector** is a small web interface for poking at a server by hand:

```bash
SAHAYAK_CUSTOMER=C-101 npx @modelcontextprotocol/inspector python examples/mcp_server.py
```

List the tools, call `lookup_order` with `TA-1001` and then with `TA-1010`, and read the `policy://returns` resource.

To use the server from a coding agent, add it to that tool's MCP configuration. The details differ between products, but the entry is always a command to run:

```json
{"mcpServers": {"tarang-support": {
    "command": "python", "args": ["/full/path/to/project/examples/mcp_server.py"],
    "env": {"SAHAYAK_CUSTOMER": "C-101"}}}}
```

After that you can ask your coding agent "what is Tarang's policy on late deliveries?" and watch it call your tool.

### When to use MCP, and when not

**Use it** when a capability should be available to more than one harness: several teams, several agents, or a product such as Claude Code that you do not control. Use it to consume other people's servers, such as those for GitHub, a database or a browser, instead of writing your own integration.

**Do not use it** just to connect your own harness to your own functions. Sahayak's loop calls its tools in-process. Putting a protocol and a second process between them would add latency, a new way to fail, and nothing else.

### MCP servers are part of your capability surface

Connecting a server gives your agent every tool on it. Three cautions:

**A third-party server's descriptions are untrusted text.** They are rendered into your model's prompt. A malicious or compromised server can put instructions in a tool description, an attack known as tool poisoning. Review what you connect, pin versions, and prefer servers you can read.

**Tools add up.** Connect five servers and you may have eighty tools in the prompt. The tool budget from part one applies with full force. Most clients let you enable only some of a server's tools.

**Least privilege still applies.** A server should run with the narrowest credentials that do its job. Sahayak's server is read-only on purpose: it does not expose `issue_refund`.

## Practice

### 1. Count your budget (15 minutes)

Run `python -m sahayak prompt --preset full`. Then answer from the code: which tool has the longest description? Which could lose a sentence without the model losing information? Shorten one, rerun the reference solutions to make sure nothing broke, and note the tokens saved:

```bash
python -m evals.run --model reference
```

### 2. Trip the budget (15 minutes)

Script a model that calls `search_policy` eight times with different queries, using `PRESETS["week4"]` (the first preset in which that tool is visible). On which call does the budget stop it, and what is the model told? Then set `max_calls_per_turn=1` on `lookup_order` and work out which legitimate customer request you have just broken.

### 3. Run the MCP server (40 minutes)

Install the package, start the Inspector, and exercise both tools and the resource. Then:

1. Start the server as Dev (`SAHAYAK_CUSTOMER=C-106`) and confirm he can read TA-1010 and cannot read TA-1001.
2. Add a third tool, `list_my_orders`, to the server.
3. Try to read `policy://../prompts/20_rules`. The SDK itself refuses a path like that before your function runs. Then read `policy://nonexistent` to see your own fixed-set lookup answer. Two layers, either of which would have been enough.

If you have a coding agent that supports MCP, connect the server and ask it a policy question.

### 4. Wrap something the agent guessed at (20 minutes)

Look through your failure diary for something the agent guessed because it had no way to find out. A common one: "Is the Boom Mini waterproof?" The answer is in `kb/products.md`, but before Week 4 the agent has no search. Write one new MCP tool with a short, specific description that answers that kind of question, for example `product_facts(product_name)`. Then decide: should this be a tool of its own, or is `search_policy` the better home for it?

## Check yourself

1. Name the three budgets a tool has.
2. Why does adding tools reduce reliability, beyond the token cost?
3. What are the two sides of MCP, and what does each know about the other?
4. In Sahayak's MCP server, where does the customer's identity come from, and why?
5. What is tool poisoning?
6. When is MCP the wrong choice?

<details>
<summary>Answers</summary>

1. How many tools are offered, how often each may be called in a turn, and how large a result may be.
2. Every extra tool is another option the model can choose wrongly, and overlapping tools make the choice ambiguous.
3. A server exposes tools, resources and prompts without knowing which model or agent will use them. A client, inside a harness, discovers what a server offers and makes it available to its model.
4. From the server's own configuration (an environment variable here, a login in a real system), never from a tool argument, so the model cannot ask for another customer's data.
5. Instructions hidden in a third-party server's tool descriptions, which are rendered into your model's prompt and may be obeyed.
6. When you are only connecting your own harness to your own in-process functions. The protocol adds a process boundary and latency with no benefit.

</details>

## Done when

- [ ] You know what your ten tools cost per call, and have shortened one description safely
- [ ] You have seen the per-turn budget stop a repeated call
- [ ] Your MCP server runs, serves three tools, and refuses another customer's order and a path-traversal resource
