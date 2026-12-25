"""Bo nho token (CVMATCH_TOKEN_CACHE): tat thi doc DB moi lan, bat thi moi phien ban JD / CV chi doc mot lan."""

from types import SimpleNamespace

import numpy as np
import pytest

from cvmatch.shared.ai_models.encoder_interface import TokenEmb
from cvmatch.stage3_score_and_rank import step2_bertscore as core


@pytest.fixture
def db(monkeypatch):
    calls = []

    def fetch(conn, sql, params):
        ids = params[0]
        calls.append(list(ids))
        owner = "jd_id" if "jd_criterion_tokens" in sql else "cv_id"
        name = "criterion_id" if owner == "jd_id" else "span_key"
        return [{owner: i, name: "R01", "part": p} for i in ids if i != "thieu" for p in (1, 0)]

    monkeypatch.setattr(core, "_fetch", fetch)
    monkeypatch.setattr(core, "_unpack_rows", lambda rows: [
        TokenEmb(tokens=[f"t{r['part']}"], offsets=[(0, 1)], emb=np.full((1, 4), 0.5, np.float32)) for r in rows])
    return SimpleNamespace(calls=calls)


def use(monkeypatch, size):
    monkeypatch.setattr(core, "TOKENS", core.TokenCache(size))


def test_off_reads_everything_in_one_query_each_time(db, monkeypatch):
    use(monkeypatch, 0)
    ids = {f"jd{i}": 1 for i in range(10)}
    for _ in range(2):
        out = core.load_jd_tokens_many(None, ids, "rev")
        assert list(out) == list(ids) and out["jd0"]["R01"].tokens == ["t0", "t1"]
    assert [len(c) for c in db.calls] == [10, 10]


def test_on_reads_each_version_once(db, monkeypatch):
    use(monkeypatch, 50)
    ids = {f"jd{i}": 1 for i in range(6)}
    first = core.load_jd_tokens_many(None, ids, "rev")
    assert core.load_jd_tokens_many(None, ids, "rev") == first
    assert [len(c) for c in db.calls] == [4, 2]
    core.load_jd_tokens_many(None, {"jd0": 2}, "rev")       # phien ban moi
    core.load_jd_tokens_many(None, {"jd0": 1}, "rev2")      # encoder moi
    assert db.calls[2:] == [["jd0"], ["jd0"]]


def test_timeout_keeps_what_was_read(db, monkeypatch):
    use(monkeypatch, 50)

    def tick():
        raise TimeoutError

    ids = {f"jd{i}": 1 for i in range(6)}
    with pytest.raises(TimeoutError):
        core.load_jd_tokens_many(None, ids, "rev", tick=tick)
    core.load_jd_tokens_many(None, ids, "rev")
    assert db.calls == [["jd0", "jd1", "jd2", "jd3"], ["jd4", "jd5"]]


def test_missing_tokens_are_not_remembered_and_deleted_cv_is_dropped(db, monkeypatch):
    use(monkeypatch, 50)
    assert core.load_jd_tokens_many(None, {"thieu": 1}, "rev") == {"thieu": {}}
    core.load_jd_tokens_many(None, {"thieu": 1}, "rev")
    assert core.load_cv_tokens(None, ["cv1", "thieu"], "rev").keys() == {"cv1"}
    core.TOKENS.drop("cv1")
    core.load_cv_tokens(None, ["cv1"], "rev")
    assert db.calls == [["thieu"], ["thieu"], ["cv1", "thieu"], ["cv1"]]


def test_cache_is_bounded(db, monkeypatch):
    use(monkeypatch, 2)
    core.load_jd_tokens_many(None, {"a": 1, "b": 1, "c": 1}, "rev")
    db.calls.clear()
    core.load_jd_tokens_many(None, {"c": 1, "a": 1}, "rev")
    assert db.calls == [["a"]]
