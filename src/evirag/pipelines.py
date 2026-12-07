"""Bốn pipeline so sánh:

    no_retrieval : closed-book
    single_rag   : truy hồi 1 lần bằng câu hỏi gốc
    iter_rag     : RAG đa bước (plan -> retrieve -> extract), KHÔNG kiểm chứng  (baseline mạnh)
    evi_rag      : như iter_rag + kiểm chứng bằng chứng từng bước + retry + độ tin cậy chuỗi (đề xuất)

iter_rag và evi_rag dùng chung một lớp (MultiHopRAG) -> khác biệt chỉ đến từ khâu kiểm chứng.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from . import prompts as P
from .data import Example
from .llm import BaseLLM, conf_from_logprob
from .retriever import BM25Retriever
from .verifier import EvidenceVerifier


@dataclass
class Result:
    qid: str
    pred: str
    conf: float                       # độ tin cậy dùng cho abstain / risk-coverage
    conf_tok: float                   # exp(mean logprob) của câu trả lời cuối
    evidence: list[tuple[str, int]] = field(default_factory=list)  # (title, sent_idx) được trích dẫn
    retrieved_titles: list[str] = field(default_factory=list)
    context_text: str = ""            # toàn bộ ngữ cảnh mà mô hình nhìn thấy (để đo grounding)
    n_hops: int = 0
    n_failed_hops: int = 0
    n_calls: int = 0
    n_gen_tokens: int = 0
    latency: float = 0.0
    trace: list[dict] = field(default_factory=list)


class _Base:
    name = "base"

    def __init__(self, llm: BaseLLM, retriever: BM25Retriever | None, cfg: dict):
        self.llm, self.retriever, self.cfg = llm, retriever, cfg

    def run(self, ex: Example) -> Result:
        c0, t0, s0 = self.llm.stats()
        w0 = time.time()
        res = self._run(ex)
        c1, t1, s1 = self.llm.stats()
        res.n_calls, res.n_gen_tokens, res.latency = c1 - c0, t1 - t0, time.time() - w0
        return res

    def _run(self, ex: Example) -> Result:  # pragma: no cover
        raise NotImplementedError


class NoRetrieval(_Base):
    name = "no_retrieval"

    def _run(self, ex):
        out = self.llm.chat(P.closed_book(ex.question), P.SYSTEM, max_new_tokens=32)
        return Result(ex.qid, P.parse_answer(out.text), conf_from_logprob(out.mean_logprob),
                      conf_from_logprob(out.mean_logprob), trace=[{"step": "closed_book", "raw": out.text}])


class SingleRAG(_Base):
    name = "single_rag"

    def _run(self, ex):
        paras = self.retriever.retrieve(ex.question, k=self.cfg["top_k"])
        text, _ = P.render_passages(paras)
        out = self.llm.chat(P.single_rag(ex.question, text), P.SYSTEM, max_new_tokens=32)
        c = conf_from_logprob(out.mean_logprob)
        return Result(ex.qid, P.parse_answer(out.text), c, c,
                      retrieved_titles=[p.title for p in paras], context_text=text,
                      trace=[{"step": "answer", "raw": out.text}])


@dataclass
class Hop:
    subq: str
    answer: str | None
    sents: list[P.Sent]
    ok: bool
    conf: float
    grounded: bool
    p_support: float | None
    attempts: int


class MultiHopRAG(_Base):
    def __init__(self, llm, retriever, cfg, verify: bool):
        super().__init__(llm, retriever, cfg)
        self.verify = verify
        self.name = "evi_rag" if verify else "iter_rag"
        v = cfg.get("verify", {})
        self.verifier = EvidenceVerifier(
            llm, use_grounding=v.get("grounding", True), use_nli=v.get("nli", True), tau=v.get("tau", 0.5)
        ) if verify else None
        self.retries = cfg.get("retries", 1) if verify else 0
        self.final_check = verify and v.get("final_check", True)

    # ---- một bước suy luận: truy hồi -> trích bằng chứng -> (kiểm chứng) -> (thử lại) ----
    def _solve_hop(self, q: str, subq: str, trace: list, seen_titles: set[str]) -> Hop:
        k = self.cfg["top_k"]
        best: Hop | None = None
        for attempt in range(1 + self.retries):
            query = subq if attempt == 0 else f"{q} {subq}"
            paras = self.retriever.retrieve(query, k=k * (attempt + 1))
            seen_titles.update(p.title for p in paras)
            text, table = P.render_passages(paras)
            out = self.llm.chat(P.extract(subq, text), P.SYSTEM, max_new_tokens=48)
            sents, ans = P.parse_extract(out.text, table)
            cited = [{"title": x.title, "idx": x.idx, "text": x.text} for x in sents]
            if ans is None:
                hop = Hop(subq, None, sents, False, 0.0, False, None, attempt + 1)
                trace.append({"step": "hop", "subq": subq, "attempt": attempt, "raw": out.text, "ok": False,
                              "reason": "unanswerable", "answer": None, "cited": cited, "titles": [p.title for p in paras]})
            elif self.verifier is None:
                hop = Hop(subq, ans, sents, True, 1.0, True, None, attempt + 1)
                trace.append({"step": "hop", "subq": subq, "attempt": attempt, "raw": out.text, "ok": True,
                              "answer": ans, "cited": cited, "titles": [p.title for p in paras]})
            else:
                v = self.verifier.check(subq, ans, sents)
                hop = Hop(subq, ans, sents, v.ok, v.conf, v.grounded, v.p_support, attempt + 1)
                trace.append({"step": "hop", "subq": subq, "attempt": attempt, "raw": out.text, "ok": v.ok,
                              "grounded": v.grounded, "p_support": v.p_support, "answer": ans, "cited": cited,
                              "titles": [p.title for p in paras]})
            if best is None or (hop.ok, hop.conf) > (best.ok, best.conf):
                best = hop
            if hop.ok:
                break
        return best

    def _run(self, ex):
        q, max_hops = ex.question, self.cfg["max_hops"]
        trace, hops, seen_titles = [], [], set()
        facts: list[tuple[str, str]] = []
        for h in range(max_hops):
            out = self.llm.chat(P.plan(q, facts), P.SYSTEM, max_new_tokens=48)
            subq = P.parse_plan(out.text)
            trace.append({"step": "plan", "raw": out.text, "subq": subq})
            if subq is None and h == 0:
                subq = q                      # hop đầu bắt buộc phải tìm kiếm
            if subq is None or any(subq.lower() == x.subq.lower() for x in hops):
                break
            hop = self._solve_hop(q, subq, trace, seen_titles)
            hops.append(hop)
            if hop.answer is None:
                break                          # chuỗi bị đứt: không có gì để nối tiếp
            if hop.ok or self.verifier is None:
                facts.append((subq, hop.answer))
            else:
                break                          # bước không qua kiểm chứng -> dừng, tránh lan truyền lỗi

        use = [hp for hp in hops if hp.ok or self.cfg.get("final_use_unverified", False)]
        sents, seen = [], set()
        for hp in use:
            for s in hp.sents:
                if (s.title, s.idx) not in seen:
                    seen.add((s.title, s.idx))
                    sents.append(s)
        if not sents:                          # dự phòng: dùng đoạn truy hồi bằng câu hỏi gốc
            paras = self.retriever.retrieve(q, k=self.cfg["top_k"])
            text, table = P.render_passages(paras)
            sents = list(table.values())
            seen_titles.update(p.title for p in paras)
        ev_text = P.render_evidence(sents)
        out = self.llm.chat(P.final_answer(q, ev_text, facts), P.SYSTEM, max_new_tokens=32)
        pred = P.parse_answer(out.text)
        trace.append({"step": "final", "raw": out.text, "pred": pred})

        conf_tok = conf_from_logprob(out.mean_logprob)
        n_failed = sum(1 for hp in hops if not hp.ok)
        if self.verifier is None:
            conf = conf_tok
        else:
            confs = [hp.conf for hp in hops] if hops else [0.0]
            if self.final_check:
                p_final = self.verifier.support(q, pred, sents)
                trace.append({"step": "final_verify", "p_support": p_final})
                confs.append(p_final)
            # trung bình hình học: một mắt xích yếu kéo cả chuỗi xuống
            conf = math.exp(sum(math.log(max(c, 1e-6)) for c in confs) / len(confs))
        return Result(
            ex.qid, pred, conf, conf_tok,
            evidence=[(s.title, s.idx) for s in sents],
            retrieved_titles=sorted(seen_titles), context_text=" ".join(s.text for s in sents),
            n_hops=len(hops), n_failed_hops=n_failed, trace=trace,
        )


def build_pipeline(name: str, llm, retriever, cfg) -> _Base:
    if name == "no_retrieval":
        return NoRetrieval(llm, retriever, cfg)
    if name == "single_rag":
        return SingleRAG(llm, retriever, cfg)
    if name == "iter_rag":
        return MultiHopRAG(llm, retriever, cfg, verify=False)
    if name == "evi_rag":
        return MultiHopRAG(llm, retriever, cfg, verify=True)
    raise ValueError(name)
