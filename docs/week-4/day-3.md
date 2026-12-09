# Day 3: Vector stores

<div class="lesson-meta">

**Stage 4: Context & Memory.** Covers the technology *Vector Stores*.

**Time:** 35 minutes reading, 85 minutes practice. Needs an embeddings endpoint (free with Ollama).

</div>

## Where we are

Yesterday's keyword search found nine of ten well-phrased queries and two of five casually phrased ones. "The battery pack is bulging" did not find the page about swelling batteries, because no word matched. Today you build search that works on meaning, measure it honestly against keywords, and decide whether Sahayak should use it.

## Embeddings

An **embedding model** turns a piece of text into a list of numbers, typically a few hundred to a few thousand of them. That list is a **vector**. The model is trained so that texts with similar meanings get vectors that point in similar directions, whatever words they use.

"The battery pack is bulging" and "a report of a product swelling" share no important word. Their vectors are close.

Closeness is measured by **cosine similarity**: the cosine of the angle between two vectors. It is 1 when they point the same way, about 0 when they are unrelated.

<!-- check: project/sahayak/retrieval.py -->
```python
def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)
```

Searching by meaning is then three steps: embed every chunk once and keep the vectors; embed the query; return the chunks whose vectors are closest.

## A vector store in fifteen lines

> A **vector store** is a database that keeps vectors alongside the text they came from, and finds the nearest ones to a query vector.

Here is a complete one:

<!-- check: project/sahayak/retrieval.py -->
```python
class VectorIndex:
    """A vector store in 15 lines: embed every chunk once, then rank by cosine similarity.

    `embed` is any function from a list of strings to a list of vectors.
    """

    def __init__(self, chunks: list[Chunk], embed):
        self.chunks, self.embed = chunks, embed
        self.vectors = embed([f"{c.section}\n{c.text}" for c in chunks])

    def search(self, query: str, k: int = 3) -> list[Chunk]:
        q = self.embed([query])[0]
        ranked = sorted(range(len(self.chunks)), key=lambda i: cosine(q, self.vectors[i]), reverse=True)
        return [self.chunks[i] for i in ranked[:k]]
```

It compares the query with every stored vector, one by one. For 49 chunks that takes well under a millisecond. This brute-force approach stays fast enough into the tens of thousands of chunks.

The embedding comes from an API, the same way chat completions do:

<!-- check: project/sahayak/retrieval.py -->
```python
    def embed(texts: list[str]) -> list[list[float]]:
        request = urllib.request.Request(
            base_url.rstrip("/") + "/embeddings", data=json.dumps({"model": model, "input": texts}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
                     "User-Agent": "sahayak/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return [row["embedding"] for row in json.load(response)["data"]]
```

Embedding models are much smaller and cheaper than chat models. Embedding Tarang's whole knowledge base costs a small fraction of a cent on a hosted service, and nothing with a local model:

```bash
ollama pull all-minilm      # a 45 MB embedding model
```

## Measured, on Tarang's knowledge base

Here are yesterday's fifteen queries again, with three methods: BM25, the vector index using the small `all-minilm` model, and a combination described below.

| Queries | BM25 | Vectors | Combined |
| --- | --- | --- | --- |
| 10 keyword-style | 9 | 10 | 9 |
| 5 in customer language | 2 | 3 | 2 |

Vectors found the safety page for "power bank swollen hot" and for "the battery pack is bulging", and the lost-shipment page for "my parcel never showed up". Those were the cases they were built for.

They also *lost* one that keywords had found: "I no longer want it" returned a passage about changing items in an order. And neither method found a warranty passage for "item stopped working after two months".

Read that table as it is. On this knowledge base, with this small embedding model, searching by meaning was a modest improvement. A larger embedding model would do better. But the general lesson holds beyond this example: vector search is not an upgrade that makes retrieval problems disappear. It fails differently.

| | Keyword search (BM25) | Vector search |
| --- | --- | --- |
| Finds | The exact words in the query | Text with similar meaning |
| Strong on | Order IDs, SKUs, error codes, names, rare terms | Paraphrases, synonyms, questions phrased unlike the answer |
| Weak on | Synonyms and paraphrase | Exact identifiers. "TA-1003" and "TA-1008" look nearly identical to it |
| Explainable | Yes. You can point at the matching words | Hardly. A wrong result offers no reason |
| Needs | Nothing | An embedding model, at index time and for every query |
| When the source changes | Rebuild instantly | Re-embed the changed chunks, and all of them if you change the model |

## Combining the two

Because they fail on different queries, a common practice is to run both and merge the results. This is **hybrid search**. A simple, robust way to merge two ranked lists is **reciprocal rank fusion**: each result earns a score of 1 / (60 + its rank) from each list it appears in, and the scores are added. A chunk that ranks well in either list rises, and one that ranks well in both rises most. The method uses only ranks, so it does not matter that the two searches score on different scales.

<!-- check: project/sahayak/retrieval.py -->
```python
def hybrid_search(kb: KnowledgeBase, vectors: VectorIndex, query: str, k: int = 3) -> list[Chunk]:
    """Reciprocal rank fusion: a chunk ranked high by either index rises to the top."""
    fused: Counter = Counter()
    for results in (kb.search(query, k=10), vectors.search(query, k=10)):
        for rank, chunk in enumerate(results):
            fused[(chunk.doc, chunk.section)] += 1 / (60 + rank)
    by_key = {(c.doc, c.section): c for c in kb.chunks}
    return [by_key[key] for key, _ in fused.most_common(k)]
```

In the table above, the combination did no better than BM25 alone. That is a real result, and a useful one. With only three slots to fill, fusion favours chunks that both searches agree on, and a chunk that only the vector search found can be pushed out. Hybrid search usually helps on large and varied collections. Whether it helps on yours is a question you answer by measuring, which is why you built a retrieval test yesterday.

## Does Sahayak need it?

Weigh it the way you weigh every harness piece.

**For:** vectors found three passages that keywords missed, two of them about safety.

**Against:** it adds a model call to every search, a new dependency, and a store that has to be rebuilt when documents change. In Sahayak the *model* writes the search query, and it writes keywords. The safety rule is in the prompt, so it does not depend on retrieval. And yesterday you saw a cheaper fix for the same misses: add the customers' words to the documents.

The reference harness therefore keeps BM25 as its search and offers the vector index as an option. That is the right default until a failure in your diary says otherwise. This is the one rule, applied to a piece of fashionable technology.

## When you need a real vector database

The fifteen-line index keeps everything in memory and compares against every vector. You outgrow it when one of these becomes true:

- **Scale.** With hundreds of thousands of chunks or more, comparing against all of them is too slow. Vector databases use *approximate nearest neighbour* indexes that find almost-certainly-the-closest vectors in a fraction of the time.
- **Persistence.** You do not want to re-embed everything each time the program starts.
- **Filtering.** "Closest passages, but only from documents for the Indian market, updated this year."
- **Updates.** Documents change constantly and the index must follow.

At that point you have a range of choices: an extension to a database you already run, such as pgvector for PostgreSQL; an embedded library such as FAISS, LanceDB or sqlite-vec; or a dedicated service such as Chroma, Qdrant, Weaviate, Milvus or Pinecone. They differ in operations, not in principle. All of them do what `VectorIndex` does.

A sensible order of adoption, each step taken only when the previous one fails a measurement:

1. Put it all in the prompt.
2. Keyword search.
3. Keyword search, plus better documents and model-written queries.
4. Add vectors in memory.
5. Move to a vector database.

Many teams start at step 5 because it is what they have heard of.

## Practice

### 1. Build and query the index (25 minutes)

```python
from sahayak.retrieval import KnowledgeBase, VectorIndex, api_embedder

kb = KnowledgeBase("kb")
embed = api_embedder("http://localhost:11434/v1", "ollama", "all-minilm")
index = VectorIndex(kb.chunks, embed)

for query in ("the battery pack is bulging", "my parcel never showed up", "TA-1003"):
    print(query)
    for chunk in index.search(query):
        print("   ", chunk.doc, "/", chunk.section)
```

Change the base URL, key and model if you use a hosted embedding service. Look at what the third query returns. The index has to return *something* for any query, however meaningless. Keyword search returned nothing for a query with no matching words, which was honest. Think about how you would give `VectorIndex.search` a way to say "nothing relevant": a minimum similarity is the usual answer. Add one.

### 2. Rewrite it (20 minutes)

Delete `cosine`, `VectorIndex` and `hybrid_search` and write them again. `python -m unittest tests.test_harness.RetrievalTests` checks them with a toy embedder that needs no network.

### 3. Run your retrieval test three ways (25 minutes)

Extend yesterday's script to report the hit rate at 3 for BM25, vectors and the hybrid over your fifteen queries. Make the table. Then answer in writing:

1. Which queries did only keywords find? Which did only vectors find?
2. Did editing the documents yesterday close the gap more cheaply than vectors did?
3. For your own work, what kind of content would make you reach for vectors first?

### 4. A decision memo (15 minutes)

Write five sentences, as if to a colleague, recommending whether Sahayak should use keyword, vector or hybrid search. Refer to your own numbers. State what evidence would change your mind.

## Check yourself

1. What does an embedding model do?
2. Why did vector search find "the battery pack is bulging" when BM25 could not?
3. Give one kind of query where keyword search beats vector search.
4. How does reciprocal rank fusion combine two result lists, and why does it not need the two scoring scales to match?
5. Name two things a vector database adds beyond the fifteen-line index.
6. Why does the reference harness keep BM25 as its default?

<details>
<summary>Answers</summary>

1. It turns text into a vector, in such a way that texts with similar meaning get vectors pointing in similar directions.
2. The query and the passage share meaning but no important words. Vectors compare meaning, and BM25 compares words.
3. Exact identifiers such as order IDs, SKUs, error codes and names.
4. Each result earns 1 / (60 + rank) from each list and the scores are summed. It uses only positions in each list, never the raw scores.
5. Any two of: approximate nearest-neighbour indexes for scale, persistence, filtering by metadata, and efficient updates.
6. It had no dependencies, the model writes keyword queries, the critical safety rule does not depend on retrieval, and the measured gain from vectors on this knowledge base was small. No failure in the diary yet requires more.

</details>

## Done when

- [ ] You have queried a vector index with a real embedding model
- [ ] You have a three-column table of hit rates over your own fifteen queries
- [ ] You have written a short recommendation with the evidence that would change it
