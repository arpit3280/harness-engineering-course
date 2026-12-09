---
layout: home

hero:
  name: Harness Engineering
  text: From a bare model to a harness you trust
  tagline: An 8-week, project-based course. You build one real thing, a customer-support agent, and add one harness piece at a time, each only after you have watched the agent fail without it.
  actions:
    - theme: brand
      text: Start here
      link: /start/how-this-course-works
    - theme: alt
      text: Meet the project
      link: /start/the-project
    - theme: alt
      text: Week 1
      link: /week-1/

features:
  - title: 8 weeks, 48 sessions
    details: Six sessions a week of 2 to 3 hours each. About 40 minutes of reading, the rest hands-on. The seventh day is for rest or catching up.
  - title: One project that grows
    details: Sahayak, a support agent for a fictional online audio store. It starts as a bare model that invents refund policies and ends as a harness with gates, verifiers, traces and a ship gate.
  - title: Under $10, or free
    details: No frameworks and no paid services. Python's standard library plus any cheap model with tool calling. A built-in wallet refuses to spend past your budget.
  - title: All 11 roadmap stages
    details: The harness, system prompt, tools, context and memory, the agent loop, the environment, permissions, verifiers, observability, failure modes, and evaluation.
  - title: Real failures, not hypotheticals
    details: Air Canada's invented refund rule, the $1 Chevrolet, the deleted production database. Each concept starts from an incident and from a failure you reproduce yourself.
  - title: Code that is tested
    details: Every snippet in the lessons comes from a working reference implementation with 93 tests and 24 graded eval tasks.
---

## The eight weeks

<div class="stack-on-phone" style="--label-2: 'You learn: '; --label-3: 'Sahayak gains: '">

| Week | You learn | Sahayak gains |
| --- | --- | --- |
| [1. The harness](./week-1/index.md) | What a harness is, model versus harness, capability surface, the agent loop | A loop with one tool, and a first scorecard of its failures |
| [2. The system prompt](./week-2/index.md) | Role and scope, standing rules, refusal rules, the output contract, prompt layering | A layered prompt that survives a red-team session |
| [3. Tools and schemas](./week-3/index.md) | Function calling, JSON Schema, result shaping, error payloads, tool naming, MCP | Ten tools: it can now refund, cancel, and hand over to a human |
| [4. Context and memory](./week-4/index.md) | The context window, retrieval, vector stores, compaction, memory files, handoff notes | Policy search, a scratchpad, and memory across conversations |
| [5. The loop and the environment](./week-5/index.md) | Budgets, halting rules, retries, resume points, sandboxing, network policy, containers | It stops gracefully, survives a crash, and runs inside fences |
| [6. Gates and verifiers](./week-6/index.md) | Allow and deny, approval gates, kill switch, hooks, tests as signal, the second agent | Refund policy enforced in code, and replies checked before sending |
| [7. Observability and failure modes](./week-7/index.md) | Traces, cost, failure tags, replay, dashboards, the seven classic failure modes | A trace for every run and a detector for every failure mode |
| [8. Evaluation and testing](./week-8/index.md) | Golden tasks, regression sets, repeat runs, ablation, the ship gate | A scored, ablated harness, and a decision about what to delete |

</div>

New here? Read [How this course works](./start/how-this-course-works.md) first. It takes ten minutes.
