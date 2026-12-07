"""Tải HotpotQA (distractor, validation) và lấy mẫu ngẫu nhiên có seed cố định.

    python scripts/prepare_data.py --n 50 --seed 42
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evirag.data import sample_hotpot  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "data"))
    args = ap.parse_args()

    from datasets import load_dataset

    ds = load_dataset("hotpotqa/hotpot_qa", "distractor", split="validation")
    rows = sample_hotpot(ds, args.n, args.seed)
    out = Path(args.out) / f"hotpot_dev_{args.n}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    types = {}
    for r in rows:
        types[r["type"]] = types.get(r["type"], 0) + 1
    print(f"Saved {len(rows)} examples -> {out}  {types}")


if __name__ == "__main__":
    main()
