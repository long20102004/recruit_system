"""Xuất feature của bước 3 cho đúng các cặp (JD, CV) có nhãn trong file JSONL, để train model."""

import csv
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from uuid import UUID

from cvmatch.stage3_score_and_rank.feature_list import ALL_FEATURES

METADATA = ("jd_id", "cv_id", "grade", "label_source", "split")
COLUMNS = (*METADATA, *ALL_FEATURES, "missing_reason")
SPLITS = ("train", "dev", "test")


def read_pairs(path):
    """Doc ID trong DB, grade 0..3 hoac null, nguon va split."""
    rows = []
    seen = set()
    with Path(path).open(encoding="utf-8-sig") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                pair = json.loads(line)
                row = {key: pair[key] for key in METADATA}
                row["cv_id"] = str(UUID(row["cv_id"]))
                grade = row["grade"]
                if grade is not None and (type(grade) is not int or not 0 <= grade <= 3):
                    raise ValueError("grade phai la 0..3 hoac null")
                if (row["split"] not in SPLITS or
                        any(not isinstance(row[k], str) or not row[k].strip() for k in ("jd_id", "label_source"))):
                    raise ValueError("jd_id, label_source hoac split khong hop le")
                key = (row["jd_id"], row["cv_id"])
                if key in seen:
                    raise ValueError(f"cap trung {key}")
                seen.add(key)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
            rows.append(row)
    return rows


def stored_scores(db_connection, settings, jd_id, jd, criteria, cv_ids, snapshot=None):
    """Cham token luu san, khong lay ung vien va khong tao token moi."""
    from cvmatch.stage3_score_and_rank import step2_bertscore
    from cvmatch.stage3_score_and_rank.rank_candidates import token_version_for

    rev = token_version_for(settings, jd["embed_model"])
    jd_tokens = step2_bertscore.load_jd_tokens(db_connection, jd_id, jd["version"], rev)
    cv_tokens = step2_bertscore.load_cv_tokens(db_connection, cv_ids, rev)
    return step2_bertscore.score_top_k(jd_tokens, step2_bertscore.scored_ids(criteria), cv_tokens,
                                     title_last_n=settings.rerank.timeline.title_last_n, align=False,
                                     level_words=step2_bertscore.title_level_words(settings, snapshot))


def feature_rows(db_connection, settings, snapshot, pairs, reference_month):
    """Dung cung loi tinh trang thai va feature nhu rerank v2."""
    from cvmatch.shared.knowledge_base.relatedness import RoleGroupRelatedness, SkillRelations
    from cvmatch.stage3_score_and_rank.criteria import load_criteria
    from cvmatch.stage3_score_and_rank.step3_criterion_status import status_of_structured_criteria
    from cvmatch.stage3_score_and_rank.step1_load_cv_facts import load_cv_facts, raw_terms_for
    from cvmatch.stage3_score_and_rank.step4_features import compute_features
    from cvmatch.stage3_score_and_rank.step3_responsibility_status import load_span_meta, responsibility_status
    from cvmatch.stage3_score_and_rank.rank_candidates import document_similarities, latest_jds

    groups = defaultdict(list)
    for pair in pairs:
        groups[pair["jd_id"]].append(pair)
    jds = latest_jds(db_connection, list(groups))
    if groups.keys() != jds.keys():
        raise LookupError(f"JD khong ton tai: {groups.keys() - jds.keys()}")
    role_rel = RoleGroupRelatedness.from_config(snapshot, settings.retrieve.role)
    skill_rel = SkillRelations(snapshot)
    for jd_id, rows in groups.items():
        jd = jds[jd_id]
        cv_ids = [r["cv_id"] for r in rows]
        criteria = load_criteria(db_connection, jd_id, jd["version"])
        facts = load_cv_facts(db_connection, cv_ids, raw_terms=raw_terms_for(criteria), settings=settings)
        if set(facts) != set(cv_ids):
            raise LookupError(f"CV khong ton tai trong JD {jd_id}: {set(cv_ids) - facts.keys()}")
        scores = stored_scores(db_connection, settings, jd_id, jd, criteria, cv_ids, snapshot)
        spans = load_span_meta(db_connection, cv_ids)
        sims = document_similarities(db_connection, [(cv, jd_id, jd["version"], cv) for cv in cv_ids])
        for row in rows:
            cv = row["cv_id"]
            status = status_of_structured_criteria(criteria, facts[cv], settings=settings, snapshot=snapshot, reference_month=reference_month,
                                 role_rel=role_rel, skill_rel=skill_rel)
            status.update(responsibility_status(criteria, scores.get(cv), spans.get(cv, {}), settings=settings))
            feature = compute_features(criteria, facts[cv], scores.get(cv), status, reference_month, settings=settings, role_rel=role_rel,
                              skill_rel=skill_rel, dense_similarity=sims[cv])
            yield {**row, **feature.values,
                   "missing_reason": json.dumps(feature.missing_reason, sort_keys=True, separators=(",", ":"))}


def write_features(path, rows):
    """Ghi CSV hoac Parquet voi cung cot missing_reason dang JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix.lower() == ".csv":
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    elif path.suffix.lower() == ".parquet":
        import pyarrow as pa
        from pyarrow import parquet

        schema = pa.schema([(c, pa.int8() if c == "grade" else
                             pa.float64() if c in ALL_FEATURES else pa.string()) for c in COLUMNS])
        parquet.write_table(pa.Table.from_pylist(list(rows), schema=schema), path)
    else:
        raise ValueError("--out phai co duoi .csv hoac .parquet")


def cmd_export_features(args):
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import DEFAULT_DB_URL, connect
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db

    settings = load_settings(args.config_dir)
    pairs = read_pairs(args.pairs)
    with connect(args.kb_url or DEFAULT_DB_URL) as db_connection:
        snapshot = load_snapshot_db(db_connection, settings.ontology_version)
    with connect(args.url) as db_connection, db_connection.transaction():
        db_connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        rows = list(feature_rows(db_connection, settings, snapshot, pairs, args.reference_month or date.today().strftime("%Y-%m")))
    write_features(args.out, rows)
    print(f"{len(rows)} cap -> {args.out}")
    return 0
