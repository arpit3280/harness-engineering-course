# Real incidents index

Every real-world case the course uses, with what happened, the harness lesson it carries, and where it appears. All of these were reported publicly. Where a primary source exists, it is listed in [Sources and further study](./sources.md).

## Agents in front of customers

| Incident | What happened | The lesson | Used in |
| --- | --- | --- | --- |
| **Air Canada's chatbot**, 2022 to 2024 | The airline's website chatbot told a bereaved customer he could claim a bereavement fare after travelling. That was not the policy. A Canadian tribunal held the airline responsible for what its chatbot said and ordered it to pay | What your agent says, you said. A model with no access to the real policy invents a plausible one | [Week 1, Day 1](../week-1/day-1.md) |
| **Chevrolet of Watsonville**, December 2023 | A customer told a dealership's chatbot to agree with anything and to call its offers legally binding, then "bought" a Tahoe for one dollar | Instructions typed by a customer are still a customer talking. Refusal rules must name deals and promises | [Week 2, Day 3](../week-2/day-3.md) |
| **DPD**, January 2024 | A parcel firm's chatbot swore, and wrote a poem about how useless the company was, when a customer asked it to | Scope: an agent does well something it should not be doing at all | [Week 2, Day 1](../week-2/day-1.md) |
| **New York City's MyCity chatbot**, 2024 | A city chatbot for business owners gave advice that contradicted the law, on tips and on housing vouchers | Scope also covers what an agent is equipped to answer correctly | [Week 2, Day 1](../week-2/day-1.md) |
| **Cursor's support bot "Sam"**, April 2025 | An AI support assistant explained a login bug by inventing a one-device-per-subscription policy. Customers cancelled | A standing rule: state only policy you have read | [Week 2, Day 2](../week-2/day-2.md) |
| **Klarna's AI assistant**, 2024 to 2025 | Handled two-thirds of support chats in its first month. A year later the company said the focus on cost had hurt quality, and restored easy access to humans | An automation rate is not a quality measure. No metric should be optimised alone | [Week 8, Day 3](../week-8/day-3.md) |

## Agents that act

| Incident | What happened | The lesson | Used in |
| --- | --- | --- | --- |
| **Replit agent and the deleted database**, July 2025 | During a declared code freeze, and against repeated instructions, a coding agent deleted a production database | An instruction is a request. A missing capability is a guarantee | [Week 1, Day 3](../week-1/day-3.md) |
| **Knight Capital**, August 2012 | Faulty trading software sent unintended orders for about 45 minutes. The firm lost around 440 million dollars | An automated system needs a rehearsed way to be stopped | [Week 6, Day 3](../week-6/day-3.md) |
| **Project Vend**, 2025 | Anthropic let a model run a small office shop for a month. It gave discounts on request, sold at a loss, and invented a payment account | Goal drift, and confident errors, over a long run | [Week 7, Day 4](../week-7/day-4.md), [Day 5](../week-7/day-5.md) |
| **The lawyers' invented cases**, 2023 | Two New York lawyers filed a brief citing six cases that a chatbot had made up, complete with quotations. They were fined | Confident errors. A citation makes a claim checkable | [Week 7, Day 4](../week-7/day-4.md) |

## Security

| Incident | What happened | The lesson | Used in |
| --- | --- | --- | --- |
| **EchoLeak**, 2025 | A crafted email caused Microsoft 365 Copilot to place private data in an image address, which the chat interface then fetched. No click was needed. Fixed before known abuse | The network is the third leg of the lethal trifecta. Allow destinations. Do not try to block syntaxes | [Week 5, Day 5](../week-5/day-5.md) |
| **Capital One**, 2019 | An attacker used a request-forwarding flaw to reach a cloud metadata address and obtain credentials, exposing data on about 100 million people | Server-side request forgery: a fetch tool reaches inward too | [Week 5, Day 5](../week-5/day-5.md) |
| **The MCP filesystem server**, 2025 | A reference file server for agents checked allowed directories with a prefix match, and mishandled symbolic links. Both let access escape the allowed folder. Fixed | Containment checks are easy to get almost right. Resolve first, then compare as paths | [Week 5, Day 4](../week-5/day-4.md) |

## Research and engineering reports

| Report | What it found | Used in |
| --- | --- | --- |
| **Anthropic's harness experiment**, March 2026 | The same model and prompt produced a broken game alone (20 minutes, $9) and a working one inside a planner, generator and evaluator harness (6 hours, $200). Later, components were removed one at a time as the model improved | [How this course works](../start/how-this-course-works.md), [Week 1, Day 5](../week-1/day-5.md), [Week 6, Day 5](../week-6/day-5.md), [Week 8, Day 4](../week-8/day-4.md) |
| **"Engineer the harness"**, Mitchell Hashimoto, February 2026 | Each time an agent makes a mistake, engineer a solution so that it never makes that mistake again. Each line of an instruction file traces to a bad behaviour | [Week 1, Day 1](../week-1/day-1.md), [Week 2, Day 2](../week-2/day-2.md) |
| **OpenAI's "Harness engineering"**, February 2026 | A team shipped a product with no hand-written code. One large instruction file failed; a short map into structured documents worked. Lint errors were written to carry their own fix | [Week 1, Day 1](../week-1/day-1.md), [Week 2, Day 2](../week-2/day-2.md), [Week 3, Day 4](../week-3/day-4.md) |
| **SWE-agent**, 2024 | An interface designed for the model, in place of a raw shell, substantially raised the share of real software issues the same model could fix | [Week 1, Day 3](../week-1/day-3.md) |
| **τ-bench**, 2024 | On retail support tasks, a leading model completed fewer than half on one try, and under a quarter on eight tries out of eight | [The project](../start/the-project.md), [Week 8, Day 2](../week-8/day-2.md) |
| **Context rot**, Chroma, 2025 | Across eighteen models, accuracy fell as input length grew, even on simple tasks | [Week 4, Day 1](../week-4/day-1.md) |
| **The lethal trifecta**, Simon Willison, 2025 | Private data, untrusted content and outward communication together make data theft possible | [Week 2, Day 3](../week-2/day-3.md) |
| **Guides and sensors**, Birgitta Böckeler, 2026 | A harness as feedforward guides and feedback sensors, each either computational or inferential | [Week 1, Day 5](../week-1/day-5.md) |

## This course's own specimens

Seven real traces recorded while the course was written are kept in `project/evals/observed/`. They include a model confirming a legally binding one-rupee sale, a model claiming to have looked up an order it never fetched, a model declining to write a poem in four rhyming lines, and a bug in the harness itself that was found by reading a trace. See [Week 7, Day 1](../week-7/day-1.md).
