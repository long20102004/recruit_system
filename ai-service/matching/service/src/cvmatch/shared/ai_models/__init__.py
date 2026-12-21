"""Encoder dung chung. `get_encoder(cfg)` chon bge-m3 that hoac FakeEncoder (CVMATCH_FAKE_ENCODER=1)."""

from __future__ import annotations

import os

from cvmatch.shared.ai_models.encoder_interface import EncodeResult, Encoder, TokenEmb, l2_normalize
from cvmatch.shared.ai_models.fake_encoder import FakeEncoder

__all__ = ["EncodeResult", "Encoder", "TokenEmb", "FakeEncoder", "get_encoder", "l2_normalize"]


def get_encoder(settings=None, *, fake: bool | None = None) -> Encoder:
    if settings is None:
        from cvmatch.shared.settings import get_settings

        settings = get_settings()
    e = settings.models.embed
    if fake is None:
        fake = os.environ.get("CVMATCH_FAKE_ENCODER", "0") == "1"
    if fake:
        return FakeEncoder(dim=e.dim, key=f"fake-{e.key}")
    from cvmatch.shared.ai_models.bge_m3 import load_bge_m3

    return load_bge_m3(e.model, e.revision, e.device, e.dtype, e.batch_size, e.max_len, e.key)
