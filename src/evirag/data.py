"""Dữ liệu: HotpotQA (distractor) -> schema chuẩn hoá + xây corpus truy hồi."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Paragraph:
    title: str
    sentences: list[str]

    @property
    def text(self) -> str:
        return " ".join(self.sentences)


@dataclass
class Example:
    qid: str
    question: str
    answer: str
    qtype: str  # bridge | comparison
    level: str
    paragraphs: list[Paragraph]          # 10 đoạn (2 gold + 8 distractor)
    supporting_facts: list[tuple[str, int]]  # (title, sentence_idx)

    @property
    def gold_titles(self) -> set[str]:
        return {t for t, _ in self.supporting_facts}


def load_examples(path: str | Path) -> list[Example]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            out.append(
                Example(
                    qid=d["id"],
                    question=d["question"],
                    answer=d["answer"],
                    qtype=d.get("type", ""),
                    level=d.get("level", ""),
                    paragraphs=[Paragraph(p["title"], p["sentences"]) for p in d["paragraphs"]],
                    supporting_facts=[(t, int(i)) for t, i in d["supporting_facts"]],
                )
            )
    return out


def build_corpus(examples: list[Example]) -> list[Paragraph]:
    """Gộp toàn bộ đoạn văn của mọi câu hỏi thành một kho chung (khử trùng theo title).

    Đây là thiết lập "pooled": truy hồi phải tìm đúng đoạn giữa ~10*N đoạn, khó và
    thực tế hơn thiết lập distractor (chỉ 10 đoạn/câu hỏi).
    """
    seen: dict[str, Paragraph] = {}
    for ex in examples:
        for p in ex.paragraphs:
            seen.setdefault(p.title, p)
    return list(seen.values())


def sample_hotpot(raw_rows, n: int, seed: int, qtypes=("bridge", "comparison")) -> list[dict]:
    rows = [r for r in raw_rows if r["type"] in qtypes]
    rng = random.Random(seed)
    rng.shuffle(rows)
    out = []
    for r in rows[:n]:
        ctx = r["context"]
        paras = [{"title": t, "sentences": s} for t, s in zip(ctx["title"], ctx["sentences"])]
        sf = r["supporting_facts"]
        out.append(
            {
                "id": r["id"],
                "question": r["question"],
                "answer": r["answer"],
                "type": r["type"],
                "level": r["level"],
                "paragraphs": paras,
                "supporting_facts": [[t, int(i)] for t, i in zip(sf["title"], sf["sent_id"])],
            }
        )
    return out
