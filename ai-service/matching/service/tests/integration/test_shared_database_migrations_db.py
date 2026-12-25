import pytest

from cvmatch.shared.database import connect, list_tables, migrate

pytestmark = pytest.mark.db

KB_TABLES = {"kb_version", "skill_ontology", "role_title_map", "role_distance", "major_group",
             "ambiguous_aliases"}
# 17 bang cua tien xu ly (thiet ke 03 "Cac bang")
PREP_TABLES = {"cv", "cv_meta", "cv_experience", "cv_education", "cv_skill", "cv_bullet",
               "cv_vector", "cv_summary_sentence", "cv_language",
               "jd", "jd_meta", "jd_skill", "jd_responsibility", "jd_requirement_item", "jd_vector",
               "unknown_skill", "ingest_log"}
RETRIEVE_TABLES = {"match_run"}
RERANK_TABLES = {"rerank_run", "rerank_feature", "rerank_result"}
# Matching v2 (plan M01, migration 011)
V2_TABLES = {"cv_role_fit", "cv_skill_evidence", "cv_text_search", "cv_span_tokens", "jd_query", "jd_criterion",
             "jd_skill_requirement", "jd_criterion_tokens", "retrieval_candidate", "rerank_criterion"}


def test_migrate_creates_all_tables_and_is_idempotent(fresh_db_url):
    ran = migrate(fresh_db_url)
    assert ran[0].startswith("001") and ran[-1] == "018_role_group_from_text.sql" and len(ran) == 18
    assert migrate(fresh_db_url) == []  # chay lai khong lam gi

    with connect(fresh_db_url, autocommit=True) as db_connection:
        tables = set(list_tables(db_connection))
    assert len(PREP_TABLES) == 17          # 17 bang thiet ke + cv_summary_sentence (prep-1.1, T15) + cv_language (S09)
    expected = KB_TABLES | PREP_TABLES | RETRIEVE_TABLES | RERANK_TABLES | V2_TABLES | {"schema_migrations"}
    assert tables == expected


def test_halfvec_roundtrip(fresh_db_url):
    import numpy as np
    from pgvector import HalfVector

    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        with db_connection.transaction():
            db_connection.execute(
                "INSERT INTO cv(cv_id, content_hash, ontology_version, pipeline_version, embed_model)"
                " VALUES ('00000000-0000-0000-0000-000000000001', 'h', 'kb-test', 'prep-1.0', 'bge-m3@x')"
            )
            vec = np.linspace(-1, 1, 1024, dtype=np.float32)
            db_connection.execute(
                "INSERT INTO cv_vector(cv_id, dense, embed_model) VALUES (%s, %s, %s)",
                ("00000000-0000-0000-0000-000000000001", HalfVector(vec), "bge-m3@x"),
            )
        row = db_connection.execute("SELECT dense FROM cv_vector").fetchone()
        got = np.asarray(row["dense"].to_list(), dtype=np.float32)
    assert got.shape == (1024,)
    assert np.allclose(got, vec, atol=1e-3)


def test_transaction_rolls_back_everything(fresh_db_url):
    from cvmatch.shared.database import transaction

    migrate(fresh_db_url)
    with connect(fresh_db_url) as db_connection:
        with pytest.raises(Exception):
            with transaction(db_connection) as cur:
                cur.execute(
                    "INSERT INTO cv(cv_id, content_hash, ontology_version, pipeline_version, embed_model)"
                    " VALUES ('00000000-0000-0000-0000-000000000002', 'h', 'kb', 'p', 'e')"
                )
                cur.execute("INSERT INTO cv_meta(cv_id, level_rank) VALUES "
                            "('00000000-0000-0000-0000-000000000002', 9)")  # vi pham CHECK
        n = db_connection.execute("SELECT count(*) AS n FROM cv").fetchone()["n"]
    assert n == 0
