"""Lam nong mo hinh, token theo CV/JD duoc tinh khi nap du lieu."""

from cvmatch.stage3_score_and_rank.step5_ranker_model import Ranker


def warm_models(cfg, encoder) -> dict:
    """Nap hai ranker va chay mot mau encoder ngan."""
    ranker = cfg.rerank.ranker
    for model in ("F", ranker.fallback):
        Ranker.load(cfg.config_dir / ranker.model_dir, model, ranker.model_rev)
    encoder.token_embeddings(["Java"], layer=cfg.bertscore.layer, max_len=cfg.rerank.bertscore.max_tokens)
    return {"state": "done", "texts": 1}
