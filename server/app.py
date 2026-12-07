"""API cho giao diện EviRAG Lab.

    python -m uvicorn server.app:app --port 8000      (từ thư mục gốc dự án)

Mô hình được nạp ở nền khi server khởi động; /api/status cho biết trạng thái.
"""
from __future__ import annotations

import copy
import json
import sys
import threading
from dataclasses import asdict
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evirag import lang as L  # noqa: E402
from evirag import metrics as M  # noqa: E402
from evirag.data import Paragraph, build_corpus, load_examples  # noqa: E402
from evirag.pipelines import build_pipeline  # noqa: E402
from evirag.retriever import BM25Retriever  # noqa: E402

import os  # noqa: E402

# Chọn hồ sơ bằng biến môi trường: EVIRAG_CONFIG=configs/vimqa.yaml (mặc định: tiếng Anh)
CFG_PATH = ROOT / os.environ.get("EVIRAG_CONFIG", "configs/simple.yaml")
CFG = yaml.safe_load(open(CFG_PATH, encoding="utf-8"))
L.set_lang(CFG.get("language", "en"))
EXAMPLES = load_examples(ROOT / CFG["data"])
CORPUS = build_corpus(EXAMPLES)
POOL = BM25Retriever(CORPUS)
BY_QID = {e.qid: e for e in EXAMPLES}

STATE = {"llm": None, "loading": False, "error": None}
LOCK = threading.Lock()  # một GPU: chạy tuần tự


def _load_llm():
    try:
        from evirag.llm import HFLLM

        STATE["llm"] = HFLLM(CFG["model"])
    except Exception as e:  # noqa: BLE001
        STATE["error"] = repr(e)
    finally:
        STATE["loading"] = False


app = FastAPI(title="EviRAG Lab")


@app.on_event("startup")
def _startup():
    STATE["loading"] = True
    threading.Thread(target=_load_llm, daemon=True).start()


@app.get("/api/status")
def status():
    llm = STATE["llm"]
    return {"ready": llm is not None, "loading": STATE["loading"], "error": STATE["error"],
            "model": CFG["model"], "language": CFG.get("language", "en"), "data": CFG["data"], "n_questions": len(EXAMPLES),
            "n_paragraphs": len(CORPUS), "device": getattr(llm, "device", None),
            "config": {k: CFG[k] for k in ("top_k", "max_hops", "retries", "verify", "methods", "variants")}}


@app.get("/api/questions")
def questions():
    return [{"id": e.qid, "question": e.question, "answer": e.answer, "type": e.qtype, "level": e.level,
             "gold_titles": sorted(e.gold_titles),
             "supporting_facts": [list(x) for x in e.supporting_facts]} for e in EXAMPLES]


@app.get("/api/datasets")
def datasets():
    """Danh mục bộ dữ liệu + trạng thái có/chưa có file trên máy (khớp theo mẫu tên trong `files`)."""
    cat = json.loads((ROOT / "server" / "datasets.json").read_text(encoding="utf-8"))
    for d in cat["datasets"]:
        found = [str(p.relative_to(ROOT)).replace("\\", "/") for pat in d.get("files", []) for p in ROOT.glob(pat)]
        d["local_files"] = found
        d["in_use"] = CFG["data"] in found
    return cat


@app.get("/api/corpus")
def corpus():
    return {p.title: p.sentences for p in CORPUS}


@app.get("/api/evidence-pilot")
def evidence_pilot():
    path = ROOT / "results" / "evidence_pilot" / "report.json"
    if not path.is_file():
        raise HTTPException(404, "Chưa có kết quả pilot. Chạy python scripts/run_evidence_pilot.py.")
    return FileResponse(path, media_type="application/json", headers={"Cache-Control": "no-cache"})


@app.get("/api/runs")
def runs():
    """Các lần chạy kèm meta (bộ dữ liệu, ngôn ngữ). Lần chạy cũ chưa có meta.json mặc định là HotpotQA tiếng Anh."""
    out = []
    for d in sorted((ROOT / "results").glob("*/summary.json")):
        mp = d.parent / "meta.json"
        meta = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {"data": "data/hotpot_dev_50.jsonl", "language": "en"}
        out.append({"name": d.parent.name, "mtime": d.stat().st_mtime, **meta})
    return out


@app.get("/api/runs/{run}/summary")
def run_summary(run: str):
    p = ROOT / "results" / run / "summary.json"
    if not p.exists():
        raise HTTPException(404, "run not found")
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/runs/{run}/rows")
def run_rows(run: str):
    """Mọi dòng kết quả (kèm trace) của mọi phương pháp trong một lần chạy."""
    d = ROOT / "results" / run
    if not d.exists():
        raise HTTPException(404, "run not found")
    out = {}
    for f in sorted(d.glob("*.jsonl")):
        out[f.stem] = [json.loads(line) for line in open(f, encoding="utf-8")]
    return out


class Ask(BaseModel):
    question: str
    method: str = "evi_rag"
    qid: str | None = None
    custom_paragraphs: list[dict] | None = None  # [{"title":..., "text":...}]
    top_k: int | None = None
    max_hops: int | None = None
    retries: int | None = None
    tau: float | None = None
    grounding: bool | None = None
    nli: bool | None = None
    final_check: bool | None = None


def _resolve(name: str, cfg: dict):
    var = cfg.get("variants", {}).get(name)
    if not var:
        return name, cfg
    c = copy.deepcopy(cfg)
    for k, v in var.items():
        if k == "base":
            continue
        if isinstance(v, dict):
            c.setdefault(k, {}).update(v)
        else:
            c[k] = v
    return var["base"], c


@app.post("/api/ask")
def ask(req: Ask):
    llm = STATE["llm"]
    if llm is None:
        raise HTTPException(503, "Mô hình đang được nạp, thử lại sau ít giây.")
    cfg = copy.deepcopy(CFG)
    for k in ("top_k", "max_hops", "retries"):
        if getattr(req, k) is not None:
            cfg[k] = getattr(req, k)
    v = cfg.setdefault("verify", {})
    for src, dst in (("tau", "tau"), ("grounding", "grounding"), ("nli", "nli"), ("final_check", "final_check")):
        if getattr(req, src) is not None:
            v[dst] = getattr(req, src)

    if req.custom_paragraphs:
        paras = []
        for p in req.custom_paragraphs:
            sents = [s.strip() for s in p["text"].replace("\n", " ").split(". ") if s.strip()]
            sents = [s if s.endswith((".", "?", "!")) else s + "." for s in sents]
            if sents:
                paras.append(Paragraph(p["title"].strip() or "Untitled", sents))
        if not paras:
            raise HTTPException(400, "Không có đoạn văn hợp lệ.")
        retriever = BM25Retriever(paras)
        lookup = {p.title: p.sentences for p in paras}
    else:
        retriever, lookup = POOL, {p.title: p.sentences for p in CORPUS}

    base, mcfg = _resolve(req.method, cfg)
    pipe = build_pipeline(base, llm, retriever, mcfg)

    class _Ex:  # chỉ cần các trường mà pipeline dùng
        qid = req.qid or "adhoc"
        question = req.question.strip()

    with LOCK:
        res = pipe.run(_Ex)  # type: ignore[arg-type]
    out = asdict(res)
    out["evidence_text"] = [{"title": t, "idx": i, "text": lookup.get(t, [""] * (i + 1))[i] if i < len(lookup.get(t, [])) else ""}
                            for t, i in res.evidence]
    out["method"] = req.method
    ex = BY_QID.get(req.qid) if req.qid else None
    if ex:
        out["gold"] = ex.answer
        out["em"], out["f1"] = M.em(res.pred, ex.answer), M.f1(res.pred, ex.answer)
        if res.evidence:
            p, r, f = M.sp_prf(set(res.evidence), set(ex.supporting_facts))
            out["sp"] = {"p": p, "r": r, "f1": f}
        out["gold_sp"] = [list(x) for x in ex.supporting_facts]
    return out


DIST = ROOT / "web" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if f.is_file() else DIST / "index.html")
