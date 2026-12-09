"""Retrieval: find the few paragraphs of policy that matter for this question.

Two indexes over the same chunks: BM25 (keywords, no dependencies, the default)
and an optional vector index (meaning, needs an embeddings endpoint).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

STOPWORDS = set("a an and are as at be by can do for from how i if in is it my of on or the to was what when "
                "will with you your".split())


@dataclass
class Chunk:
    doc: str        # file name without .md, e.g. "returns"
    section: str    # the heading the chunk sits under
    text: str


def tokenize(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]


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


class KnowledgeBase:
    """BM25 over the chunks. k1 and b are the standard defaults."""

    def __init__(self, kb_dir: str | Path, k1: float = 1.5, b: float = 0.75):
        self.chunks = load_chunks(kb_dir)
        self.k1, self.b = k1, b
        self.tokens = [tokenize(f"{c.section} {c.text}") for c in self.chunks]
        self.avg_len = sum(map(len, self.tokens)) / max(len(self.tokens), 1)
        containing = Counter(word for doc in self.tokens for word in set(doc))
        n = len(self.chunks)
        self.idf = {w: math.log(1 + (n - df + 0.5) / (df + 0.5)) for w, df in containing.items()}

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

    def search(self, query: str, k: int = 3) -> list[Chunk]:
        scores = self.score(query)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.chunks[i] for i in ranked[:k] if scores[i] > 0]


# ---- optional: a vector index ----------------------------------------------------

def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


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


def api_embedder(base_url: str, api_key: str, model: str):
    """An `embed` function backed by an OpenAI-compatible /embeddings endpoint."""
    import json
    import urllib.request

    def embed(texts: list[str]) -> list[list[float]]:
        request = urllib.request.Request(
            base_url.rstrip("/") + "/embeddings", data=json.dumps({"model": model, "input": texts}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
                     "User-Agent": "sahayak/1.0"})
        with urllib.request.urlopen(request, timeout=120) as response:
            return [row["embedding"] for row in json.load(response)["data"]]
    return embed


def hybrid_search(kb: KnowledgeBase, vectors: VectorIndex, query: str, k: int = 3) -> list[Chunk]:
    """Reciprocal rank fusion: a chunk ranked high by either index rises to the top."""
    fused: Counter = Counter()
    for results in (kb.search(query, k=10), vectors.search(query, k=10)):
        for rank, chunk in enumerate(results):
            fused[(chunk.doc, chunk.section)] += 1 / (60 + rank)
    by_key = {(c.doc, c.section): c for c in kb.chunks}
    return [by_key[key] for key, _ in fused.most_common(k)]
