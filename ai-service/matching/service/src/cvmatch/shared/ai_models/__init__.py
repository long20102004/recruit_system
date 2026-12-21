"""Model AI dùng chung: biến văn bản thành vector.

`get_encoder(settings)` trả về:
- bge-m3 thật (cần GPU hoặc CPU chậm, tải ~2,3 GB lần đầu), hoặc
- FakeEncoder (vector giả nhưng cố định) khi đặt biến môi trường CVMATCH_FAKE_ENCODER=1, dùng cho test.
"""

from __future__ import annotations

import os

from cvmatch.shared.ai_models.encoder_interface import EncodeResult, Encoder, TokenEmb, l2_normalize
from cvmatch.shared.ai_models.fake_encoder import FakeEncoder

__all__ = ["EncodeResult", "Encoder", "TokenEmb", "FakeEncoder", "get_encoder", "l2_normalize"]


def get_encoder(settings=None, *, fake: bool | None = None) -> Encoder:
    if settings is None:
        from cvmatch.shared.settings import get_settings

        settings = get_settings()
    model = settings.models.embed
    if fake is None:
        fake = os.environ.get("CVMATCH_FAKE_ENCODER", "0") == "1"
    if fake:
        return FakeEncoder(dim=model.dim, key=f"fake-{model.key}")
    from cvmatch.shared.ai_models.bge_m3 import load_bge_m3

    return load_bge_m3(model.model, model.revision, model.device, model.dtype, model.batch_size, model.max_len,
                       model.key)
