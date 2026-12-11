"""Hybrid retrieval over the clinical corpus: BM25 for exact clinical terms, dense vectors for paraphrase, fused
by reciprocal rank, with an optional topic filter so a citation can be restricted to documents tagged for the
claim it supports.

The embedder here is a deterministic hashed character-n-gram model so the repository runs anywhere; the
`Embedder` protocol is what a hosted embedding model implements, and `PgVectorStore` holds the same vectors in
Postgres (pgvector) with the topic filter as a SQL predicate.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol, Sequence

from .corpus import DOCS, Doc

_TOK = re.compile(r"[a-z0-9]+")
STOP = {"the", "and", "of", "a", "an", "in", "is", "to", "or", "with", "for", "on", "by", "be", "are", "as", "at", "it", "its",
        "than", "about", "more", "after", "before", "this", "that", "your", "you"}
DIM = 512


def tokens(text: str) -> list[str]:
    return [t for t in _TOK.findall(text.lower()) if t not in STOP]


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class HashedNgramEmbedder:
    """Character 3-5 grams hashed into DIM buckets, L2-normalised. Deterministic and dependency-free."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    @staticmethod
    @lru_cache(maxsize=4096)
    def _one(text: str) -> list[float]:
        v = [0.0] * DIM
        s = f" {' '.join(tokens(text))} "
        for n in (3, 4, 5):
            for i in range(len(s) - n + 1):
                h = int.from_bytes(hashlib.blake2b(s[i:i + n].encode(), digest_size=4).digest(), "little")
                v[h % DIM] += 1.0 if (h >> 31) & 1 else -1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / norm for x in v]


@dataclass
class Hit:
    doc: Doc
    score: float


class HybridIndex:
    def __init__(self, docs: Sequence[Doc] = DOCS, embedder: Embedder | None = None, k1: float = 1.4, b: float = 0.75) -> None:
        self.docs = list(docs)
        self.embedder = embedder or HashedNgramEmbedder()
        self.k1, self.b = k1, b
        self.toks = [tokens(d.title + " " + d.text) for d in self.docs]
        self.avg = sum(map(len, self.toks)) / len(self.toks)
        self.df = Counter(t for ts in self.toks for t in set(ts))
        self.vecs = self.embedder.embed([d.title + ". " + d.text for d in self.docs])

    def _bm25(self, q: list[str]) -> list[float]:
        n = len(self.docs)
        out = []
        for ts in self.toks:
            tf = Counter(ts)
            s = 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * len(ts) / self.avg))
            out.append(s)
        return out

    def search(self, query: str, k: int = 3, topic: str | None = None) -> list[Hit]:
        idx = [i for i, d in enumerate(self.docs) if topic is None or topic in d.topics]
        if not idx:
            return []
        bm = self._bm25(tokens(query))
        qv = self.embedder.embed([query])[0]
        dense = [sum(a * b for a, b in zip(qv, self.vecs[i])) for i in range(len(self.docs))]
        rank_b = {i: r for r, i in enumerate(sorted(idx, key=lambda i: -bm[i]))}
        rank_d = {i: r for r, i in enumerate(sorted(idx, key=lambda i: -dense[i]))}
        fused = {i: 1 / (60 + rank_b[i]) + 1 / (60 + rank_d[i]) for i in idx}
        best = sorted(idx, key=lambda i: (-fused[i], self.docs[i].id))[:k]
        return [Hit(self.docs[i], round(fused[i], 6)) for i in best]


class PgVectorStore:
    """The same index in Postgres with pgvector. `sql` and `params` are what the service executes; the schema is in db/schema.sql."""

    def __init__(self, embedder: Embedder | None = None) -> None:
        self.embedder = embedder or HashedNgramEmbedder()

    def upsert_params(self, docs: Sequence[Doc]) -> list[tuple]:
        vecs = self.embedder.embed([d.title + ". " + d.text for d in docs])
        return [(d.id, d.title, list(d.topics), d.text, "[" + ",".join(f"{x:.6f}" for x in v) + "]") for d, v in zip(docs, vecs)]

    def query(self, text: str, k: int = 3, topic: str | None = None) -> tuple[str, tuple]:
        v = "[" + ",".join(f"{x:.6f}" for x in self.embedder.embed([text])[0]) + "]"
        where = "where %s = any(topics)" if topic else ""
        sql = f"select id, title, text from evidence_docs {where} order by embedding <=> %s::vector limit %s"
        return sql, ((topic, v, k) if topic else (v, k))


@lru_cache(maxsize=1)
def default_index() -> HybridIndex:
    return HybridIndex()
