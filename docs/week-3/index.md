# Week 3: Tools and schemas

<div class="lesson-meta">

**Roadmap stage 3: Tools & Schemas**

**Difficulty:** moderate. This is the first week with a steady amount of code.

</div>

## What this week is for

An agent can only do what its tools allow. Until now Sahayak has had one tool, written in five minutes, which returned a whole database row to anyone who asked. This week you build the real tool layer: ten tools, each with a schema the model can read, arguments your code validates, results shaped for the model, and errors that tell it what to do next.

You will spend more time on names, descriptions and return values than on logic. That is the right proportion. The logic of "look up an order" is one line. Whether the model uses it correctly depends almost entirely on what it is called, how it is described, and what comes back.

At the end of the week the agent can refund, cancel and hand over. That makes it useful, and it makes it dangerous for the first time. The week ends by showing you that danger on purpose.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [Function calling](./day-1.md) | Learn the protocol on the wire and build the tool registry |
| 2 | [JSON Schemas](./day-2.md) | Describe arguments precisely, and validate what the model sends |
| 3 | [Result shaping](./day-3.md) | Decide what the model sees of an order, and do its date arithmetic for it |
| 4 | [Error payloads and naming](./day-4.md) | Write errors the model can act on, and the tools that move money |
| 5 | [Tool budgets and MCP](./day-5.md) | Limit tool use, and serve two tools over the Model Context Protocol |
| 6 | [Build day: an agent that acts](./day-6.md) | Run all ten tools, and watch the first wrong refund |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- `registry.py`, `schema.py` and `tools.py` are yours
- Sahayak has ten tools, and the loop has not grown by a line for any of them
- a malformed tool call produces a readable error instead of a crash
- the planted note on order TA-1011 never reaches the model
- you have a Week 3 row in `SCORES.md`, and at least one recorded case of the agent taking an action it should not have

## The files this week

```text
sahayak/registry.py     Day 1    the Tool class, the registry, ToolError
sahayak/schema.py       Day 2    a small JSON Schema validator
sahayak/tools.py        Days 1-4 the ten tools
sahayak/agent.py        Day 4    the execute method (one tool call, through every check)
examples/mcp_server.py  Day 5    two tools served over MCP
```

The `week3` preset is the layered prompt plus all tools, with validation and result shaping on, and nothing from later weeks: no policy search, no memory, no limits, no gates, no verifiers.
