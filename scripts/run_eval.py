"""Chạy đánh giá: python scripts/run_eval.py --config configs/simple.yaml [--limit 10] [--methods evi_rag]"""
import argparse
import copy
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evirag import lang as L  # noqa: E402
from evirag import metrics as M  # noqa: E402
from evirag.data import build_corpus, load_examples  # noqa: E402
from evirag.pipelines import build_pipeline  # noqa: E402
from evirag.retriever import BM25Retriever  # noqa: E402


def resolve_method(name: str, cfg: dict) -> tuple[str, dict]:
    """Biến thể (ablation) = pipeline gốc + ghi đè cấu hình (khai báo trong `variants`)."""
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


def score(ex, res, abstain_tau):
    gold_sp = set(ex.supporting_facts)
    r = {"qid": ex.qid, "type": ex.qtype, "gold": ex.answer, "pred": res.pred,
         "em": M.em(res.pred, ex.answer), "f1": M.f1(res.pred, ex.answer),
         "conf": res.conf, "conf_tok": res.conf_tok,
         "title_recall": M.title_recall(set(res.retrieved_titles), ex.gold_titles) if res.retrieved_titles else None,
         "ans_in_ctx": M.answer_in_text(res.pred, res.context_text) if res.context_text else False,
         "n_hops": res.n_hops, "n_failed_hops": res.n_failed_hops, "n_calls": res.n_calls,
         "latency": res.latency, "abstained": res.conf < abstain_tau}
    if res.evidence:
        p, rc, f = M.sp_prf(set(res.evidence), gold_sp)
        r.update(sp_p=p, sp_r=rc, sp_f1=f)
    return r


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def summarize(rows, abstain_tau):
    n = len(rows)
    ans = [r for r in rows if not r["abstained"]]
    s = {"n": n, "EM": mean(r["em"] for r in rows), "F1": mean(r["f1"] for r in rows),
         "SP_F1": mean(r.get("sp_f1") for r in rows), "SP_P": mean(r.get("sp_p") for r in rows),
         "SP_R": mean(r.get("sp_r") for r in rows),
         "title_recall": mean(r["title_recall"] for r in rows),
         "ans_in_ctx": mean(float(r["ans_in_ctx"]) for r in rows),
         "hallucination": mean(float((r["f1"] < 0.5) and r["ans_in_ctx"] is False) for r in rows),
         "avg_calls": mean(r["n_calls"] for r in rows), "avg_latency_s": mean(r["latency"] for r in rows),
         "avg_hops": mean(r["n_hops"] for r in rows), "failed_hop_rate": mean(r["n_failed_hops"] > 0 for r in rows)}
    correct = [int(r["f1"] >= 0.5) for r in rows]
    for key in ("conf", "conf_tok"):
        sc = [r[key] for r in rows]
        s[f"AUROC_{key}"] = M.auroc(sc, correct)
        for k, v in M.risk_coverage(sc, [r["f1"] for r in rows]).items():
            s[f"{k}_{key}"] = v
    s["coverage@tau"] = len(ans) / n if n else 0
    s["F1_answered@tau"] = mean(r["f1"] for r in ans)
    by_type = {}
    for t in sorted({r["type"] for r in rows}):
        sub = [r for r in rows if r["type"] == t]
        by_type[t] = {"n": len(sub), "EM": mean(r["em"] for r in sub), "F1": mean(r["f1"] for r in sub)}
    s["by_type"] = by_type
    return s


def fmt(x, d=3):
    return "-" if x is None else f"{x:.{d}f}"


def write_md(summ, path, cfg):
    cols = [("EM", "EM"), ("F1", "F1"), ("SP_F1", "SP-F1"), ("title_recall", "TitleRec"), ("ans_in_ctx", "AnsInCtx"),
            ("AUROC_conf", "AUROC(conf)"), ("AUROC_conf_tok", "AUROC(tok)"), ("aurc_conf", "AURC(conf)↓"),
            ("aurc_conf_tok", "AURC(tok)↓"), ("avg_calls", "Calls"), ("avg_latency_s", "Sec/q")]
    lines = [f"Model: `{cfg['model']}` | N={next(iter(summ.values()))['n']} | corpus={cfg.get('corpus_scope')} | "
             f"top_k={cfg['top_k']} | max_hops={cfg['max_hops']}\n",
             "| Method | " + " | ".join(c[1] for c in cols) + " |", "|---|" + "---|" * len(cols)]
    for m, s in summ.items():
        lines.append(f"| {m} | " + " | ".join(fmt(s.get(k), 2 if k in ("avg_calls", "avg_latency_s") else 3) for k, _ in cols) + " |")
    lines.append("\nTheo loại câu hỏi (F1):\n")
    types = sorted({t for s in summ.values() for t in s["by_type"]})
    lines.append("| Method | " + " | ".join(types) + " |")
    lines.append("|---|" + "---|" * len(types))
    for m, s in summ.items():
        lines.append(f"| {m} | " + " | ".join(
            f"{fmt(s['by_type'].get(t, {}).get('F1'))} (n={s['by_type'].get(t, {}).get('n', 0)})" for t in types) + " |")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs" / "simple.yaml"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--methods", nargs="*", default=None)
    ap.add_argument("--run-name", default=None)
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config, encoding="utf-8"))
    L.set_lang(cfg.get("language", "en"))  # trước khi dựng retriever / chấm điểm
    examples = load_examples(ROOT / cfg["data"])
    corpus = build_corpus(examples)
    if args.limit:
        examples = examples[: args.limit]
    run_dir = ROOT / "results" / (args.run_name or cfg.get("run_name", "run"))
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "meta.json").write_text(json.dumps({"data": cfg["data"], "language": cfg.get("language", "en"),
                                                   "model": cfg["model"], "n": len(examples)}, ensure_ascii=False), encoding="utf-8")
    print(f"[data] {len(examples)} questions, corpus={len(corpus)} paragraphs -> {run_dir}", flush=True)

    from evirag.llm import HFLLM

    llm = HFLLM(cfg["model"])
    retriever = BM25Retriever(corpus)
    methods = args.methods or cfg["methods"]
    abstain_tau = cfg.get("abstain_tau", 0.0)
    summ = {}
    for m in methods:
        base, mcfg = resolve_method(m, cfg)
        pipe = build_pipeline(base, llm, retriever, mcfg)
        out_path = run_dir / f"{m}.jsonl"
        done = {}
        if out_path.exists():  # resume
            for line in open(out_path, encoding="utf-8"):
                d = json.loads(line)
                done[d["qid"]] = d
        t0 = time.time()
        with open(out_path, "a", encoding="utf-8") as f:
            for i, ex in enumerate(examples, 1):
                if ex.qid in done:
                    continue
                res = pipe.run(ex)
                row = score(ex, res, abstain_tau)
                row["res"] = asdict(res)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                done[ex.qid] = row
                print(f"[{m}] {i}/{len(examples)} f1={row['f1']:.2f} pred={res.pred!r} gold={ex.answer!r} "
                      f"conf={res.conf:.2f} calls={res.n_calls} ({time.time()-t0:.0f}s)", flush=True)
        rows = [done[ex.qid] for ex in examples if ex.qid in done]
        # tính lại abstained theo tau hiện hành
        for r in rows:
            r["abstained"] = r["conf"] < abstain_tau
        summ[m] = summarize(rows, abstain_tau)
    (run_dir / "summary.json").write_text(json.dumps(summ, indent=2, ensure_ascii=False), encoding="utf-8")
    write_md(summ, run_dir / "summary.md", cfg)
    print("\n" + (run_dir / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
