# Week 4: Context and memory

<div class="lesson-meta">

**Roadmap stage 4: Context & Memory**

**Difficulty:** moderate. Some arithmetic, one classic search algorithm, and careful handling of message lists.

</div>

## What this week is for

Everything the model knows during a step is what is in its context window at that moment: the prompt, the tool definitions, the conversation so far, and the results of earlier tools. Nothing else exists for it. This week is about managing that space on purpose.

Three problems drive the week. The agent knows only the eight policy facts in its digest, and Tarang has twelve documents. A long conversation costs more with every turn and eventually loses its own beginning. And a customer who comes back next week is a stranger.

The answers are four techniques, each a different way to put the right thing in front of the model at the right moment: **retrieve** what is relevant, **write down** what must not be lost, **compress** what is old, and **remember** across conversations.

## The week at a glance

| Day | Lesson | You will |
| --- | --- | --- |
| 1 | [The context window](./day-1.md) | Measure what is in the window and what it costs |
| 2 | [Retrieval](./day-2.md) | Build policy search with BM25, and test the search by itself |
| 3 | [Vector stores](./day-3.md) | Search by meaning, and decide whether Sahayak needs it |
| 4 | [Scratchpads and compaction](./day-4.md) | Let the agent take notes, and shrink a long history safely |
| 5 | [Memory files and handoff notes](./day-5.md) | Carry knowledge across conversations and across people |
| 6 | [Build day: the long conversation](./day-6.md) | Score the week on a four-turn task and a returning customer |
| 7 | Rest or catch up | |

## Milestone

By the end of the week:

- `retrieval.py`, `context.py` and `memory.py` are yours
- Sahayak can answer from any of the twelve policy documents, and says where the answer came from
- a conversation that outgrows its budget is compacted without breaking the message history
- a customer who returns is recognised from a memory file
- every handover to a human carries a note the human can act on without reading the transcript

## The files this week

```text
sahayak/context.py      Days 1, 4   token estimates, clearing old results, compaction
sahayak/retrieval.py    Days 2, 3   chunking, BM25, a vector index, hybrid search
sahayak/memory.py       Day 5       customer memory files, session digests, handoff notes
sahayak/tools.py        Days 2, 4   search_policy and save_note
```

The `week4` preset adds policy search, the scratchpad, customer memory and compaction to last week's harness.
