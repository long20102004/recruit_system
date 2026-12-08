"""Fetch only the configured GGUF, verifying its pinned digest before publishing."""

import hashlib
from http.client import IncompleteRead
import os
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.core import config
from app.core.logging import logger


KNOWN_SHA256 = {
    "model-base-q4_k_m.gguf": "9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234",
    "model-v4-q4_k_m.gguf": "03c6b0c3294ec1d32b00ef9ed975df2741763550cbba915c0f8f7db15aa6ed7c",
    "model-v7aug2-q4_k_m.gguf": "3b1de06e868fd8a22f54d99ac6b70c46ef0a9f29341a07407ecf9c5233b19ca3",
    "model-v8-q4_k_m.gguf": "ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2",
}
CHUNK_SIZE = 8 * 1024 * 1024
DOWNLOAD_TIMEOUT = 30
MAX_ATTEMPTS = 3
RETRY_HTTP_CODES = {408, 429, 500, 502, 503, 504}


def ensure_gguf(path: str | os.PathLike) -> None:
    """Existing files are trusted; missing files are downloaded atomically."""
    target = Path(path)
    if target.is_file() or not config.MODEL_AUTO_DOWNLOAD:
        return

    expected = config.GGUF_SHA256 or KNOWN_SHA256.get(target.name)
    if not expected:
        raise RuntimeError("Không biết SHA256 của GGUF; hãy đặt GGUF_SHA256 trước khi tải.")
    expected = expected.strip().lower()
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise RuntimeError("GGUF_SHA256 phải là SHA256 hex gồm 64 ký tự.")

    url = (
        f"{config.HF_BASE_URL.rstrip('/')}/{quote(config.HF_MODEL_REPO, safe='/')}"
        f"/resolve/main/{quote(target.name, safe='')}"
    )
    headers = {}
    if config.HF_READ_TOKEN:
        headers["Authorization"] = f"Bearer {config.HF_READ_TOKEN}"
    partial = Path(f"{target}.part")

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(MAX_ATTEMPTS):
            retryable = False
            try:
                digest = hashlib.sha256()
                downloaded = 0
                next_progress = 10
                with urlopen(Request(url, headers=headers), timeout=DOWNLOAD_TIMEOUT) as response:
                    total = int(response.headers.get("Content-Length") or 0)
                    logger.info("Đang tải GGUF %s: 0%%", target.name)
                    with partial.open("wb") as output:
                        while chunk := response.read(CHUNK_SIZE):
                            output.write(chunk)
                            digest.update(chunk)
                            downloaded += len(chunk)
                            if total:
                                percent = min(100, downloaded * 100 // total)
                                if percent >= next_progress:
                                    logger.info("Đang tải GGUF %s: %d%%", target.name, percent)
                                    next_progress = (percent // 10 + 1) * 10
                    if total and downloaded != total:
                        raise IncompleteRead(b"")
                if digest.hexdigest() != expected:
                    raise RuntimeError("SHA256 GGUF không khớp; đã hủy file tải.")
                os.replace(partial, target)
                logger.info("GGUF %s đã tải xong và kiểm tra SHA256.", target.name)
                return
            except HTTPError as error:
                status = error.code
                error.close()
                if status in {401, 403, 404}:
                    raise RuntimeError(
                        f"Không tải được GGUF (HTTP {status}); hãy đặt HF_READ_TOKEN "
                        "chỉ đọc trong .env và kiểm tra quyền truy cập HF_MODEL_REPO/tên file."
                    ) from None
                if status not in RETRY_HTTP_CODES:
                    raise RuntimeError(f"Không tải được GGUF (HTTP {status}).") from None
                retryable = True
            except (URLError, TimeoutError, ConnectionError, IncompleteRead):
                retryable = True
            finally:
                partial.unlink(missing_ok=True)

            if retryable:
                if attempt == MAX_ATTEMPTS - 1:
                    raise RuntimeError(
                        f"Tải GGUF thất bại sau {MAX_ATTEMPTS} lần thử do lỗi mạng tạm thời."
                    ) from None
                logger.warning("Lỗi mạng khi tải GGUF; thử lại (%d/%d).", attempt + 2, MAX_ATTEMPTS)
                time.sleep(2 ** attempt)
    except OSError:
        # Never include urllib exceptions/requests: they may carry credentials.
        raise RuntimeError("Không thể ghi file GGUF; kiểm tra thư mục đích và dung lượng đĩa.") from None
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError(
            "Không thể tải GGUF; kiểm tra cấu hình Hugging Face và kết nối."
        ) from None
