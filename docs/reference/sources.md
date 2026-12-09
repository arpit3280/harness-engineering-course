# Sources and further study

## The two documents this course is built from

**The Harness Engineering Roadmap 2026.** Eleven stages, from "The Harness" to "Evaluation & Testing", with must-do topics, optional topics, and tools. Every topic is covered here. See [the roadmap, week by week](../start/roadmap.md) and the [checklist](./checklist.md).

**"Harness Engineering (Full Course)", The AI Blueprint, October 2026.** A study guide that orders seven free external courses, from a first agent loop to a harness written from scratch. Its central rule, to add a piece only after watching the agent fail without it, is the rule of this course, and its practice arc is built into the eight weeks.
[theblueprintai.substack.com/p/harness-engineering-full-course](https://theblueprintai.substack.com/p/harness-engineering-full-course)

## The seven external courses

This course is self-contained. The seven courses the study guide recommends are free, and each goes deeper on one layer. Take one when you want a second explanation or more practice on a topic.

| Course | What it adds | Pairs with |
| --- | --- | --- |
| **Hugging Face AI Agents Course, Unit 1** ([huggingface.co/learn/agents-course](https://huggingface.co/learn/agents-course)) | What an agent is, messages and chat templates, the think, act, observe loop, a first agent with a small library | Week 1 |
| **Claude Code in Action**, Anthropic Academy ([anthropic.skilljar.com/claude-code-in-action](https://anthropic.skilljar.com/claude-code-in-action)) | Using a production harness from the user's side: plan mode, compaction, `CLAUDE.md`, skills, permission modes, hooks | Weeks 2, 4 and 6 |
| **Introduction to Model Context Protocol**, Anthropic Academy ([anthropic.skilljar.com/introduction-to-model-context-protocol](https://anthropic.skilljar.com/introduction-to-model-context-protocol)) | Building MCP servers and clients in Python; tools, resources and prompts; the inspector | Week 3, Day 5 |
| **Learn Harness Engineering**, walkinglabs ([walkinglabs.github.io/learn-harness-engineering](https://walkinglabs.github.io/learn-harness-engineering)) | The repository as the agent's source of truth: instructions, state, verification, scope, session lifecycle | Weeks 4 to 6 |
| **Evaluating AI Agents**, DeepLearning.AI with Arize AI ([deeplearning.ai/courses/evaluating-ai-agents](https://www.deeplearning.ai/courses/evaluating-ai-agents)) | Tracing, evaluating each component, trajectory evaluation, experiments | Weeks 7 and 8 |
| **Building AI Agent Harnesses with Strands Agents**, AWS on Coursera ([coursera.org/learn/build-ai-agents](https://www.coursera.org/learn/build-ai-agents)) | Hooks, steering, session managers, multi-agent patterns, cloud deployment, with an SDK | Week 6 |
| **Learn Claude Code**, shareAI-lab ([github.com/shareAI-lab/learn-claude-code](https://github.com/shareAI-lab/learn-claude-code)) | A small coding-agent harness built from scratch over 17 lessons | The whole course, and the capstone |

The main difference between those and this course is the project. They are mostly about coding agents. Here you built a different kind of agent, so the ideas should carry over when you take one of them.

## Primary reading

These are the texts the lessons quote or rely on. Each is worth reading in full.

### On harnesses

- Anthropic, *Harness design for long-running application development* (March 2026). The game-maker experiment, the planner, generator and evaluator, and the removal of components as models improved. [anthropic.com/research/harness-design-long-running-apps](https://www.anthropic.com/research/harness-design-long-running-apps)
- Anthropic, *Building effective agents* (December 2024). Workflows and agents, and the advice to add complexity only when needed. [anthropic.com/engineering/building-effective-agents](https://www.anthropic.com/engineering/building-effective-agents)
- Anthropic, *Effective harnesses for long-running agents* (November 2025). Progress files and feature lists that carry work across sessions.
- Mitchell Hashimoto, *My AI Adoption Journey* (February 2026). The step called "Engineer the harness". [mitchellh.com/writing/my-ai-adoption-journey](https://mitchellh.com/writing/my-ai-adoption-journey)
- OpenAI, *Harness engineering: leveraging Codex in an agent-first world* (February 2026). A product built with no hand-written code, and what the engineers did instead.
- Birgitta Böckeler, *Harness engineering for coding agent users* (2026). Guides and sensors, computational and inferential. [martinfowler.com/articles/harness-engineering.html](https://martinfowler.com/articles/harness-engineering.html)

### On tools and context

- Anthropic, *Writing tools for agents* (2025). Fewer and broader tools, meaningful names, high-signal results.
- Anthropic, *Effective context engineering for AI agents* (2025). Context as a finite budget; compaction, note-taking, sub-agents.
- Yang and others, *SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering* (2024). [arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793)
- Chroma, *Context Rot: How Increasing Input Tokens Impacts LLM Performance* (2025). [research.trychroma.com/context-rot](https://research.trychroma.com/context-rot)
- Yao and others, *ReAct: Synergizing Reasoning and Acting in Language Models* (2022). [arxiv.org/abs/2210.03629](https://arxiv.org/abs/2210.03629)
- The Model Context Protocol documentation. [modelcontextprotocol.io](https://modelcontextprotocol.io)

### On security

- Simon Willison, *The lethal trifecta for AI agents* (June 2025). [simonwillison.net/2025/Jun/16/the-lethal-trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
- *EchoLeak: The First Real-World Zero-Click Prompt Injection Exploit in a Production LLM System* (2025). [arxiv.org/abs/2509.10540](https://arxiv.org/abs/2509.10540)
- Cymulate, *EscapeRoute*, on the path-containment flaws in the MCP filesystem server (2025). [cymulate.com/blog/cve-2025-53109-53110-escaperoute-anthropic](https://cymulate.com/blog/cve-2025-53109-53110-escaperoute-anthropic/)
- Anthropic, on sandboxing in Claude Code (2025), for the effect of a sandbox on permission prompts.

### On evaluation

- Yao and others, *τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains* (2024). The retail support benchmark and the pass^k measure. [arxiv.org/abs/2406.12045](https://arxiv.org/abs/2406.12045)
- Anthropic, *Demystifying evals for AI agents* (January 2026). Kinds of grader, capability and regression sets, reference solutions.
- OpenTelemetry, *Semantic conventions for generative AI systems*. [opentelemetry.io/docs/specs/semconv/gen-ai](https://opentelemetry.io/docs/specs/semconv/gen-ai/)

### The incidents

- *Moffatt v. Air Canada*, 2024 BCCRT 149, British Columbia Civil Resolution Tribunal.
- The Markup, *NYC's AI Chatbot Tells Businesses to Break the Law* (March 2024).
- Anthropic, *Project Vend: Can Claude run a small shop?* (2025). [anthropic.com/research/project-vend-1](https://www.anthropic.com/research/project-vend-1)
- *Mata v. Avianca, Inc.*, United States District Court, Southern District of New York (2023).
- United States Securities and Exchange Commission, order in the matter of Knight Capital Americas LLC (2013).

## How the numbers in this course were produced

Every transcript and score in the lessons comes from a real run. Unless a lesson says otherwise, the model was `qwen2.5:7b`, a small open model, running locally on a four-core CPU through Ollama's OpenAI-compatible endpoint, with the store's clock fixed at 15 March 2026. Token costs were computed at $0.10 per million input tokens and $0.40 per million output tokens, to show what the same work would cost on a small hosted model.

Each configuration was run once over the 24 tasks unless stated. As Week 8 explains, a single run of 24 tasks can move by one or two tasks between identical runs, so read small differences as noise.

The harness was tested against Ollama's endpoint. It uses only the standard Chat Completions fields, and should work with any provider that implements them, but providers differ in small ways. If yours rejects a request, [Setup](../start/setup.md) lists the usual causes.

The seven traces in `project/evals/observed/` are kept exactly as recorded. So is the one in `project/evals/observed/ablation/`, which was recorded with the gates switched off for [Week 8, Day 4](../week-8/day-4.md).
