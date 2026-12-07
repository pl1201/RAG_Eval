"""Chỉ số: EM/F1 (chuẩn HotpotQA), Supporting-fact P/R/F1, grounding, AUROC, risk-coverage."""
from __future__ import annotations

import re
import string
import unicodedata
from collections import Counter

from . import lang as L


def normalize_answer(s: str) -> str:
    s = L.nfc(s).lower()
    s = "".join(ch for ch in s if ch not in string.punctuation and not unicodedata.category(ch).startswith("P"))
    if L.get_lang() == "en":
        s = re.sub(r"\b(a|an|the)\b", " ", s)  # mạo từ tiếng Anh; không áp dụng cho tiếng Việt ("an" là một tiếng)
    s = " ".join(s.split())
    return L.canon_yesno(s)


def em(pred: str, gold: str) -> float:
    return float(normalize_answer(pred) == normalize_answer(gold))


def f1(pred: str, gold: str) -> float:
    p, g = normalize_answer(pred), normalize_answer(gold)
    # HotpotQA: yes/no/noanswer phải khớp chính xác
    if p in {"yes", "no", "noanswer"} or g in {"yes", "no", "noanswer"}:
        return float(p == g)
    pt, gt = p.split(), g.split()
    common = Counter(pt) & Counter(gt)
    ns = sum(common.values())
    if ns == 0:
        return 0.0
    prec, rec = ns / len(pt), ns / len(gt)
    return 2 * prec * rec / (prec + rec)


def sp_prf(pred: set, gold: set) -> tuple[float, float, float]:
    if not pred:
        return 0.0, 0.0, 0.0
    tp = len(pred & gold)
    p = tp / len(pred)
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def title_recall(retrieved_titles: set[str], gold_titles: set[str]) -> float:
    return len(retrieved_titles & gold_titles) / len(gold_titles) if gold_titles else 0.0


def answer_in_text(answer: str, text: str) -> bool:
    """Câu trả lời có xuất hiện trong ngữ cảnh không (proxy cho 'có căn cứ')."""
    a = normalize_answer(answer)
    if a in {"yes", "no", ""}:
        return True  # câu hỏi so sánh: không đòi hỏi xuất hiện nguyên văn
    return a in normalize_answer(text)


def auroc(scores: list[float], labels: list[int]) -> float | None:
    """AUROC của độ tự tin trong việc phân biệt trả lời đúng/sai."""
    if len(set(labels)) < 2:
        return None
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(labels, scores))


def risk_coverage(scores: list[float], correct: list[float], coverages=(1.0, 0.8, 0.6, 0.4)):
    """Độ chính xác (F1 TB) trên tập con được giữ lại theo độ tự tin giảm dần + AURC."""
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    n = len(order)
    res = {}
    for c in coverages:
        k = max(1, round(n * c))
        res[f"f1@cov{int(c*100)}"] = sum(correct[i] for i in order[:k]) / k
    # AURC: trung bình rủi ro (1-F1) theo mọi mức coverage; thấp hơn là tốt hơn
    risks, run = [], 0.0
    for j, i in enumerate(order, 1):
        run += 1 - correct[i]
        risks.append(run / j)
    res["aurc"] = sum(risks) / n if n else 0.0
    return res
