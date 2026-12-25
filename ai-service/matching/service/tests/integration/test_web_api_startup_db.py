"""I01: bootstrap cua container (migrate + nap KB khi chua co), chay lai khong lam gi them."""

import shutil
from pathlib import Path

import pytest

from cvmatch.web_api.startup import BootstrapError, bootstrap
from cvmatch.shared.settings import load_settings
from cvmatch.shared.database import connect
from cvmatch.shared.knowledge_base.database_store import list_versions

pytestmark = pytest.mark.db
FIX = Path(__file__).resolve().parents[1] / "fixtures"


def test_bootstrap_idempotent(fresh_db_url, tmp_path, monkeypatch):
    monkeypatch.setenv("CVMATCH_HMAC_KEY", "k")
    shutil.copytree(FIX / "kb_mini", tmp_path / "kb-mini-test")
    settings = load_settings(overrides={"ontology_version": "kb-mini-test"})
    first = bootstrap(fresh_db_url, settings, kb_dir=tmp_path, db_timeout_s=10)
    assert first["ontology_version"] == "kb-mini-test" and first["migrations"]
    again = bootstrap(fresh_db_url, settings, kb_dir=tmp_path, db_timeout_s=10)
    assert again == {"migrations": [], "ontology_version": "kb-mini-test"}
    with connect(fresh_db_url) as db_connection:
        assert [r["ontology_version"] for r in list_versions(db_connection)] == ["kb-mini-test"]

    missing = load_settings(overrides={"ontology_version": "kb-khong-co"})
    with pytest.raises(BootstrapError, match="khong thay snapshot"):
        bootstrap(fresh_db_url, missing, kb_dir=tmp_path, db_timeout_s=10)
