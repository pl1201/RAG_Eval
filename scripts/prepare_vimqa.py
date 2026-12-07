"""Tải VIMQA (tiếng Việt, định dạng HotpotQA) từ Hugging Face và chuyển sang schema của dự án.

    python scripts/prepare_vimqa.py --split validation --n 100 --seed 42

Nguồn: https://huggingface.co/datasets/nguyenlab/vimqa  (giấy phép CC BY-NC-SA 4.0: PHI THƯƠNG MẠI).
Mỗi câu có 10 đoạn (2 gold + 8 gây nhiễu) và supporting facts mức câu.
"""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evirag import lang as L  # noqa: E402

SPLITS = {"validation": "data/validation-00000-of-00001.parquet", "test": "data/test-00000-of-00001.parquet",
          "train": "data/train-00000-of-00001.parquet"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="validation", choices=list(SPLITS))
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "data"))
    args = ap.parse_args()

    import pandas as pd
    from huggingface_hub import hf_hub_download

    path = hf_hub_download("nguyenlab/vimqa", SPLITS[args.split], repo_type="dataset",
                           local_dir=str(ROOT / "data" / "raw" / "vimqa"))
    df = pd.read_parquet(path)
    idx = list(range(len(df)))
    random.Random(args.seed).shuffle(idx)

    L.set_lang("vi")
    rows, kinds = [], {}
    for i in idx[: args.n]:
        r = df.iloc[i]
        ctx, sf = r["context"], r["supporting_facts"]
        titles = [str(t) for t in ctx["title"]]
        paras = [{"title": t, "sentences": [str(x) for x in s]} for t, s in zip(titles, ctx["sentences"])]
        ans = str(r["answer"])
        # 'type' của VIMQA đều là bridge -> phân loại lại theo dạng đáp án để có thống kê hữu ích
        kind = "yes/no" if L.canon_yesno(L.nfc(ans).lower()) in ("yes", "no") else "span"
        kinds[kind] = kinds.get(kind, 0) + 1
        rows.append({
            "id": str(r["id"]), "question": str(r["question"]), "answer": ans, "type": kind,
            "level": "", "orig_type": str(r["type"]), "paragraphs": paras,
            "supporting_facts": [[str(t), int(k)] for t, k in zip(sf["title"], sf["sent_id"])],
        })

    out = Path(args.out) / f"vimqa_{'dev' if args.split == 'validation' else args.split}_{args.n}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Saved {len(rows)} examples -> {out}  {kinds}")


if __name__ == "__main__":
    main()
