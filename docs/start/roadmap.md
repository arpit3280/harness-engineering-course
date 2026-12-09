# The roadmap, week by week

The course covers every topic on the **Harness Engineering Roadmap 2026**: eleven stages, from a bare model to a harness you trust. The roadmap marks each topic as one of three kinds, and this page keeps those marks:

- **Must do**: the core of the stage.
- *Optional*: worth knowing; you can build a working harness without it.
- `Tools and tech`: a specific technology that implements the ideas.

Eleven stages fit into eight weeks because three weeks carry two stages each. The loop appears twice on purpose: you write a minimal one in Week 1, because nothing else can be built without it, and you give it limits in Week 5.

## Stage to lesson map

<div class="stage-map">

### 1. The Harness

| Topic | Kind | Lesson |
| --- | --- | --- |
| What a Harness Is | Must do | [Week 1, Day 1](../week-1/day-1.md) |
| Model vs Harness | Must do | [Week 1, Day 1](../week-1/day-1.md) |
| Scaffolding | Must do | [Week 1, Day 2](../week-1/day-2.md) |
| Capability Surface | Must do | [Week 1, Day 3](../week-1/day-3.md) |
| Affordances | Must do | [Week 1, Day 3](../week-1/day-3.md) |
| Thin vs Thick | Optional | [Week 1, Day 5](../week-1/day-5.md) |
| Harness vs Agent | Optional | [Week 1, Day 5](../week-1/day-5.md) |

### 2. System Prompt

| Topic | Kind | Lesson |
| --- | --- | --- |
| Role & Scope | Must do | [Week 2, Day 1](../week-2/day-1.md) |
| Standing Rules | Must do | [Week 2, Day 2](../week-2/day-2.md) |
| Refusal Rules | Must do | [Week 2, Day 3](../week-2/day-3.md) |
| Output Contract | Must do | [Week 2, Day 4](../week-2/day-4.md) |
| Prompt Layering | Must do | [Week 2, Day 5](../week-2/day-5.md) |
| Style Guides | Optional | [Week 2, Day 5](../week-2/day-5.md) |
| CLAUDE.md, AGENTS.md | Tools and tech | [Week 2, Day 5](../week-2/day-5.md) |

### 3. Tools & Schemas

| Topic | Kind | Lesson |
| --- | --- | --- |
| Tool Definitions | Must do | [Week 3, Day 1](../week-3/day-1.md) |
| Function Calling | Must do | [Week 3, Day 1](../week-3/day-1.md) |
| JSON Schemas | Must do | [Week 3, Day 2](../week-3/day-2.md) |
| Result Shaping | Must do | [Week 3, Day 3](../week-3/day-3.md) |
| Error Payloads | Must do | [Week 3, Day 4](../week-3/day-4.md) |
| Tool Naming | Must do | [Week 3, Day 4](../week-3/day-4.md) |
| Tool Budgets | Optional | [Week 3, Day 5](../week-3/day-5.md) |
| MCP Servers | Tools and tech | [Week 3, Day 5](../week-3/day-5.md) |

### 4. Context & Memory

| Topic | Kind | Lesson |
| --- | --- | --- |
| Context Window | Must do | [Week 4, Day 1](../week-4/day-1.md) |
| Retrieval | Must do | [Week 4, Day 2](../week-4/day-2.md) |
| Vector Stores | Tools and tech | [Week 4, Day 3](../week-4/day-3.md) |
| Scratchpads | Must do | [Week 4, Day 4](../week-4/day-4.md) |
| Compaction | Must do | [Week 4, Day 4](../week-4/day-4.md) |
| Memory Files | Must do | [Week 4, Day 5](../week-4/day-5.md) |
| Handoff Notes | Optional | [Week 4, Day 5](../week-4/day-5.md) |

### 5. The Agent Loop

| Topic | Kind | Lesson |
| --- | --- | --- |
| Perceive-Plan-Act | Must do | [Week 1, Day 4](../week-1/day-4.md) and [Week 5, Day 1](../week-5/day-1.md) |
| Turn Limits | Must do | [Week 5, Day 1](../week-5/day-1.md) |
| Step Budget | Must do | [Week 5, Day 1](../week-5/day-1.md) |
| Halting Rules | Must do | [Week 5, Day 1](../week-5/day-1.md) |
| Max Iterations | Optional | [Week 5, Day 1](../week-5/day-1.md) |
| Retry Policy | Must do | [Week 5, Day 2](../week-5/day-2.md) |
| Resume Points | Optional | [Week 5, Day 3](../week-5/day-3.md) |

### 6. The Environment

| Topic | Kind | Lesson |
| --- | --- | --- |
| Sandboxing | Must do | [Week 5, Day 4](../week-5/day-4.md) |
| Filesystem Scope | Must do | [Week 5, Day 4](../week-5/day-4.md) |
| Working Dir | Must do | [Week 5, Day 4](../week-5/day-4.md) |
| Network Policy | Must do | [Week 5, Day 5](../week-5/day-5.md) |
| Shell Access | Must do | [Week 5, Day 5](../week-5/day-5.md) |
| Container Images | Optional | [Week 5, Day 5](../week-5/day-5.md) |
| Dev Containers | Tools and tech | [Week 5, Day 5](../week-5/day-5.md) |

### 7. Permissions & Gates

| Topic | Kind | Lesson |
| --- | --- | --- |
| Allow and Deny | Must do | [Week 6, Day 1](../week-6/day-1.md) |
| Least Privilege | Must do | [Week 6, Day 1](../week-6/day-1.md) |
| Ask-First Rules | Must do | [Week 6, Day 2](../week-6/day-2.md) |
| Approval Gates | Must do | [Week 6, Day 2](../week-6/day-2.md) |
| Dry Runs | Optional | [Week 6, Day 2](../week-6/day-2.md) |
| Kill Switch | Must do | [Week 6, Day 3](../week-6/day-3.md) |
| Hooks | Tools and tech | [Week 6, Day 3](../week-6/day-3.md) |

### 8. Feedback & Verifiers

| Topic | Kind | Lesson |
| --- | --- | --- |
| Tests as Signal | Must do | [Week 6, Day 4](../week-6/day-4.md) |
| Linters & Types | Must do | [Week 6, Day 4](../week-6/day-4.md) |
| Reject and Retry | Must do | [Week 6, Day 4](../week-6/day-4.md) |
| Second Agent | Must do | [Week 6, Day 5](../week-6/day-5.md) |
| No Self-Grading | Must do | [Week 6, Day 5](../week-6/day-5.md) |
| Self-Critique | Optional | [Week 6, Day 5](../week-6/day-5.md) |
| Rubrics | Optional | [Week 6, Day 5](../week-6/day-5.md) |

### 9. Observability

| Topic | Kind | Lesson |
| --- | --- | --- |
| Run Traces | Must do | [Week 7, Day 1](../week-7/day-1.md) |
| Step Logs | Must do | [Week 7, Day 1](../week-7/day-1.md) |
| Token Cost | Must do | [Week 7, Day 2](../week-7/day-2.md) |
| Failure Tags | Must do | [Week 7, Day 2](../week-7/day-2.md) |
| Alerts | Optional | [Week 7, Day 2](../week-7/day-2.md) |
| Replay | Must do | [Week 7, Day 3](../week-7/day-3.md) |
| Dashboards | Tools and tech | [Week 7, Day 3](../week-7/day-3.md) |
| OpenTelemetry | Tools and tech | [Week 7, Day 3](../week-7/day-3.md) |

### 10. Failure Modes

| Topic | Kind | Lesson |
| --- | --- | --- |
| Tool Confusion | Must do | [Week 7, Day 4](../week-7/day-4.md) |
| Silent Skips | Must do | [Week 7, Day 4](../week-7/day-4.md) |
| Confident Errors | Must do | [Week 7, Day 4](../week-7/day-4.md) |
| Infinite Loops | Must do | [Week 7, Day 5](../week-7/day-5.md) |
| Stuck Retries | Must do | [Week 7, Day 5](../week-7/day-5.md) |
| Context Rot | Must do | [Week 7, Day 5](../week-7/day-5.md) |
| Goal Drift | Optional | [Week 7, Day 5](../week-7/day-5.md) |

### 11. Evaluation & Testing

| Topic | Kind | Lesson |
| --- | --- | --- |
| Golden Tasks | Must do | [Week 8, Day 1](../week-8/day-1.md) |
| Regression Sets | Must do | [Week 8, Day 2](../week-8/day-2.md) |
| Repeat Runs | Must do | [Week 8, Day 2](../week-8/day-2.md) |
| Time to Done | Must do | [Week 8, Day 3](../week-8/day-3.md) |
| Human Review Rate | Optional | [Week 8, Day 3](../week-8/day-3.md) |
| Harness Ablation | Must do | [Week 8, Day 4](../week-8/day-4.md) |
| Ship Gate | Optional | [Week 8, Day 5](../week-8/day-5.md) |
| LangSmith | Tools and tech | [Week 8, Day 5](../week-8/day-5.md) |

</div>

## How the study guide's seven courses map

The study guide from *The AI Blueprint* orders seven free external courses. This course is self-contained, but its arc follows that order, and each "do this" exercise from the guide has a counterpart here.

<div class="stack-on-phone" style="--label-2: 'Its exercise: '; --label-3: 'In this course: '">

| The guide's course | Its exercise | Where you do the equivalent |
| --- | --- | --- |
| 1. The agent loop | Draw the loop, mark what the model decides and what code runs, list three expected failures | [Week 1, Day 4](../week-1/day-4.md) and [Day 6](../week-1/day-6.md) |
| 2. The harness you already use | Write an instruction file that fixes only mistakes you saw; add one hook that runs your tests | [Week 2, Day 5](../week-2/day-5.md) and [Week 6, Day 3](../week-6/day-3.md) |
| 3. The tool layer | Wrap one thing the agent guessed at as a single MCP tool | [Week 3, Day 5](../week-3/day-5.md) |
| 4. The repo becomes the harness | Add state files and a progress log; make passing tests the only proof of "done" | [Week 4, Day 5](../week-4/day-5.md) and [Week 6, Day 4](../week-6/day-4.md) |
| 5. Tracing and scoring | Turn real failures into 10 pass-or-fail tasks and record a baseline | Every build day, then [Week 8, Days 1 and 2](../week-8/day-1.md) |
| 6. Control and orchestration | Split the work between a maker and a checker; keep the checker only if the score improves | [Week 6, Day 5](../week-6/day-5.md) |
| 7. Build the harness from scratch | Rebuild the harness as a small script of your own, with a goal gate | The whole course, and the [capstone](../week-8/day-6.md) |
| Keep deleting as models improve | Rerun with one piece off at a time; remove what no longer lowers the score | [Week 8, Day 4](../week-8/day-4.md) |

</div>

When you finish, the [roadmap checklist](../reference/checklist.md) lets you tick off every topic.
