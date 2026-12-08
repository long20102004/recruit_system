"""T014 — Ngân sách token của prompt: dưới hạn → 200, vượt hạn → 413.

Chỉ dùng CV tổng hợp (synthetic); engine giả ``fake_engine`` đếm token
cố định nên không cần dữ liệu CV thật.
"""

import pytest
import runpy

from app.core import config

CONTEXT_TOKENS = 8192
MAX_NEW_TOKENS = 1500

# CV tổng hợp, nội dung không ảnh hưởng vì tokenize được fake.
SYNTHETIC_CV = "Nguyễn Văn A\nKỹ năng: Python, FastAPI\nKinh nghiệm: 2 năm"


@pytest.fixture()
def budget(monkeypatch, fake_engine):
    """Ép ``MAX_NEW_TOKENS=1500`` và trả về engine giả đã cài vào state."""
    monkeypatch.setattr("app.core.config.MAX_NEW_TOKENS", MAX_NEW_TOKENS)
    return fake_engine


def test_prompt_du_han_tra_ve_200_va_chay_generation(client, budget):
    budget.token_count = CONTEXT_TOKENS - MAX_NEW_TOKENS  # 6692 == max_prompt

    resp = client.post("/api/v1/extract-cv", json={"cv_text": SYNTHETIC_CV})

    assert resp.status_code == 200
    assert "personal_info" in resp.json()["data"]
    assert budget.calls == 1


def test_prompt_vuot_han_tra_ve_413_khong_generation(client, budget):
    budget.token_count = CONTEXT_TOKENS - MAX_NEW_TOKENS + 1  # 6693 > max_prompt

    resp = client.post("/api/v1/extract-cv", json={"cv_text": SYNTHETIC_CV})

    assert resp.status_code == 413
    detail = resp.json()["detail"]
    assert "6693" in detail  # prompt tokens thực tế
    assert "6692" in detail  # max_prompt = context - MAX_NEW_TOKENS
    assert budget.calls == 0


def test_default_budget_supports_long_prompt(monkeypatch):
    for name in ("MAX_NEW_TOKENS", "MAX_INPUT_TOKENS", "CONTEXT_TOKENS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: None)
    defaults = runpy.run_path(config.__file__)
    assert defaults["MAX_NEW_TOKENS"] == 4096
    assert defaults["CONTEXT_TOKENS"] == 12288
    assert defaults["CONTEXT_TOKENS"] >= 6000 + defaults["MAX_NEW_TOKENS"]


def test_long_prompt_with_new_budget(client, fake_engine, monkeypatch):
    monkeypatch.setattr(config, "MAX_NEW_TOKENS", 4096)
    fake_engine.token_count = 6000
    from app.services.model_loader import state
    state.context_tokens = 12288
    assert client.post("/api/v1/extract-cv", json={"cv_text": SYNTHETIC_CV}).status_code == 200


def test_eval_cli_default_context(monkeypatch):
    import sys
    from types import SimpleNamespace
    from eval import run_models

    class StopBeforeDataset(Exception):
        pass

    def llama(path, **kwargs):
        assert path == "/synthetic/model.gguf"
        assert kwargs["n_ctx"] == 12288
        raise StopBeforeDataset

    monkeypatch.setitem(sys.modules, "llama_cpp", SimpleNamespace(Llama=llama))
    monkeypatch.setenv("PROMPT_VERSION", "v7")
    with pytest.raises(StopBeforeDataset):
        run_models.main(["--gguf", "/synthetic/model.gguf",
                         "--split", "test=/synthetic/test.jsonl", "--out", "/synthetic/out"])
