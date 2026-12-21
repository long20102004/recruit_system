"""Ma hoa bu ma tran token cho tieu chi JD thuoc `SCORED_TYPES` / chuc danh con thieu (rr-4.0 mo rong pham vi
BERTScore sang cau ky nang va mien nghiep vu). Chi them dong thieu, khong doi tieu chi hay dong da co.

    python -m cvmatch.stage1_prepare_documents.jd.fill_missing_tokens --db-url postgresql://.../cvmatch_rerank_v4
"""

from __future__ import annotations

import argparse
from collections import defaultdict

from cvmatch.shared.settings import load_config
from cvmatch.shared.database import connect, db_url, insert_rows, transaction
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.shared.ai_models import get_encoder
from cvmatch.shared.bertscore.stored_tokens import encode_texts, model_rev, pack
from cvmatch.shared.bertscore.prepare_text import prepare
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES


def backfill(conn, cfg, encoder, matcher) -> int:
    bs, v2 = cfg.bertscore, cfg.rerank.bertscore
    rev = model_rev(encoder, bs.layer, v2.max_tokens, mask_numbers=bs.mask_numbers,
                    canonicalize=bs.canonicalize_aliases)
    rows = conn.execute("""
        SELECT c.jd_id, c.version, c.criterion_id, c.text_raw FROM jd_criterion c JOIN jd USING (jd_id, version)
        WHERE jd.is_latest AND c.type = ANY(%s)
          AND NOT EXISTS (SELECT 1 FROM jd_criterion_tokens t WHERE t.jd_id = c.jd_id AND t.version = c.version
                          AND t.criterion_id = c.criterion_id AND t.model_rev = %s)
        """, (list(SCORED_TYPES) + ["title_level"], rev)).fetchall()
    items = [(f"{r['jd_id']}\x1f{r['version']}\x1f{r['criterion_id']}",
              prepare(r["text_raw"], matcher, canonicalize_aliases=bs.canonicalize_aliases,
                      mask_numbers=bs.mask_numbers).text) for r in rows]
    out = defaultdict(list)
    for part in encode_texts(encoder, items, layer=bs.layer, max_tokens=v2.max_tokens):
        jd_id, version, cid = part.key.split("\x1f")
        n, toks, blob = pack(part.emb)
        out[jd_id].append((jd_id, int(version), cid, part.part, rev, n, toks, blob))
    with transaction(conn) as cur:
        for values in out.values():
            insert_rows(cur, "jd_criterion_tokens", ("jd_id", "version", "criterion_id", "part", "model_rev",
                                                     "n_tokens", "tokens_json", "emb"), values, chunk=200)
    return len(rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-url", default=None)
    a = ap.parse_args(argv)
    cfg = load_config()
    url = a.db_url or db_url()
    with connect(url) as conn:
        snap = load_snapshot_db(conn, cfg.ontology_version)
        n = backfill(conn, cfg, get_encoder(cfg, fake=False), SkillMatcher(snap))
    print(f"{url.rsplit('/', 1)[-1]}: ma hoa bu {n} tieu chi")


if __name__ == "__main__":
    main()
