# Hình còn thiếu trong báo cáo HireLens

Danh sách sinh tự động bởi `docs/reports/build_report.py`. Trong báo cáo (LaTeX và DOCX) các hình này đang là khung trống ghi mã `[Hình còn thiếu: <mã>]`.

## Cách bổ sung

1. Vẽ biểu đồ bằng **Visual Paradigm** theo mô tả bên dưới và quy tắc trong [`docs/diagrams/SKILL.md`](../diagrams/SKILL.md) (element gốc trong palette, màu mặc định, bội số chỉ `1` hoặc `n`, tên lớp/thuộc tính tiếng Anh camelCase, văn bản tiếng Việt, dùng lại tên ở các biểu đồ trước).
2. Xuất PNG, đặt tên đúng **mã hình**, lưu vào `docs/reports/figures/` (vd `docs/reports/figures/M-DEP-1.png`). Lưu kèm tệp `.vpp` nếu muốn giữ bản gốc.
3. Chạy lại `python docs/reports/build_report.py`: hình được tự chèn vào cả LaTeX và DOCX, mục tương ứng biến mất khỏi danh sách này.

## Tổng hợp

| Mã | Hình | Loại | Mục | Cách làm |
|---|---|---|---|---|
| `AI-6` | Luồng xử lý đối sánh một CV với các JD đang mở | Tuần tự | 3.4.5 | Vẽ bằng Visual Paradigm |

## Mô tả chi tiết các biểu đồ cần vẽ

### `AI-6` — Luồng xử lý đối sánh một CV với các JD đang mở

- **Loại biểu đồ:** Tuần tự
- **Vị trí trong báo cáo:** mục 3.4.5
- **Nguồn đối chiếu trong code:** docs/diagrams/specs/14_AI/AI-6.json (spec đã có, chỉ cần render)
- **Nội dung cần vẽ:**
  - Render từ spec AI-6.json bằng bộ render hirelens.tools, xuất docs/diagrams/output/14_AI/AI-6.png rồi chạy lại build_report.py.
