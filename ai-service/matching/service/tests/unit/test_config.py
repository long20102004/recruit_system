import pytest
from pydantic import ValidationError

from cvmatch.shared.settings import load_config


def test_default_config_loads_with_design_values():
    cfg = load_config()
    # 11 muc 1.1
    assert cfg.prep.ev.in_description == 1.0
    assert cfg.prep.ev.in_technologies == 0.8
    assert cfg.prep.ev.listed_only == 0.6
    assert (cfg.prep.w_imp.core, cfg.prep.w_imp.medium, cfg.prep.w_imp.minor) == (1.0, 0.7, 0.4)
    assert cfg.prep.bullet.min_words == 4
    assert cfg.retrieve.version == "retrieve-2.1"
    assert cfg.retrieve.modes.sourcing.K == 200
    assert cfg.retrieve.modes.applicant.bypass_max == 300
    assert cfg.retrieve.fusion.k == 60
    assert cfg.rerank.version == "rr-4.0"
    assert cfg.rerank.ranker.model_rev == "6.0"


def test_legacy_config_keys_rejected():
    with pytest.raises(ValidationError, match="weights"):
        load_config(overrides={"rerank": {"weights": {"A1": 0.5}}})


def test_bertscore_config_key():
    cfg = load_config()
    key = cfg.bertscore.key()
    # mau thiet ke 00 muc 3.4 + co doi alias, dau vao, kieu so
    assert key == "bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1/alias1/text_raw/fp32"
    assert key.startswith("bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1")


def test_versions_bundle():
    v = load_config().versions
    assert v.pipeline_version == "prep-2.1"
    assert v.embed_model == "bge-m3@5617a9f61b"
    assert v.rerank_config_version == "rr-4.0"
    assert v.ontology_version == load_config().ontology_version  # lay tu active.yaml


def test_config_hash_stable_and_sensitive():
    a = load_config().config_hash()
    assert a == load_config().config_hash()
    b = load_config(overrides={"rerank": {"bands": {"mid": 42}}}).config_hash()
    assert a != b


def test_device_env_override(monkeypatch):
    monkeypatch.setenv("CVMATCH_DEVICE", "cpu")
    assert load_config().models.embed.device == "cpu"


def test_pattern_files_exist():
    cfg = load_config()
    for name in ("negation", "coursework", "generic_resp", "injection", "locations"):
        assert cfg.pattern_path(name).is_file(), name
