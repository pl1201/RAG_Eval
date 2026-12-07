"""Truy hồi BM25 ở mức đoạn văn (tách từ theo ngôn ngữ đang đặt, xem lang.py)."""
from __future__ import annotations

from rank_bm25 import BM25Okapi

from . import lang as L
from .data import Paragraph


def tokenize(text: str) -> list[str]:
    return L.tokenize(text)


class BM25Retriever:
    def __init__(self, corpus: list[Paragraph]):
        self.corpus = corpus
        # title lặp 2 lần để tăng trọng số khớp thực thể
        docs = [tokenize(f"{p.title} {p.title} {p.text}") for p in corpus]
        self.bm25 = BM25Okapi(docs)

    def retrieve(self, query: str, k: int = 5, exclude: set[str] | None = None) -> list[Paragraph]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        out = []
        for i in order:
            p = self.corpus[i]
            if exclude and p.title in exclude:
                continue
            out.append(p)
            if len(out) >= k:
                break
        return out
