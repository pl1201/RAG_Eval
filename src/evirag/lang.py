"""Ngôn ngữ của một lần chạy (en | vi): tách từ, chuẩn hoá, nhận diện câu có/không.

Trạng thái toàn cục theo tiến trình: mỗi lần chạy / mỗi server dùng một ngôn ngữ (đặt bằng set_lang()).
"""
from __future__ import annotations

import re
import unicodedata

_LANG = "en"


def set_lang(lang: str) -> None:
    global _LANG
    if lang not in ("en", "vi"):
        raise ValueError(f"language phải là 'en' hoặc 'vi', nhận được {lang!r}")
    _LANG = lang


def get_lang() -> str:
    return _LANG


def nfc(s: str) -> str:
    """Chuẩn hoá Unicode: cùng một chữ có dấu có thể được mã hoá theo 2 cách (dựng sẵn / tổ hợp)."""
    return unicodedata.normalize("NFC", s)


EN_STOP = set(
    "a an the of in on at to for from by with and or is are was were be been being as that this "
    "these those it its which who whom whose what when where how did do does has have had not "
    "than then there their his her he she they them".split()
)
# Chỉ từ chức năng / từ để hỏi. Không bỏ từ mang nghĩa (nhỏ, lớn, hơn...) vì có thể là nội dung câu hỏi.
VI_STOP = set(
    "và của là có được trong một những các cho với này đó khi để từ tại đã không bị ở như nhưng hay hoặc "
    "thì mà cũng sẽ đang rất nào gì ai đâu sao bao nhiêu phải đúng vì bởi nên theo về ra vào lại".split()
)

_WORD = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str, lang: str | None = None) -> list[str]:
    lang = lang or _LANG
    words = _WORD.findall(nfc(text).lower())
    if lang == "en":
        return [t for t in re.findall(r"[a-z0-9]+", " ".join(words)) if t not in EN_STOP]
    # Tiếng Việt: từ nhiều âm tiết (tên riêng, thuật ngữ) tách thành nhiều "tiếng".
    # Thêm bigram các tiếng liền kề để khớp cụm như "diego maradona", "hà nội".
    toks = [w for w in words if w not in VI_STOP]
    return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]


# ---- đáp án có/không ----
VI_YES = {"đúng", "có", "phải", "vâng", "đúng vậy", "yes"}
VI_NO = {"không", "sai", "không phải", "không đúng", "no"}
_VI_YN_Q = re.compile(r"(phải không|đúng không|đúng hay sai|hay không|có phải\b.*\?|\bcó\b.*\bkhông\b)\s*\??\s*$")
_EN_AUX = {"is", "are", "was", "were", "do", "does", "did", "can", "could", "has", "have", "had", "will", "would", "should"}


def is_yesno(q: str, lang: str | None = None) -> bool:
    lang = lang or _LANG
    if lang == "vi":
        return bool(_VI_YN_Q.search(nfc(q).lower().strip()))
    w = re.findall(r"[a-z]+", q.lower())
    return bool(w) and w[0] in _EN_AUX


def canon_yesno(a: str, lang: str | None = None) -> str:
    """Đưa đáp án có/không về dạng chuẩn 'yes'/'no' để so khớp (tiếng Việt: đúng/có → yes, không/sai → no)."""
    lang = lang or _LANG
    if lang == "vi":
        if a in VI_YES:
            return "yes"
        if a in VI_NO:
            return "no"
    return a
