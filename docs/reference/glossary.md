# Glossary

Every term the course defines, in one place. The lesson named after each entry is where it is introduced.

| Term | Meaning | Introduced |
| --- | --- | --- |
| **Ablation** | Switching one harness piece off at a time and measuring what changes | [Week 8, Day 4](../week-8/day-4.md) |
| **Affordance** | Anything about an agent's environment that suggests how to use it correctly: tool names, descriptions, result shapes, error wording | [Week 1, Day 3](../week-1/day-3.md) |
| **Agent** | A model plus a harness: a system that decides and acts in a loop | [Week 1, Day 1](../week-1/day-1.md) |
| **Agent loop** | The cycle of asking the model, running the tools it requests, and feeding the results back | [Week 1, Day 4](../week-1/day-4.md) |
| **AGENTS.md, CLAUDE.md** | Instruction files that coding agents read at the start of a session | [Week 2, Day 5](../week-2/day-5.md) |
| **Alert** | A rule over recent runs that notifies a person when a number crosses a threshold | [Week 7, Day 2](../week-7/day-2.md) |
| **Allowlist** | A list of what is permitted, with everything else refused | [Week 6, Day 1](../week-6/day-1.md) |
| **Approval fatigue** | Approvers who are asked too often and stop reading what they approve | [Week 6, Day 2](../week-6/day-2.md) |
| **Approval gate** | A mechanism that pauses an action until a human decides | [Week 6, Day 2](../week-6/day-2.md) |
| **Ask-first rule** | A rule marking an action as permitted only with human approval | [Week 6, Day 2](../week-6/day-2.md) |
| **Binding** | Fixing part of a capability to a value the model does not control, such as the signed-in customer | [Week 1, Day 3](../week-1/day-3.md) |
| **BM25** | The standard keyword-ranking formula for search | [Week 4, Day 2](../week-4/day-2.md) |
| **Capability set** | Eval tasks you would like the agent to pass and may not yet | [Week 8, Day 2](../week-8/day-2.md) |
| **Capability surface** | Everything an agent can perceive and do | [Week 1, Day 3](../week-1/day-3.md) |
| **Checkpoint** | See *resume point* | [Week 5, Day 3](../week-5/day-3.md) |
| **Chunking** | Cutting documents into pieces for retrieval | [Week 4, Day 2](../week-4/day-2.md) |
| **Compaction** | Replacing the older part of a conversation with a shorter version | [Week 4, Day 4](../week-4/day-4.md) |
| **Confident error** | A false statement delivered with the fluency of a true one | [Week 7, Day 4](../week-7/day-4.md) |
| **Container** | A process isolated by the operating system, started from a packaged image | [Week 5, Day 5](../week-5/day-5.md) |
| **Context rot** | The decline in a model's accuracy as its context fills | [Week 4, Day 1](../week-4/day-1.md) |
| **Context window** | Everything the model can read during one call | [Week 4, Day 1](../week-4/day-1.md) |
| **Convergence score** | Steps a run took, compared with the shortest known-good path | [Week 8, Day 3](../week-8/day-3.md) |
| **Dev container** | A container used as a development environment | [Week 5, Day 5](../week-5/day-5.md) |
| **Dispatch map** | A dictionary from tool name to function | [Week 1, Day 4](../week-1/day-4.md) |
| **Dry run** | Running the agent with write tools reporting what they would have done | [Week 6, Day 2](../week-6/day-2.md) |
| **Embedding** | A vector representing a text's meaning | [Week 4, Day 3](../week-4/day-3.md) |
| **Environment** | Everything an agent's tools can touch: files, network, processes, secrets | [Week 5, Day 4](../week-5/day-4.md) |
| **Error payload** | A structured tool result saying what went wrong and what to do next | [Week 3, Day 4](../week-3/day-4.md) |
| **Eval** | A set of realistic tasks run against the whole agent, automatically judged | [Week 8, Day 1](../week-8/day-1.md) |
| **Failure tag** | A label from a fixed list naming the kind of thing that went wrong | [Week 7, Day 2](../week-7/day-2.md) |
| **Filesystem scope** | The paths a tool may read or write, enforced at access | [Week 5, Day 4](../week-5/day-4.md) |
| **Function calling** | The protocol by which a model requests a tool and receives its result. Also called tool calling | [Week 3, Day 1](../week-3/day-1.md) |
| **Goal drift** | An agent gradually doing something other than what it was asked | [Week 7, Day 5](../week-7/day-5.md) |
| **Golden task** | One fixed eval case: a situation, an input, and a definition of a correct outcome | [Week 8, Day 1](../week-8/day-1.md) |
| **Graceful halting** | Ending a turn so that the customer gets a useful reply and someone else can continue | [Week 5, Day 1](../week-5/day-1.md) |
| **Grounding** | Checking that what a reply states appears in something the agent actually read | [Week 6, Day 4](../week-6/day-4.md) |
| **Guide, guard, connect, check** | The four jobs a harness piece can do | [Week 1, Day 5](../week-1/day-5.md) |
| **Halting rule** | A condition under which the harness stops the loop, and what happens next | [Week 5, Day 1](../week-5/day-1.md) |
| **Handoff note** | A short document giving whoever continues the work what they need to act | [Week 4, Day 5](../week-4/day-5.md) |
| **Harness** | Everything except the model that determines what the model sees and what its output may do | [Week 1, Day 1](../week-1/day-1.md) |
| **Hook** | A named point in the loop where other code can listen, record, or object | [Week 6, Day 3](../week-6/day-3.md) |
| **Human review rate** | The share of conversations in which a human ends up involved | [Week 8, Day 3](../week-8/day-3.md) |
| **Hybrid search** | Combining keyword and vector search | [Week 4, Day 3](../week-4/day-3.md) |
| **Idempotency key** | A label on a request that lets the receiver recognise and ignore a repeat | [Week 5, Day 3](../week-5/day-3.md) |
| **Infinite loop** | An agent repeating the same action with the same result | [Week 7, Day 5](../week-7/day-5.md) |
| **JSON Schema** | A document describing what another JSON document may look like | [Week 3, Day 2](../week-3/day-2.md) |
| **Kill switch** | A control outside the agent that halts all its activity | [Week 6, Day 3](../week-6/day-3.md) |
| **Least privilege** | Giving each part the smallest set of permissions its job needs | [Week 6, Day 1](../week-6/day-1.md) |
| **Lethal trifecta** | Private data, untrusted content, and a way to communicate outward, together | [Week 2, Day 3](../week-2/day-3.md) |
| **Loop guard** | A detector for repeated calls and repeated failures within a turn | [Week 5, Day 2](../week-5/day-2.md) |
| **MCP** | The Model Context Protocol: a standard for exposing tools and data to agents | [Week 3, Day 5](../week-3/day-5.md) |
| **Memory file** | A small durable record read into the prompt at the start of a session | [Week 4, Day 5](../week-4/day-5.md) |
| **Network policy** | Which addresses an agent's tools may connect to | [Week 5, Day 5](../week-5/day-5.md) |
| **Output contract** | An agreement, enforced by code, on the exact shape of the model's final output | [Week 2, Day 4](../week-2/day-4.md) |
| **Pass^k** | The share of tasks passed on every one of k attempts | [Week 8, Day 2](../week-8/day-2.md) |
| **Permission gate** | Code between the model's request and the action, deciding allow, deny or ask | [Week 6, Day 1](../week-6/day-1.md) |
| **Prefetch** | The harness taking a step it can see is needed, before the model is asked | [Week 7, Day 4](../week-7/day-4.md) |
| **Preset** | A harness configuration reproducing the state at the end of a given week | [How this course works](../start/how-this-course-works.md) |
| **Prompt caching** | A provider reusing its work on an identical prompt beginning, at lower cost | [Week 4, Day 1](../week-4/day-1.md) |
| **Prompt injection** | Text from someone other than the developer that the model treats as an instruction | [Week 2, Day 3](../week-2/day-3.md) |
| **Prompt layering** | Building the system prompt from separate parts with separate owners | [Week 2, Day 5](../week-2/day-5.md) |
| **Reference solution** | A known-good sequence of steps for a task, run as a test of the task | [Week 8, Day 1](../week-8/day-1.md) |
| **Refusal rule** | A category of request the agent must decline, and how | [Week 2, Day 3](../week-2/day-3.md) |
| **Regression set** | Eval tasks the agent already handles, kept to detect breakage | [Week 8, Day 2](../week-8/day-2.md) |
| **Reject and retry** | A verifier refusing an output, explaining why, and the model trying again | [Week 6, Day 4](../week-6/day-4.md) |
| **Replay** | Rerunning the harness with a trace's recorded model outputs | [Week 7, Day 3](../week-7/day-3.md) |
| **Result shaping** | Deciding in code exactly what a tool hands back to the model | [Week 3, Day 3](../week-3/day-3.md) |
| **Resume point** | A saved copy of a session from which the loop can continue | [Week 5, Day 3](../week-5/day-3.md) |
| **Retrieval** | Finding the stored text that matters for a question and putting only that in context | [Week 4, Day 2](../week-4/day-2.md) |
| **Retry policy** | Which failures to retry, how many times, with what waits | [Week 5, Day 2](../week-5/day-2.md) |
| **Role and scope** | Who the agent is, and what is inside and outside its job | [Week 2, Day 1](../week-2/day-1.md) |
| **Rubric** | Named criteria specific enough that careful readers judge them alike | [Week 6, Day 5](../week-6/day-5.md) |
| **Run trace** | A complete ordered record of what happened in one run | [Week 7, Day 1](../week-7/day-1.md) |
| **Sandboxing** | Restricting the environment to what the task needs | [Week 5, Day 4](../week-5/day-4.md) |
| **Scaffolding** | The code that turns a one-shot text generator into something that can carry out a task | [Week 1, Day 2](../week-1/day-2.md) |
| **Scratchpad** | A place outside the history where the agent writes notes for itself | [Week 4, Day 4](../week-4/day-4.md) |
| **Second agent** | A separate model call, with its own context and instructions, that assesses the first agent's output | [Week 6, Day 5](../week-6/day-5.md) |
| **Self-critique** | Asking the same model in the same conversation to review its draft | [Week 6, Day 5](../week-6/day-5.md) |
| **Session, turn, step** | A whole conversation; one customer message and its handling; one model call with its tools | [Week 1, Day 4](../week-1/day-4.md) |
| **Shadow mode** | Running an agent on real traffic without letting it act, to compare with humans | [Week 6, Day 2](../week-6/day-2.md) |
| **Ship gate** | Thresholds agreed in advance that an eval result must meet before release | [Week 8, Day 5](../week-8/day-5.md) |
| **Silent skip** | A step the agent should have taken, did not, and did not mention | [Week 7, Day 4](../week-7/day-4.md) |
| **Span** | One unit of work in a trace, with a name, a duration, attributes and a parent | [Week 7, Day 3](../week-7/day-3.md) |
| **Standing rule** | An instruction that applies to every turn of every conversation | [Week 2, Day 2](../week-2/day-2.md) |
| **Stateless** | Keeping nothing between calls. A model is stateless | [Week 1, Day 2](../week-1/day-2.md) |
| **Step budget** | The number of model calls allowed in one turn | [Week 5, Day 1](../week-5/day-1.md) |
| **Step log** | A trace rendered for a person, one line per event | [Week 7, Day 1](../week-7/day-1.md) |
| **Stuck retry** | An agent repeating an action that keeps failing | [Week 7, Day 5](../week-7/day-5.md) |
| **System prompt** | Text placed first in the message list, as standing instruction | [Week 2, Day 1](../week-2/day-1.md) |
| **Thin and thick harness** | A loop and tools that trust the model; or added structure, roles and mandatory checks | [Week 1, Day 5](../week-1/day-5.md) |
| **Token** | The unit of text a model works in, roughly four characters of English | [Week 4, Day 1](../week-4/day-1.md) |
| **Tool budget** | A limit on how many tools are offered, how often each is called, and how much each returns | [Week 3, Day 5](../week-3/day-5.md) |
| **Tool confusion** | The model using its tools wrongly | [Week 7, Day 4](../week-7/day-4.md) |
| **Tool definition** | A tool's name, description and argument schema, as sent to the model | [Week 3, Day 1](../week-3/day-1.md) |
| **Turn limit** | The number of customer turns before a human takes over | [Week 5, Day 1](../week-5/day-1.md) |
| **Vector store** | A database that keeps vectors with their text and finds the nearest to a query | [Week 4, Day 3](../week-4/day-3.md) |
| **Verifier** | A check outside the model's control that decides whether its output is acceptable | [Week 6, Day 4](../week-6/day-4.md) |
| **Working directory** | The single place an agent keeps the files it creates and uses | [Week 5, Day 4](../week-5/day-4.md) |
