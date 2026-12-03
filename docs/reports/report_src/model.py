"""Mô hình nội dung báo cáo: danh sách khối (block) dùng chung cho bộ sinh LaTeX và DOCX.

Định dạng chữ trong đoạn văn (inline):
  **đậm**   *nghiêng*   `mã`
Không dùng ký tự LaTeX trực tiếp trong nội dung; bộ sinh tự escape.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DIAG = REPO / "docs" / "diagrams" / "output"
ASSETS = REPO / "docs" / "reports" / "assets"


@dataclass
class Chapter:
    title: str
    numbered: bool = True


@dataclass
class Section:
    title: str
    level: int = 1          # 1 = x.y, 2 = x.y.z, 3 = đoạn có tiêu đề (không đánh số)
    numbered: bool = True


@dataclass
class P:
    text: str
    indent: bool = True


@dataclass
class UL:
    items: list[str]


@dataclass
class OL:
    items: list[str]


@dataclass
class Table:
    caption: str
    header: list[str]
    rows: list[list[str]]
    widths: list[float]      # tỉ lệ độ rộng các cột, tổng ≈ 1
    # header rỗng = bảng dạng "nhãn – nội dung" (như bảng đặc tả use case): không có hàng tiêu đề, cột đầu in đậm.
    # Trong ô, ký tự xuống dòng "\n" tách thành các dòng riêng.


@dataclass
class Figure:
    fid: str                 # mã hình, vd UC0 hoặc M-DEP-1 (hình còn thiếu)
    caption: str
    path: Path | None = None # None = hình còn thiếu (để trống, ghi vào miss_diagrams.md)
    width: float = 0.9       # tỉ lệ \linewidth
    layout: str | None = None # ép cách đặt hình: "landscape" (trang ngang); None = tự chọn theo kích thước


@dataclass
class Code:
    text: str


@dataclass
class Eq:
    """Công thức đánh số (n.k). `latex` dùng cho LaTeX (môi trường equation), `text` là dạng chữ cho DOCX."""
    latex: str
    text: str


@dataclass
class PageBreak:
    pass


@dataclass
class Missing:
    """Mô tả hình còn thiếu để ghi vào miss_diagrams.md."""
    fid: str
    title: str
    kind: str
    where: str
    source: str
    content: list[str]
    tool: str = "Visual Paradigm"


@dataclass
class Report:
    meta: dict
    front: dict
    body: list = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    missing: list[Missing] = field(default_factory=list)


def diag(rel: str) -> Path:
    p = DIAG / rel
    if not p.exists():
        raise FileNotFoundError(p)
    return p
