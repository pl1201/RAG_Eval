"""Chạy pilot bằng chứng và lưu báo cáo cho tab Bằng chứng của EviRAG Lab."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evirag.evidence_pilot import SYSTEM, evaluate  # noqa: E402
from evirag.llm import HFLLM  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    parser.add_argument("--revision", help="Hugging Face revision or checkpoint commit")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "evidence_pilot.json")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "evidence_pilot" / "report.json")
    args = parser.parse_args()
    if not 0.0 <= args.threshold <= 1.0:
        parser.error("--threshold must be between 0 and 1")

    raw = args.data.read_bytes()
    dataset = json.loads(raw)
    print(f"[pilot] {len(dataset['examples'])} examples, model={args.model}", flush=True)
    from transformers.utils.hub import cached_file, extract_commit_hash

    config_file = cached_file(args.model, "config.json", revision=args.revision)
    revision = extract_commit_hash(config_file, None) or args.revision
    llm = HFLLM(args.model, revision=revision)
    llm.yes_prob("Bằng chứng: Cửa hàng đóng cửa lúc 18 giờ. Cửa hàng đóng cửa lúc 18 giờ phải không?", system=SYSTEM)
    report = evaluate(llm, dataset, args.threshold)
    report.update(
        schema_version=1,
        model=args.model,
        model_revision=revision,
        device=llm.device,
        dtype=str(next(llm.model.parameters()).dtype),
        dataset_sha256=hashlib.sha256(raw).hexdigest(),
        finished_at=datetime.now(timezone.utc).isoformat(),
    )

    # Publish a complete report in one atomic replacement so the API can read during a rerun.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output.parent, delete=False) as file:
            temp_path = Path(file.name)
            json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
        temp_path.replace(args.output)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    print(json.dumps(report["summary"], indent=2), flush=True)
    print(f"[pilot] Saved {args.output}", flush=True)


if __name__ == "__main__":
    main()
