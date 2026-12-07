"""Kiểm chứng bằng chứng: (1) grounding từ vựng, (2) entailment bằng chính SLM (P(Yes))."""
from __future__ import annotations

from dataclasses import dataclass

from . import prompts as P
from .llm import BaseLLM
from .metrics import answer_in_text


@dataclass
class Verdict:
    grounded: bool
    p_support: float | None
    ok: bool

    @property
    def conf(self) -> float:
        """Độ tin cậy của một bước: p_support, phạt 0.5 nếu câu trả lời không nằm trong bằng chứng."""
        p = 1.0 if self.p_support is None else self.p_support
        return p * (1.0 if self.grounded else 0.5)


class EvidenceVerifier:
    def __init__(self, llm: BaseLLM, use_grounding: bool = True, use_nli: bool = True, tau: float = 0.5):
        self.llm, self.use_grounding, self.use_nli, self.tau = llm, use_grounding, use_nli, tau

    def support(self, claim_q: str, claim_a: str, sents: list[P.Sent]) -> float:
        return self.llm.yes_prob(P.verify(claim_q, claim_a, P.render_evidence(sents)), system=P.SYSTEM)

    def check(self, claim_q: str, claim_a: str, sents: list[P.Sent]) -> Verdict:
        ev_text = " ".join(s.text for s in sents)
        grounded = bool(sents) and answer_in_text(claim_a, ev_text)
        p = self.support(claim_q, claim_a, sents) if (self.use_nli and sents) else (0.0 if self.use_nli else None)
        ok = (grounded or not self.use_grounding) and (p is None or p >= self.tau)
        return Verdict(grounded, p, ok)
