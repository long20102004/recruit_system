# Quy ước hình / Figure conventions

> **Đề xuất (2026-12-01), chờ sinh viên quyết định.** Các biểu đồ EX-1 đến EX-9 đã vẽ theo đề xuất này. Muốn đổi thì sửa ở đây trước, rồi vẽ lại.

| Mục / Item | Quy ước / Convention |
|---|---|
| Công cụ cho từng loại hình / Tool for each kind of figure | Biểu đồ UML: Visual Paradigm theo `docs/diagrams/SKILL.md` (như hiện có). Biểu đồ số liệu: matplotlib |
| Tệp kiểu dùng chung / Shared style file | Biểu đồ số liệu: `docs/reports/figures/src/thesis.mplstyle` |
| Phông, cỡ chữ khi in / Font, printed text size | Biểu đồ số liệu: Liberation Serif (cùng phông với bản LaTeX), 10 pt, không dưới 8 pt |
| Độ rộng khi in / Printed widths | Biểu đồ số liệu: 15,5 cm (0,97 bề rộng chữ), vẽ đúng khổ in, PNG 300 dpi |
| Màu và nghĩa của từng màu / Each color and its meaning | Cam có gạch chéo: mô hình gốc. Xanh đặc: mô hình tinh chỉnh. Xám xanh: dữ liệu. Xanh lục gạch chéo: mẫu từ all_pdf. Xám: phần phụ, bị loại hoặc chênh lệch có KTC chứa 0 |
| Ký hiệu / Notation | Trục ghi đại lượng và đơn vị; cột bắt đầu từ 0; dấu phẩy thập phân; một trục tung cho mỗi biểu đồ |
| Tên loại hình trong chú thích / Name of each kind in captions | "Biểu đồ …" cho biểu đồ số liệu; các loại UML giữ tên hiện có. Trong chữ, dẫn hình bằng `{fig:<mã hình>}` để số hình tự cập nhật |
| Nơi để mã nguồn hình, lệnh dựng lại / Where sources live, rebuild command | Số liệu: `cd ai-service/extraction && python -m eval.chart_data` (cần dữ liệu cục bộ). Hình: `docs/_build/.plotenv/bin/python docs/reports/figures/src/extraction_charts.py` |

Điểm còn mở: các hình UML chương 2 và hình AI-* hiện có chữ và màu khác nhau (gate-record 35, 36); đề xuất này chưa đụng tới chúng.
