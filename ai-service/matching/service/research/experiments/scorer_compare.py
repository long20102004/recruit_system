"""Compare five scorers on the golden set (D5) and on the cost set (D6), same GPU, same settings.

    python research/experiments/scorer_compare.py --out out/scorers.json [--batch 16] [--repeats 3]

BERTScore backbones go through the serving engine (BertScorer, recall, no IDF, no rescale, bare input);
cross-encoders replace `recall_matrix` with sigmoid(logit) of every (JD, CV) pair. fp32 for all models.
D6 = cvmatch.evaluation.golden.runner.benchmark: 1 JD x 3 responsibilities x 200 CVs x 8 bullets (S2, 4,800 pairs),
timed with an empty token cache; the median of `repeats` runs is reported, after one untimed warm-up.
"""

from __future__ import annotations

import argparse
import gc
import json
import platform
import statistics
from pathlib import Path

import numpy as np
import torch

from cvmatch.core.config import load_config
from cvmatch.core.models.bge_m3 import BgeM3
from cvmatch.evaluation.golden.runner import SPLITS, benchmark, run_golden
from cvmatch.rerank.bertscore.engine import BertScorer

MODELS = [
    ("xlm-roberta-large", "bertscore", "FacebookAI/xlm-roberta-large", 17, 512),   # layer 17 = bert-score default
    ("BGE-M3", "bertscore", "BAAI/bge-m3", 24, 2048),
    ("bge-reranker-v2-m3", "cross", "BAAI/bge-reranker-v2-m3", None, 2048),
    ("ViRanker", "cross", "namdp-ptit/ViRanker", None, 2048),
    ("Vietnamese_Reranker", "cross", "AITeamVN/Vietnamese_Reranker", None, 2048),
]


class PlainEncoder(BgeM3):
    """Token embeddings only (no sparse head), so any XLM-R checkpoint can be the backbone."""

    def __init__(self, model_id: str, batch_size: int):
        from transformers import AutoModel, AutoTokenizer

        self.torch, self.device, self.model_id, self.revision = torch, "cuda", model_id, None
        self.batch_size, self.max_len, self._key = batch_size, 512, model_id
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModel.from_pretrained(model_id, dtype=torch.float32).to("cuda").eval()
        self._special_ids = set(self.tokenizer.all_special_ids)


class _NoCache:
    max_bytes, conn = 0, None

    def __init__(self, *_):
        pass


class CrossScorer:
    """Same interface as BertScorer.recall_matrix; nothing can be cached per side."""

    def __init__(self, model_id: str, cfg, batch_size: int, max_len: int):
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self.cfg, self.batch, self.cache = cfg, batch_size, _NoCache()
        self.tok = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_id, dtype=torch.float32).to("cuda").eval()
        self.max_len = min(max_len, self.model.config.max_position_embeddings - 2)

    @torch.inference_mode()
    def recall_matrix(self, jd: list[str], cv: list[str]) -> np.ndarray:
        pairs = [(j, c) for j in jd for c in cv]
        order = sorted(range(len(pairs)), key=lambda i: len(pairs[i][0]) + len(pairs[i][1]))
        out = np.zeros(len(pairs), dtype=np.float32)
        for s in range(0, len(order), self.batch):
            idx = order[s:s + self.batch]
            enc = self.tok([pairs[i][0] for i in idx], [pairs[i][1] for i in idx], padding=True, truncation=True,
                           max_length=self.max_len, return_tensors="pt").to("cuda")
            out[idx] = torch.sigmoid(self.model(**enc).logits.view(-1)).float().cpu().numpy()
        return out.reshape(len(jd), len(cv))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--repeats", type=int, default=3)
    a = ap.parse_args()
    base = load_config(None, overrides={"bertscore": {"canonicalize_aliases": False, "mask_numbers": False}}).bertscore
    import transformers

    res = {"gpu": torch.cuda.get_device_name(0), "torch": torch.__version__, "transformers": transformers.__version__,
           "python": platform.python_version(), "dtype": "fp32", "batch": a.batch, "repeats": a.repeats, "models": {}}
    for name, kind, mid, layer, max_len in MODELS:
        if kind == "cross":
            sc = CrossScorer(mid, base, a.batch, max_len)
        else:
            sc = BertScorer(PlainEncoder(mid, a.batch),
                            base.model_copy(update={"model": mid, "model_short": name, "layer": layer, "max_len": max_len}))
        rep = run_golden(sc, bare=True)
        benchmark(sc, n_cv=20)
        runs = [benchmark(sc) for _ in range(a.repeats)]
        cold = statistics.median(r["cold_s"] for r in runs)
        res["models"][name] = {
            "id": mid, "kind": kind, "layer": layer, "passed": {s: "%d/%d" % rep.passed(s) for s in SPLITS},
            "failed": {s: rep.failed_ids(s) for s in SPLITS}, "span": rep.span,
            "cold_s": cold, "ms_per_cv": round(cold / 200 * 1000, 1), "peak_gpu_mb": runs[0]["peak_gpu_mb"], "runs": runs,
            "golden": {r.id: {"S1": r.scores["S1"], "S2": r.scores["S2"], "S3": r.scores["S3"],
                              "msg": r.message} for r in rep.results}}
        print(name, {k: res["models"][name][k] for k in ("passed", "failed", "cold_s", "ms_per_cv", "peak_gpu_mb")}, flush=True)
        del sc
        gc.collect()
        torch.cuda.empty_cache()
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
