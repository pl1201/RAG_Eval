import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evirag import metrics as M
from evirag import prompts as P
from evirag.data import Example, Paragraph, build_corpus
from evirag.llm import BaseLLM, GenOut
from evirag.pipelines import build_pipeline
from evirag.retriever import BM25Retriever


def test_metrics():
    assert M.em("The Beatles", "beatles") == 1.0
    assert M.f1("yes", "no") == 0.0
    assert abs(M.f1("John Smith", "Smith") - 2 / 3) < 1e-6
    assert M.sp_prf({("a", 0)}, {("a", 0), ("b", 1)}) == (1.0, 0.5, 2 / 3)
    assert M.answer_in_text("Paris", "the capital is paris.")


def test_parsers():
    paras = [Paragraph("A", ["s0.", "s1."]), Paragraph("B", ["t0."])]
    _, table = P.render_passages(paras)
    sents, ans = P.parse_extract("Evidence: 2, 3, 9\nAnswer: Foo.", table)
    assert [(s.title, s.idx) for s in sents] == [("A", 1), ("B", 0)] and ans == "Foo"
    assert P.parse_extract("Evidence: NONE\nAnswer: UNANSWERABLE", table) == ([], None)
    assert P.parse_plan("NEXT: Who is X?") == "Who is X?"
    assert P.parse_plan("FINAL") is None
    assert P.parse_answer("Answer: Paris.") == "Paris"


class ScriptedLLM(BaseLLM):
    def chat(self, user, system=None, max_new_tokens=64):
        self.n_calls += 1
        if "Decide the next step" in user:
            return GenOut("FINAL" if "->" in user else "NEXT: Who directed Film X?", -0.1)
        if "Pick the numbered" in user:
            return GenOut("Evidence: 1\nAnswer: Bob", -0.1)
        return GenOut("Answer: Bob", -0.1)

    def yes_prob(self, user, system=None):
        self.n_calls += 1
        return 0.9


def test_pipelines_end_to_end():
    paras = [Paragraph("Film X", ["Film X was directed by Bob."]), Paragraph("Other", ["Unrelated text."])]
    ex = Example("1", "Who directed Film X?", "Bob", "bridge", "easy", paras, [("Film X", 0)])
    ret = BM25Retriever(build_corpus([ex]))
    cfg = {"top_k": 2, "max_hops": 3, "retries": 1, "verify": {"tau": 0.5}}
    for name in ["no_retrieval", "single_rag", "iter_rag", "evi_rag"]:
        r = build_pipeline(name, ScriptedLLM(), ret, cfg).run(ex)
        assert r.pred == "Bob", name
    r = build_pipeline("evi_rag", ScriptedLLM(), ret, cfg).run(ex)
    assert r.evidence == [("Film X", 0)] and r.conf > 0.8 and r.n_failed_hops == 0


# ---------------- tiếng Việt ----------------
from evirag import lang as L  # noqa: E402


def _vi(fn):
    def wrapper():
        L.set_lang("vi")
        try:
            fn()
        finally:
            L.set_lang("en")
    return wrapper


@_vi
def test_vi_normalize_and_yesno():
    assert M.em("Đúng", "đúng") == 1.0 and M.em("có", "đúng") == 1.0       # đúng/có đều là "yes"
    assert M.em("Không phải", "không") == 1.0 and M.f1("không", "đúng") == 0.0
    assert M.em("Hà Nội.", "hà nội") == 1.0
    # NFC: "ế" dựng sẵn và tổ hợp phải coi là một
    assert M.em("Huế", "Huế") == 1.0
    assert M.f1("An", "Nguyễn An") > 0          # "an" không bị coi là mạo từ tiếng Anh
    assert L.is_yesno("Diego Maradona nhỏ tuổi hơn Rutherford B. Hayes phải không?")
    assert L.is_yesno("Hai người có cùng quốc tịch không?")
    assert not L.is_yesno("Ai là đạo diễn của bộ phim này?")


@_vi
def test_vi_retrieval_keeps_diacritics():
    toks = L.tokenize("Thủ đô của Việt Nam là Hà Nội")
    assert "thủ" in toks and "hà_nội" in toks and "của" not in toks
    corpus = [Paragraph("Hà Nội", ["Hà Nội là thủ đô của Việt Nam."]), Paragraph("Huế", ["Huế là cố đô của Việt Nam."])]
    assert BM25Retriever(corpus).retrieve("Thủ đô Hà Nội", k=1)[0].title == "Hà Nội"
