"""Sinh miss_diagrams.md: danh sách hình còn thiếu để vẽ bằng Visual Paradigm."""
from __future__ import annotations

from .model import Figure, Report
from .render_latex import figure_path


def render(report: Report, screenshots) -> str:
    used = {}
    for b in report.body:
        if isinstance(b, Figure) and figure_path(b) is None:
            used.setdefault(b.fid, b.caption)
    specs = {m.fid: m for m in report.missing}
    shots = {s[0]: s for s in screenshots}

    L = ["# Hình còn thiếu trong báo cáo HireLens", "",
         "Danh sách sinh tự động bởi `docs/reports/build_report.py`. Trong báo cáo (LaTeX và DOCX) các hình này đang là khung trống "
         "ghi mã `[Hình còn thiếu: <mã>]`.", "",
         "## Cách bổ sung", "",
         "1. Vẽ biểu đồ bằng **Visual Paradigm** theo mô tả bên dưới và quy tắc trong "
         "[`docs/diagrams/SKILL.md`](../diagrams/SKILL.md) (element gốc trong palette, màu mặc định, bội số chỉ `1` hoặc `n`, "
         "tên lớp/thuộc tính tiếng Anh camelCase, văn bản tiếng Việt, dùng lại tên ở các biểu đồ trước).",
         "2. Xuất PNG, đặt tên đúng **mã hình**, lưu vào `docs/reports/figures/` (vd `docs/reports/figures/M-DEP-1.png`). "
         "Lưu kèm tệp `.vpp` nếu muốn giữ bản gốc.",
         "3. Chạy lại `python docs/reports/build_report.py`: hình được tự chèn vào cả LaTeX và DOCX, mục tương ứng biến mất khỏi danh sách này.",
         "", "## Tổng hợp", "",
         "| Mã | Hình | Loại | Mục | Cách làm |", "|---|---|---|---|---|"]
    for fid, cap in used.items():
        if fid in specs:
            s = specs[fid]
            L.append(f"| `{fid}` | {s.title} | {s.kind} | {s.where} | Vẽ bằng Visual Paradigm |")
        elif fid in shots:
            L.append(f"| `{fid}` | {cap} | Ảnh chụp màn hình | — | Chụp từ ứng dụng (`{shots[fid][2]}`) |")
        else:
            L.append(f"| `{fid}` | {cap} | — | — | — |")

    L += ["", "## Mô tả chi tiết các biểu đồ cần vẽ", ""]
    for fid in used:
        if fid not in specs:
            continue
        s = specs[fid]
        L += [f"### `{fid}` — {s.title}", "",
              f"- **Loại biểu đồ:** {s.kind}",
              f"- **Vị trí trong báo cáo:** mục {s.where}",
              f"- **Nguồn đối chiếu trong code:** {s.source}",
              "- **Nội dung cần vẽ:**"]
        L += [f"  - {c}" for c in s.content]
        L.append("")

    shot_ids = [fid for fid in used if fid in shots]
    if shot_ids:
        L += ["## Ảnh chụp màn hình giao diện (không vẽ bằng Visual Paradigm)", "",
              "Chụp từ ứng dụng đang chạy với **dữ liệu mẫu** (không dùng CV thật), cửa sổ trình duyệt rộng khoảng 1440px "
              "(riêng `M-UI-15` dùng chế độ thiết bị 390×844), lưu PNG vào `docs/reports/figures/<mã>.png`.", "",
              "| Mã | Màn hình | Đường dẫn |", "|---|---|---|"]
        L += [f"| `{fid}` | {shots[fid][1]} | `{shots[fid][2]}` |" for fid in shot_ids]
        L.append("")
    return "\n".join(L)
