"""Prompt + bộ phân tích đầu ra cho SLM. Định dạng dòng đơn giản (SLM yếu ở JSON)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import lang as L
from .data import Paragraph

SYSTEM = "You are a careful assistant. Follow the requested output format exactly and be concise."


@dataclass
class Sent:
    n: int       # số thứ tự toàn cục trong prompt (SLM trích dẫn bằng số này)
    title: str
    idx: int     # chỉ số câu trong đoạn (khớp supporting_facts của HotpotQA)
    text: str


def render_passages(paras: list[Paragraph]) -> tuple[str, dict[int, Sent]]:
    lines, table, n = [], {}, 1
    for p in paras:
        lines.append(f"## {p.title}")
        for i, s in enumerate(p.sentences):
            s = s.strip()
            if not s:
                continue
            lines.append(f"[{n}] {s}")
            table[n] = Sent(n, p.title, i, s)
            n += 1
    return "\n".join(lines), table


def render_evidence(sents: list[Sent]) -> str:
    return "\n".join(f"- ({s.title}) {s.text}" for s in sents) if sents else "(none)"


def is_yesno(q: str) -> bool:
    """Câu hỏi dạng có/không (HotpotQA 'comparison'; VIMQA: '... phải không?')."""
    return L.is_yesno(q)


def _fmt_hint(q: str) -> str:
    vi = L.get_lang() == "vi"
    if is_yesno(q):
        return "Đây là câu hỏi có/không: trả lời 'đúng' hoặc 'không'." if vi else "This is a yes/no question: answer 'yes' or 'no'."
    if vi:
        return "Trả lời bằng một cụm từ ngắn (vài từ) lấy từ văn bản, bằng tiếng Việt; KHÔNG trả lời đúng/không."
    return "Answer with a short phrase (a few words) copied from the text; do NOT answer yes/no."


def _vi_note() -> str:
    return "\nWrite every question and answer in Vietnamese." if L.get_lang() == "vi" else ""


# ---------------- Prompts ----------------

def closed_book(q: str) -> str:
    return (
        f"Question: {q}\n{_fmt_hint(q)}\n"
        "Reply in the format:\nAnswer: <answer>"
    )


def single_rag(q: str, passages: str) -> str:
    return (
        f"Passages:\n{passages}\n\nQuestion: {q}\n"
        f"Use the passages. {_fmt_hint(q)}\n"
        "Reply in the format:\nAnswer: <answer>"
    )


def plan(q: str, facts: list[tuple[str, str]]) -> str:
    known = "\n".join(f"- {sq} -> {sa}" for sq, sa in facts) if facts else "(nothing yet)"
    return (
        f"Main question: {q}\n\nFacts found so far:\n{known}\n\n"
        "Decide the next step to answer the main question.\n"
        "- If the facts so far are enough to answer the main question, reply: FINAL\n"
        "- Otherwise reply with ONE simple single-hop question to search for, "
        "replacing pronouns with the entity names from the facts: NEXT: <question>\n"
        "Reply with exactly one line." + _vi_note()
    )


def extract(subq: str, passages: str) -> str:
    return (
        f"Passages:\n{passages}\n\nQuestion: {subq}\n"
        "Pick the numbered sentence(s) that contain the answer, then give a short answer "
        "copied from those sentences. If the passages do not contain the answer, write NONE and UNANSWERABLE.\n"
        "Reply in exactly this format:\nEvidence: <sentence numbers separated by commas | NONE>\n"
        "Answer: <short answer | UNANSWERABLE>"
    )


def verify(claim_q: str, claim_a: str, evidence: str) -> str:
    return (
        f"Evidence:\n{evidence}\n\n"
        f'Claim: The answer to the question "{claim_q}" is "{claim_a}".\n'
        "Is the claim fully supported by the evidence above (not by outside knowledge)? "
        "Answer Yes or No."
    )


def final_answer(q: str, evidence: str, facts: list[tuple[str, str]]) -> str:
    known = "\n".join(f"- {sq} -> {sa}" for sq, sa in facts) if facts else "(none)"
    return (
        f"Evidence:\n{evidence}\n\nVerified facts:\n{known}\n\nQuestion: {q}\n"
        f"Answer using only the evidence and facts. {_fmt_hint(q)}\n"
        "Reply in the format:\nAnswer: <answer>"
    )


# ---------------- Parsers ----------------

def parse_answer(text: str) -> str:
    m = re.search(r"Answer:\s*(.+)", text, flags=re.I)
    ans = m.group(1) if m else text.strip().splitlines()[0] if text.strip() else ""
    return ans.strip().strip('"').rstrip(".").strip()


def parse_plan(text: str) -> str | None:
    """Trả về sub-question, hoặc None nếu planner báo FINAL."""
    for line in text.splitlines():
        m = re.match(r"\s*NEXT:\s*(.+)", line, flags=re.I)
        if m:
            return m.group(1).strip()
    if re.search(r"\bFINAL\b", text, flags=re.I):
        return None
    t = text.strip().splitlines()[0] if text.strip() else ""
    return t if t.endswith("?") else None


def parse_extract(text: str, table: dict[int, Sent]) -> tuple[list[Sent], str | None]:
    ev_m = re.search(r"Evidence:\s*(.*)", text, flags=re.I)
    ans_m = re.search(r"Answer:\s*(.*)", text, flags=re.I)
    ids = []
    if ev_m:
        ids = [int(x) for x in re.findall(r"\d+", ev_m.group(1))]
    sents, seen = [], set()
    for i in ids:
        if i in table and i not in seen:
            sents.append(table[i])
            seen.add(i)
    ans = ans_m.group(1).strip().strip('"').rstrip(".").strip() if ans_m else ""
    if not ans or re.fullmatch(r"(none|unanswerable|n/?a)", ans, flags=re.I):
        return sents, None
    return sents, ans
