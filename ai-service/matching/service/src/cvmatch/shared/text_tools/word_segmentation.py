"""Tách từ tiếng Việt: "thiết kế cơ sở dữ liệu" -> ["thiết_kế", "cơ_sở", "dữ_liệu"] (từ ghép nối bằng "_").

Tiếng Việt viết cách từng âm tiết nên cần công cụ (pyvi) để biết âm tiết nào ghép thành một từ.

Vấn đề: công cụ tách từ hay cắt sai tên công nghệ (pyvi: `c++` -> `c + +`, `node.js` -> `node . js`).
Cách xử lý: trước khi tách, thay mỗi tên cần bảo vệ bằng một chuỗi chỉ gồm chữ cái (vd "zzptokazz") mà pyvi giữ
nguyên; tách xong thì đổi ngược lại.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Protocol


class Segmenter(Protocol):
    def segment(self, text: str) -> list[str]:
        """Văn bản (đã chuẩn hoá) -> danh sách từ; từ ghép nối bằng '_'."""
        ...


def _alpha_code(index: int) -> str:
    """Đánh số bằng chữ cái: 0 -> "a", 25 -> "z", 26 -> "aa"... (để chuỗi thay thế không chứa chữ số)."""
    code = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        code = chr(97 + remainder) + code
    return code


class _Protector:
    """Thay tên cần bảo vệ bằng chuỗi thay thế `zzptok<abc>zz` (pyvi giữ nguyên chuỗi chỉ có chữ cái)."""

    def __init__(self, protected: Iterable[str]):
        tokens = sorted({t for t in protected if t}, key=len, reverse=True)   # tên dài thay trước
        self._tokens = tokens
        self._placeholder = {t: f"zzptok{_alpha_code(i)}zz" for i, t in enumerate(tokens)}
        self._back = {v: k for k, v in self._placeholder.items()}
        self._re = (
            re.compile(r"(?<!\w)(" + "|".join(re.escape(t) for t in tokens) + r")(?![\w+#])")
            if tokens else None
        )

    def protect(self, text: str) -> str:
        if self._re is None:
            return text
        return self._re.sub(lambda m: f" {self._placeholder[m.group(1)]} ", text)

    def restore(self, token: str) -> str:
        return self._back.get(token, token)


class WhitespaceSegmenter:
    """Tách theo khoảng trắng và tách dấu câu ra riêng; không ghép từ. Dùng cho test / dự phòng."""

    _TOKEN_RE = re.compile(r"\w+|[^\w\s]")

    def __init__(self, protected: Iterable[str] = ()):
        self._protector = _Protector(protected)

    def segment(self, text: str) -> list[str]:
        return [self._protector.restore(token) for token in self._TOKEN_RE.findall(self._protector.protect(text))]


class PyViSegmenter:
    """Tách từ bằng pyvi. Giữ nguyên các tên được bảo vệ."""

    def __init__(self, protected: Iterable[str] = ()):
        from pyvi import ViTokenizer  # import khi cần: thư viện nặng

        self._tokenizer = ViTokenizer
        self._protector = _Protector(protected)

    def segment(self, text: str) -> list[str]:
        if not text.strip():
            return []
        words: list[str] = []
        for line in text.split("\n"):
            if line.strip():
                tokenized = self._tokenizer.tokenize(self._protector.protect(line))
                words.extend(self._protector.restore(token) for token in tokenized.split())
        return words


def make_segmenter(name: str, protected: Iterable[str] = ()) -> Segmenter:
    if name == "pyvi":
        return PyViSegmenter(protected)
    if name == "whitespace":
        return WhitespaceSegmenter(protected)
    raise ValueError(f"chưa hỗ trợ công cụ tách từ: {name}")
