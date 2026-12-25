import pytest
from pydantic import ValidationError

from cvmatch.shared.settings import load_settings


def test_default_config_loads_with_design_values():
    settings = load_settings()
    # 11 muc 1.1
    assert settings.prep.ev.in_description == 1.0
    assert settings.prep.ev.in_technologies == 0.8
    assert settings.prep.ev.listed_only == 0.6
    assert (settings.prep.w_imp.core, settings.prep.w_imp.medium, settings.prep.w_imp.minor) == (1.0, 0.7, 0.4)
    assert settings.prep.bullet.min_words == 4
    assert settings.retrieve.version == "retrieve-2.1"
    assert settings.retrieve.modes.sourcing.K == 200
    assert settings.retrieve.modes.applicant.bypass_max == 300
    assert settings.retrieve.fusion.k == 60
    assert settings.rerank.version == "rr-4.1"
    assert settings.rerank.ranker.model_rev == "6.5"


def test_legacy_config_keys_rejected():
    with pytest.raises(ValidationError, match="weights"):
        load_settings(overrides={"rerank": {"weights": {"A1": 0.5}}})


@pytest.mark.parametrize("values, message", [
    ({"content_baseline_f1": 0.70, "content_full_f1": 0.70}, "baseline < full"),
    ({"content_baseline_f1": 0.75, "content_full_f1": 0.70}, "baseline < full"),
    ({"baseline_f1": 0.75, "full_f1": 0.70}, "baseline < full"),
    ({"content_weight": -0.1}, "content_weight"),
    ({"content_weight": 1.1}, "content_weight"),
])
def test_job_relevance_settings_rejected(values, message):
    with pytest.raises(ValidationError, match=message):
        load_settings(overrides={"rerank": {"relevance": values}})


@pytest.mark.parametrize("weight", [0, 1])
def test_job_relevance_content_weight_bounds_allowed(weight):
    settings = load_settings(overrides={"rerank": {"relevance": {"content_weight": weight}}})
    assert settings.rerank.relevance.content_weight == weight


def test_bertscore_config_key():
    settings = load_settings()
    key = settings.bertscore.key()
    # mau thiet ke 00 muc 3.4 + co doi alias, dau vao, kieu so
    assert key == "bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1/alias1/text_raw/fp32"
    assert key.startswith("bge-m3@5617a9f61b/L24/noidf/norescale/2048/mask1")


def test_versions_bundle():
    v = load_settings().versions
    assert v.pipeline_version == "prep-2.4"
    assert v.embed_model == "bge-m3@5617a9f61b"
    assert v.rerank_config_version == "rr-4.1"
    assert v.ontology_version == load_settings().ontology_version  # lay tu active.yaml


def test_config_hash_stable_and_sensitive():
    a = load_settings().config_hash()
    assert a == load_settings().config_hash()
    b = load_settings(overrides={"rerank": {"bands": {"mid": 42}}}).config_hash()
    assert a != b


def test_device_env_override(monkeypatch):
    monkeypatch.setenv("CVMATCH_DEVICE", "cpu")
    assert load_settings().models.embed.device == "cpu"


def test_pattern_files_exist():
    settings = load_settings()
    for name in ("negation", "coursework", "generic_resp", "injection", "locations"):
        assert settings.pattern_path(name).is_file(), name
