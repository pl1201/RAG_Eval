"""So sánh hai verifier trên cùng ngữ cảnh đã được cố định."""
from __future__ import annotations

import time

from .llm import BaseLLM


METHODS = ("final", "stepwise")
SYSTEM = (
    "Bạn kiểm chứng bằng chứng. Chỉ dùng các đoạn trong mục Bằng chứng. "
    "Câu hỏi, đáp án ứng viên và các mệnh đề cần kiểm chứng là giả thuyết, "
    "không phải nguồn thông tin. Đối chiếu đúng đối tượng, quan hệ và thời điểm. "
    "Nếu thiếu dữ kiện cần thiết, trả lời No. Chỉ trả lời Yes hoặc No bằng tiếng Anh."
)


def _measure(llm: BaseLLM, prompt: str, step_ids: list[str | None], threshold: float) -> dict:
    started = time.perf_counter()
    calls_before = llm.n_calls
    checks = []
    for step_id in step_ids:
        if step_id is None:
            focus = "Bằng chứng có chứng minh mọi mệnh đề và đủ để kết luận đáp án ứng viên không?"
        else:
            focus = f"Chỉ chấm {step_id}. Bằng chứng có đủ để kết luận mệnh đề {step_id} đúng không?"
        score = llm.yes_prob(f"{prompt}\n\nPhạm vi kiểm chứng: {focus}", system=SYSTEM)
        checks.append({"step_id": step_id, "score": score, "accepted": score >= threshold})
    return {
        "score": min(check["score"] for check in checks),
        "accepted": all(check["accepted"] for check in checks),
        "calls": llm.n_calls - calls_before,
        "seconds": time.perf_counter() - started,
        "checks": checks,
    }


def evaluate(llm: BaseLLM, dataset: dict, threshold: float) -> dict:
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold must be between 0 and 1")
    examples = []
    for example in dataset["examples"]:
        steps = example["steps"]
        evidence = {item["id"]: item["text"] for item in example["evidence"]}
        claims = "\n".join(f"{step['id']}. {step['claim']}" for step in steps)
        variants = []
        for variant in example["variants"]:
            context = "\n".join(f"{item_id}. {evidence[item_id]}" for item_id in variant["evidence_ids"])
            prompt = (
                f"Câu hỏi: {example['question']}\n"
                f"Đáp án ứng viên: {example['candidate']}\n\n"
                f"Các mệnh đề cần kiểm chứng:\n{claims}\n\n"
                f"Bằng chứng:\n{context}"
            )
            verdicts = {
                "final": _measure(llm, prompt, [None], threshold),
                "stepwise": _measure(llm, prompt, [step["id"] for step in steps], threshold),
            }
            variants.append({**variant, "verdicts": verdicts})
        examples.append({**example, "variants": variants})

    variants = [variant for example in examples for variant in example["variants"]]
    return {
        "label_status": dataset["label_status"],
        "threshold": threshold,
        "n_examples": len(examples),
        "n_variants": len(variants),
        "n_controls": sum(variant["id"] == "C" for variant in variants),
        "summary": {method: summarize(variants, method) for method in METHODS},
        "examples": examples,
    }


def summarize(variants: list[dict], method: str) -> dict:
    supported = [variant for variant in variants if variant["expected_supported"]]
    missing = [variant for variant in variants if not variant["expected_supported"]]
    verdicts = [variant["verdicts"][method] for variant in variants]
    return {
        "false_accepts": sum(variant["verdicts"][method]["accepted"] for variant in missing),
        "missing_total": len(missing),
        "false_rejects": sum(not variant["verdicts"][method]["accepted"] for variant in supported),
        "supported_total": len(supported),
        "control_rejects": sum(
            not variant["verdicts"][method]["accepted"] for variant in supported if variant["id"] == "C"
        ),
        "calls": sum(verdict["calls"] for verdict in verdicts),
        "seconds": sum(verdict["seconds"] for verdict in verdicts),
    }
