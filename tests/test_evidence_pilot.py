from collections import deque
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evirag.evidence_pilot import evaluate
from evirag.llm import BaseLLM


class ScriptedScores(BaseLLM):
    def __init__(self, scores):
        super().__init__()
        self.scores = deque(scores)
        self.prompts = []

    def yes_prob(self, user, system=None):
        self.prompts.append(user)
        self.n_calls += 1
        return self.scores.popleft()


def test_evidence_pilot_uses_visible_context_and_counts_both_errors():
    dataset = {"label_status": "provisional", "examples": [{
        "id": "01",
        "question": "Which destination?",
        "candidate": "Station A",
        "steps": [{"id": "S1", "claim": "The route is Line 1."}, {"id": "S2", "claim": "Line 1 serves Station A."}],
        "evidence": [
            {"id": "E1", "text": "The bus ticket is for Line 1."},
            {"id": "E2", "text": "The destination of Line 1 is Station A."},
            {"id": "E3", "text": "Irrelevant note."},
        ],
        "variants": [
            {"id": "A", "evidence_ids": ["E1", "E2", "E3"], "expected_supported": True},
            {"id": "B", "evidence_ids": ["E1", "E3"], "expected_supported": False, "expected_reason": "LABEL_SENTINEL"},
            {"id": "C", "evidence_ids": ["E1", "E2"], "expected_supported": True},
        ],
    }]}
    llm = ScriptedScores([0.8, 0.6, 0.5, 0.7, 0.6, 0.49, 0.3, 0.7, 0.7])

    report = evaluate(llm, dataset, threshold=0.5)

    assert report["n_variants"] == 3 and report["n_controls"] == 1
    assert report["summary"]["final"]["false_accepts"] == 1
    assert report["summary"]["final"]["false_rejects"] == report["summary"]["final"]["control_rejects"] == 1
    assert report["summary"]["stepwise"]["false_accepts"] == report["summary"]["stepwise"]["false_rejects"] == 0
    assert report["summary"]["stepwise"]["calls"] == 6
    assert report["examples"][0]["variants"][1]["verdicts"]["stepwise"]["score"] == 0.49
    assert all("The destination of Line 1 is Station A." not in prompt for prompt in llm.prompts[3:6])
    assert not any("LABEL_SENTINEL" in prompt for prompt in llm.prompts)
