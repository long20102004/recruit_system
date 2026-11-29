# Hình còn thiếu trong báo cáo HireLens

Danh sách sinh tự động bởi `docs/reports/build_report.py`. Trong báo cáo (LaTeX và DOCX) các hình này đang là khung trống ghi mã `[Hình còn thiếu: <mã>]`.

## Cách bổ sung

1. Vẽ biểu đồ bằng **Visual Paradigm** theo mô tả bên dưới và quy tắc trong [`docs/diagrams/SKILL.md`](../diagrams/SKILL.md) (element gốc trong palette, màu mặc định, bội số chỉ `1` hoặc `n`, tên lớp/thuộc tính tiếng Anh camelCase, văn bản tiếng Việt, dùng lại tên ở các biểu đồ trước).
2. Xuất PNG, đặt tên đúng **mã hình**, lưu vào `docs/reports/figures/` (vd `docs/reports/figures/M-DEP-1.png`). Lưu kèm tệp `.vpp` nếu muốn giữ bản gốc.
3. Chạy lại `python docs/reports/build_report.py`: hình được tự chèn vào cả LaTeX và DOCX, mục tương ứng biến mất khỏi danh sách này.

## Tổng hợp

| Mã | Hình | Loại | Mục | Cách làm |
|---|---|---|---|---|

## Mô tả chi tiết các biểu đồ cần vẽ
