"""Ma hoa bu ma tran token cho tieu chi JD thuoc `SCORED_TYPES` / chuc danh con thieu (rr-4.0 mo rong pham vi
BERTScore sang cau ky nang va mien nghiep vu). Chi them dong thieu, khong doi tieu chi hay dong da co.

    python -m cvmatch.stage1_prepare_documents.jd.fill_missing_tokens --db-url postgresql://.../cvmatch_rerank_v4
"""

from __future__ import annotations

import argparse
from collections import defaultdict

from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect, db_url, insert_rows, transaction
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.shared.ai_models import get_encoder
from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, token_matrix_version, pack_tokens
from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore
from cvmatch.stage3_score_and_rank.step2_bertscore import SCORED_TYPES


def backfill(db_connection, settings, encoder, matcher) -> int:
    bertscore_settings, v2 = settings.bertscore, settings.rerank.bertscore
    rev = token_matrix_version(encoder, bertscore_settings.layer, v2.max_tokens, mask_numbers=bertscore_settings.mask_numbers,
                    canonicalize=bertscore_settings.canonicalize_aliases)
    rows = db_connection.execute("""
        SELECT c.jd_id, c.version, c.criterion_id, c.text_raw FROM jd_criterion c JOIN jd USING (jd_id, version)
        WHERE jd.is_latest AND c.type = ANY(%s)
          AND NOT EXISTS (SELECT 1 FROM jd_criterion_tokens t WHERE t.jd_id = c.jd_id AND t.version = c.version
                          AND t.criterion_id = c.criterion_id AND t.model_rev = %s)
        """, (list(SCORED_TYPES) + ["title_level"], rev)).fetchall()
    items = [(f"{r['jd_id']}\x1f{r['version']}\x1f{r['criterion_id']}",
              prepare_for_bertscore(r["text_raw"], matcher, canonicalize_aliases=bertscore_settings.canonicalize_aliases,
                      mask_numbers=bertscore_settings.mask_numbers).text) for r in rows]
    out = defaultdict(list)
    for part in encode_token_matrices(encoder, items, layer=bertscore_settings.layer, max_tokens=v2.max_tokens):
        jd_id, version, cid = part.key.split("\x1f")
        n, toks, blob = pack_tokens(part.emb)
        out[jd_id].append((jd_id, int(version), cid, part.part, rev, n, toks, blob))
    with transaction(db_connection) as cur:
        for values in out.values():
            insert_rows(cur, "jd_criterion_tokens", ("jd_id", "version", "criterion_id", "part", "model_rev",
                                                     "n_tokens", "tokens_json", "emb"), values, chunk=200)
    return len(rows)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-url", default=None)
    a = ap.parse_args(argv)
    settings = load_settings()
    url = a.db_url or db_url()
    with connect(url) as db_connection:
        kb_snapshot = load_snapshot_db(db_connection, settings.ontology_version)
        n = backfill(db_connection, settings, get_encoder(settings, fake=False), SkillMatcher(kb_snapshot))
    print(f"{url.rsplit('/', 1)[-1]}: ma hoa bu {n} tieu chi")


if __name__ == "__main__":
    main()
