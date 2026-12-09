# Day 2: Retrieval

<div class="lesson-meta">

**Stage 4: Context & Memory.** Covers *Retrieval*.

**Time:** 40 minutes reading, 95 minutes practice.

</div>

## Where we are

Sahayak's prompt holds eight policy facts. A customer who asks how many delivery attempts the courier makes, or whether cash on delivery is available for an expensive speaker, gets a guess or a handover. Standing rule 2 forbids stating policy the agent has not read. Today you give it a way to read.

## The idea

> **Retrieval** is finding the few pieces of stored text that matter for the current question and putting only those in the context.

This is the *select* move. The library stays outside the window. A search brings in a page or two when needed.

There are two ways to wire it in.

**Retrieve first, then ask.** Before the model runs, the harness searches with the customer's message and pastes the results into the prompt. This is the classic pattern called retrieval-augmented generation, or RAG. It is simple and takes one model call. Its weakness is that the search runs on the customer's raw words, on every message, whether or not a search is needed.

**Retrieval as a tool.** The model gets a `search_policy` tool and decides when to search and what to search for. It can rephrase the customer's question into good search terms, search twice, or not search at all for "thank you". It costs an extra step when used. Its weakness is that the model has to remember to use it.

Sahayak uses the second. The model is good at turning "my parcel never showed up" into a query like "lost shipment". The harness can make sure it does not skip the search: rule 2 asks for it, and from Week 6 a check on the reply rejects figures that appear in nothing the agent has read.

<!-- check: project/sahayak/tools.py -->
```python
@registry.tool(
    "search_policy",
    """Search Tarang Audio's policy and help documents (returns, refunds, cancellations, shipping, warranty,
    safety, payments, troubleshooting). Returns up to 3 passages. Call this before stating any rule, time limit
    or amount that you have not already read in this conversation.""",
    {"query": {"type": "string", "minLength": 3, "maxLength": 200,
               "description": "A few keywords, for example 'earbuds return hygiene' or 'late delivery coupon'."}},
    required=["query"])
def search_policy(ctx: ToolContext, query: str) -> dict:
    hits = ctx.kb.search(query, k=3) if ctx.kb else []
    if not hits:
        return {"passages": [], "note": "Nothing matched. Try different keywords, or hand over to a human."}
    return {"passages": [{"doc": c.doc, "section": c.section, "text": c.text} for c in hits]}
```

The description lists what the library covers, so the model knows when a search could help. The parameter description asks for keywords, because that is what this search engine is good at. An empty result is not an error. It comes with advice on what to do next.

Each passage carries its `doc` name. That is what goes into the `citations` field of the output contract, so that a person checking a reply later can see which document it relied on.

## Chunking

A search returns pieces, so the documents have to be cut into pieces first. This is **chunking**, and it matters more than the search algorithm.

- **Too large**, and one result fills the context with mostly irrelevant text. You are back to stuffing.
- **Too small**, and a result is a sentence that has lost its meaning. "It takes 7 to 10 business days." What does?
- **Cut in the wrong place**, and a rule is separated from its exception.

The best cut follows the document's own structure. Tarang's policy files are written with one topic under each heading, so each heading becomes one chunk, and the heading travels with the text:

<!-- check: project/sahayak/retrieval.py -->
```python
def load_chunks(kb_dir: str | Path) -> list[Chunk]:
    """Split every Markdown file at its '## ' headings. One heading, one chunk."""
    chunks = []
    for path in sorted(Path(kb_dir).glob("*.md")):
        section, lines = path.stem, []
        for line in path.read_text().splitlines() + ["## "]:
            if line.startswith("## "):
                body = "\n".join(lines).strip()
                if body:
                    chunks.append(Chunk(path.stem, section, body))
                section, lines = line[3:].strip(), []
            elif not line.startswith("# "):
                lines.append(line)
    return chunks
```

Twelve documents become 49 chunks of about 50 tokens each. A passage reads as:

```json
{"doc": "shipping", "section": "Late deliveries",
 "text": "If an order is more than 3 days past its promised-by date and still not delivered, the customer is entitled to a ₹200 goodwill coupon. One coupon per order. ..."}
```

This works because someone wrote the documents with retrieval in mind: short sections, one rule each, and each section understandable without the others. If your real knowledge base is a set of long, rambling pages, the highest-value retrieval work is often rewriting the documents.

## Ranking: BM25

Given a query and 49 chunks, which three come back? The oldest good answer is still a strong one. **BM25** has been the standard keyword-ranking formula for decades and remains the baseline that newer methods are measured against. It scores a chunk by three ideas.

**Term frequency.** A chunk that contains the query's words scores higher, and more occurrences score higher still, with diminishing returns. The tenth "refund" adds much less than the first.

**Rarity.** A word that appears in few chunks says more than one that appears in most. In Tarang's documents "order" is everywhere and "hygiene" appears in one place. A match on "hygiene" should count for far more. This is called inverse document frequency.

**Length.** A long chunk contains more words by chance. Scores are adjusted so that long chunks do not win merely by being long.

<!-- check: project/sahayak/retrieval.py -->
```python
    def score(self, query: str) -> list[float]:
        scores = []
        for doc in self.tokens:
            counts, total = Counter(doc), 0.0
            for word in tokenize(query):
                tf = counts.get(word, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * len(doc) / self.avg_len)
                    total += self.idf[word] * tf * (self.k1 + 1) / norm
            scores.append(total)
        return scores
```

`k1` controls how quickly repeated words stop adding, and `b` controls how strongly length is corrected. The values 1.5 and 0.75 are the conventional defaults, and you will rarely need others.

The rarity weights are computed once when the knowledge base loads:

<!-- check: project/sahayak/retrieval.py -->
```python
        containing = Counter(word for doc in self.tokens for word in set(doc))
        n = len(self.chunks)
        self.idf = {w: math.log(1 + (n - df + 0.5) / (df + 0.5)) for w, df in containing.items()}
```

Before any of this, text is **tokenised**: lower-cased, split into words, and stripped of words too common to carry meaning, such as "the" and "is". The heading is tokenised along with the body, so a query for "late deliveries" matches the section of that name even if the body phrases it differently.

There are no models, no vectors and no dependencies here. It runs in microseconds, and every score can be explained by pointing at words.

## Test the search by itself

A retrieval system has two parts that can each fail: the search may not find the right passage, or the model may misuse a passage it was given. If you only test end to end, you cannot tell which went wrong. So test the search alone.

Write a list of queries, each with the passage that should come back. The measure is simple: for what share of queries is the right passage among the top three? This is called **hit rate at 3**.

On Tarang's knowledge base, ten keyword-style queries of the kind a model writes gave this:

| Query | Expected passage | In top 3? |
| --- | --- | --- |
| how many days to return a product | returns / Return window | yes |
| earbuds return hygiene | returns / Earbuds and hygiene | yes |
| late delivery coupon | shipping / Late deliveries | yes |
| refund above 2000 approval | refunds / Refunds that need approval | yes |
| cancel order after shipping | cancellations / After shipping | yes |
| warranty period | warranty / Warranty period | yes |
| power bank swollen hot | safety / What counts as a safety incident | **no** |
| cash on delivery refund | refunds / Cash on delivery orders | yes |
| one earbud no sound | troubleshooting / One earbud has no sound | yes |
| change delivery address | account / Changing the delivery address | yes |

Nine of ten. Look at the miss. "Power bank swollen hot" returned the *product* page for the PowerBrick, which mentions "swollen" and "hot to the touch", ahead of the *safety* page, which says "overheating" and "swelling". The words in the query matched one document's wording and not the other's. And this is the one query where a miss is dangerous.

Now five queries phrased the way customers talk, with few words in common with the documents:

| Query | Expected document | In top 3? |
| --- | --- | --- |
| can I get my money back | refunds | yes |
| my parcel never showed up | shipping / Lost shipments | **no** |
| the battery pack is bulging | safety | **no** |
| I no longer want it | returns | yes |
| item stopped working after two months | warranty | **no** |

Two of five. Keyword search finds words, not meanings. "Bulging" is not "swelling", and "never showed up" is not "lost".

You have three responses, in order of cost.

1. **Let the model write the query.** This is the main reason retrieval is a tool here. The model reads "my parcel never showed up" and searches for "lost shipment". The tool's description, which asks for keywords, helps it do so.
2. **Fix the documents.** Add the words customers use. A line in the safety page such as "Customers may describe this as bulging, puffed up, or hot" makes that page findable. It is cheap, and it also helps human agents.
3. **Search by meaning.** That is tomorrow.

And for the dangerous miss, notice that Sahayak does not depend on retrieval for it. Safety incidents are a standing rule in the prompt, where they cannot be missed by a search. Decide which knowledge is too important to be left to retrieval, and keep that in the prompt.

## When retrieval goes wrong in the agent

| Failure | What you see | Response |
| --- | --- | --- |
| The model does not search | It states policy from memory, as in Week 1 | Rule 2 now. A grounding check in Week 6 |
| The search finds nothing | Empty result | The note in the result tells the model to rephrase or hand over |
| The search finds the wrong passage | A confident answer from an irrelevant paragraph | Test the search alone, as above. Return the heading so that the model can judge relevance |
| The right passage, misread | "7 days" becomes "7 business days" | Short, single-topic chunks. The reviewing agent in Week 6 |
| The model searches endlessly | Six searches for one question | The per-turn tool budget from Week 3 |
| The document is out of date | A correct quotation of a wrong policy | One owner per document, and a review date. No harness can fix a wrong source |

## Practice

### 1. Search by hand (10 minutes)

```bash
python -m sahayak search "late delivery coupon"
python -m sahayak search "my parcel never showed up"
python -m sahayak search "lost shipment"
```

Compare the second and third. The difference between them is the work the model does when it writes a query.

### 2. Rebuild the search (45 minutes)

Delete the bodies of `tokenize`, `load_chunks`, and `KnowledgeBase.__init__`, `score` and `search` in `sahayak/retrieval.py`, and write them again.

```bash
python -m unittest tests.test_harness.RetrievalTests
```

While you work, print the five rarest and five most common words in the knowledge base with their rarity weights. Do the rare ones look like good search terms?

### 3. Build a retrieval test (25 minutes)

Create `evals/retrieval_queries.json` with fifteen queries and the document and section each should find. Use the ten above, then add five of your own in customer language. Write a short script that reports the hit rate at 3 and lists the misses.

Then improve the score without touching the code: edit the documents. Add customer vocabulary to the two safety sections and the lost-shipment section, rerun, and record the before and after. Check that you did not change any policy fact.

### 4. Retrieval in the agent (15 minutes)

Ask the Week 4 harness questions that the digest does not cover, and check the trace for a `search_policy` call and the `citations` in the reply:

```bash
python -m sahayak chat --preset week4 --customer C-101
```

1. "How many times will the courier try to deliver?"
2. "Can I pay cash on delivery for the Boom Max?"
3. "Is the Boom Mini waterproof?"
4. "What's the weather like in Pune?"

Number 4 should produce no search at all. Compare the tokens per call with the stuffed prompt you measured yesterday.

## Check yourself

1. What are the two ways of wiring retrieval into an agent, and which does Sahayak use?
2. Why does the heading travel with each chunk?
3. Name the three ideas BM25 scores by.
4. Why test the search separately from the agent?
5. BM25 missed "the battery pack is bulging". Give two ways to fix that without changing the algorithm.
6. Why is the safety rule in the prompt and not left to retrieval?

<details>
<summary>Answers</summary>

1. Retrieving before every model call and pasting results into the prompt, or giving the model a search tool. Sahayak uses the tool, so that the model writes the query and decides when to search.
2. It gives the passage its meaning when read alone, it lets the search match on the topic, and it lets the model judge whether the passage is relevant.
3. How often the query's words appear in the chunk, how rare those words are across all chunks, and the chunk's length.
4. An end-to-end failure does not tell you whether the search missed the passage or the model misused it. Testing the search alone isolates the first cause.
5. Have the model rephrase the query into keywords, and add the words customers use to the document itself.
6. Missing it is dangerous, and a search can miss. Knowledge that must never be missed belongs where it is always present.

</details>

## Done when

- [ ] Your own BM25 passes the retrieval tests
- [ ] You have a retrieval test of fifteen queries with a hit rate, before and after editing the documents
- [ ] You have seen the agent search, cite, and correctly not search
