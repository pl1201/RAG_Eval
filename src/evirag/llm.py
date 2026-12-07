"""Bao HuggingFace causal LM (SLM) + đo chi phí + điểm P(Yes) cho kiểm chứng."""
from __future__ import annotations

import math
import time
from dataclasses import dataclass


@dataclass
class GenOut:
    text: str
    mean_logprob: float  # trung bình log-prob token sinh ra (độ tự tin "thô" của SLM)


class BaseLLM:
    """Giao diện tối thiểu; pipeline chỉ phụ thuộc vào lớp này (dễ mock khi test)."""

    def __init__(self):
        self.n_calls = 0
        self.n_gen_tokens = 0
        self.time_spent = 0.0

    def chat(self, user: str, system: str | None = None, max_new_tokens: int = 64) -> GenOut:
        raise NotImplementedError

    def yes_prob(self, user: str, system: str | None = None) -> float:
        raise NotImplementedError

    def stats(self) -> tuple[int, int, float]:
        return self.n_calls, self.n_gen_tokens, self.time_spent


class HFLLM(BaseLLM):
    def __init__(
        self, model_name: str = "Qwen/Qwen2.5-1.5B-Instruct", device: str | None = None, revision: str | None = None
    ):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        super().__init__()
        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.float16 if self.device == "cuda" else torch.float32
        self.tok = AutoTokenizer.from_pretrained(model_name, revision=revision)
        self.model = AutoModelForCausalLM.from_pretrained(model_name, dtype=dtype, revision=revision).to(self.device)
        self.model.eval()
        self.model_name = model_name
        # token id cho Yes/No (nhiều biến thể chính tả)
        self._yes = self._ids(["Yes", "yes", " Yes", " yes", "YES"])
        self._no = self._ids(["No", "no", " No", " no", "NO"])

    def _ids(self, words):
        ids = set()
        for w in words:
            enc = self.tok.encode(w, add_special_tokens=False)
            if enc:
                ids.add(enc[0])
        return sorted(ids)

    def _prompt_ids(self, user, system):
        msgs = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": user})
        text = self.tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        return self.tok(text, return_tensors="pt").to(self.device)

    def chat(self, user, system=None, max_new_tokens=64) -> GenOut:
        torch = self.torch
        t0 = time.time()
        inp = self._prompt_ids(user, system)
        with torch.no_grad():
            out = self.model.generate(
                **inp,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                top_k=None,
                return_dict_in_generate=True,
                output_scores=True,
                pad_token_id=self.tok.eos_token_id,
            )
        gen = out.sequences[0, inp["input_ids"].shape[1]:]
        lps = []
        for t, sc in enumerate(out.scores):
            lp = torch.log_softmax(sc[0].float(), dim=-1)[gen[t]].item()
            lps.append(lp)
        # bỏ token EOS khi tính độ tự tin
        if len(gen) and gen[-1].item() == self.tok.eos_token_id:
            lps = lps[:-1]
        text = self.tok.decode(gen, skip_special_tokens=True).strip()
        self.n_calls += 1
        self.n_gen_tokens += len(gen)
        self.time_spent += time.time() - t0
        return GenOut(text, sum(lps) / len(lps) if lps else 0.0)

    def yes_prob(self, user, system=None) -> float:
        """P(Yes) / (P(Yes)+P(No)) tại token đầu tiên của câu trả lời -> điểm kiểm chứng liên tục."""
        torch = self.torch
        t0 = time.time()
        inp = self._prompt_ids(user, system)
        with torch.no_grad():
            logits = self.model(**inp).logits[0, -1].float()
        p = torch.softmax(logits, dim=-1)
        py = p[self._yes].sum().item()
        pn = p[self._no].sum().item()
        self.n_calls += 1
        self.time_spent += time.time() - t0
        return py / (py + pn) if (py + pn) > 0 else 0.5


def conf_from_logprob(mean_lp: float) -> float:
    return math.exp(mean_lp)
