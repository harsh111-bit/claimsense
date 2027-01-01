"""Policy clauses and retrieval. BM25 keyword search in plain Python, so the demo needs no embedding API."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .schemas import Clause

DATA = Path(__file__).resolve().parent.parent / "data"
_STOP = set("a an and are as at be by for from has have if in is it its of on or the this to was were when with we our your you any".split())


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


@lru_cache
def policy() -> dict:
    return json.loads((DATA / "policy.json").read_text())


def clauses() -> dict[str, dict]:
    return {c["id"]: c for c in policy()["clauses"]}


def retrieve(query: str, k: int = 4, k1: float = 1.5, b: float = 0.75) -> list[Clause]:
    """Rank clauses with BM25 over title + text and return the top k with a score above zero."""
    docs = [(c, tokenize(c["title"] + " " + c["text"])) for c in policy()["clauses"]]
    n = len(docs)
    avgdl = sum(len(t) for _, t in docs) / n
    q = tokenize(query)
    df = {term: sum(1 for _, t in docs if term in t) for term in set(q)}
    scored = []
    for c, toks in docs:
        s = 0.0
        for term in q:
            if df.get(term, 0) == 0:
                continue
            idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
            tf = toks.count(term)
            s += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(toks) / avgdl))
        if s > 0:
            scored.append(Clause(id=c["id"], title=c["title"], text=c["text"], score=round(s, 3)))
    scored.sort(key=lambda c: c.score, reverse=True)
    return scored[:k]
