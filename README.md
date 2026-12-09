# Harness Engineering: an 8-week, project-based course

A full course on harness engineering: everything around an AI model that decides whether an agent finishes real work. It follows the eleven stages of the Harness Engineering Roadmap 2026, from "The Harness" to "Evaluation and Testing", and teaches them by building one project that grows every week.

- **8 weeks, 48 sessions** of 2 to 3 hours: about 40 minutes of reading, the rest practice.
- **One project:** Sahayak, a customer-support agent for a fictional online audio store. It starts as a bare model that invents a 30-day return policy and ends as a harness with tools, memory, limits, permission gates, verifiers, traces and a ship gate.
- **Under $10, or free:** no frameworks and no paid services. Python's standard library plus any cheap model with tool calling, or a local model through Ollama.
- **Tested code:** every snippet in the lessons comes from the reference implementation in `project/`, which has 93 tests and 24 graded eval tasks.

## What is in this folder

```text
COURSE.md    the whole course as one document (generated from docs/)
docs/        the course: one Markdown page per session, plus orientation and reference pages.
             Also the website built from those pages (package.json and .vitepress/ live here)
project/     the companion project: the Sahayak harness, its tests, eval tasks and examples
scripts/     check_snippets.py verifies that code shown in the course matches the project;
             build_single_file.py regenerates COURSE.md
```

## Reading the course

**As a website** (recommended: navigation, search, and it reads well on a phone):

```bash
cd docs
npm install
npm run dev        # then open http://127.0.0.1:4747
```

`npm run build` produces a static site in `docs/dist/`.

**As one document:** [`COURSE.md`](COURSE.md) is all 64 pages in reading order, about 127,000 words, with links that work inside the file. It is generated: edit the pages in `docs/` and run `python3 scripts/build_single_file.py`.

**As plain Markdown pages:** start at [`docs/start/how-this-course-works.md`](docs/start/how-this-course-works.md) and follow the links. Each week has its own folder, `docs/week-1/` to `docs/week-8/`, with an overview and six day pages.

| Week | Topic | Roadmap stages |
| --- | --- | --- |
| [1](docs/week-1/index.md) | The harness | 1, and a first agent loop |
| [2](docs/week-2/index.md) | The system prompt | 2 |
| [3](docs/week-3/index.md) | Tools and schemas | 3 |
| [4](docs/week-4/index.md) | Context and memory | 4 |
| [5](docs/week-5/index.md) | The loop and the environment | 5 and 6 |
| [6](docs/week-6/index.md) | Gates and verifiers | 7 and 8 |
| [7](docs/week-7/index.md) | Observability and failure modes | 9 and 10 |
| [8](docs/week-8/index.md) | Evaluation and testing | 11 |

## Running the project

Python 3.10 or newer. Nothing to install.

```bash
cd project
python3 -m unittest discover -s tests       # 93 tests, no model needed
python3 -m evals.run --model reference      # replays each task's known-good solution: must be 100%
```

To talk to the agent, copy `.env.example` to `.env`, point it at any OpenAI-compatible endpoint, and run:

```bash
python3 -m sahayak chat --customer C-102
```

[`docs/start/setup.md`](docs/start/setup.md) covers the model options and the budget in detail. See also [`project/README.md`](project/README.md).

## Keeping the course and the code in step

Code blocks in the lessons that quote the project are marked, and one command checks that every one of them still matches the source:

```bash
python3 scripts/check_snippets.py
```

## Where the numbers come from

The transcripts and scores quoted in the lessons are from real runs, mostly of `qwen2.5:7b`, a small open model, running locally through Ollama. Seven of the recorded traces are kept in `project/evals/observed/`, and one more, from the Week 8 ablation, in `project/evals/observed/ablation/`. Details are in [`docs/reference/sources.md`](docs/reference/sources.md).
