# Nhật ký sử dụng AI / AI usage log

Ghi các lần AI góp phần vào nội dung, thiết kế, số liệu hoặc mã nguồn của đồ án. Cột cuối do sinh viên tự viết.
Record each time AI contributed to the thesis content, design, data or code. The student writes the last column.

| Ngày / Date | Công cụ / Tool | Việc đã làm / Task | Phần liên quan / Section | Giữ, sửa, kiểm tra gì / What I kept, changed, verified |
|---|---|---|---|---|
| 2026-11-30 | Claude Code (Claude Opus 5.5) | Rà soát toàn quyển theo 5 gate, ghi `docs/gate-record.md` | Toàn quyển | |
| 2026-11-30 | Claude Code (Claude Opus 5.5) | Viết script dựng mô hình gốc, chia bộ all_pdf, chấm điểm; chạy suy luận hai mô hình trên GPU thuê và chấm kết quả | Dữ liệu mục 3.6 (`evidence/ft-compare`) | |
| 2026-12-01 | Claude Code (Claude Opus 5.5) | Viết lại phần dữ liệu huấn luyện và kết quả trích xuất CV, thay số trong kết luận, thêm dòng vào `evidence/claims.csv` | 3.3.2, 3.6.1, 3.6.3a, 3.7, Kết luận và hướng phát triển | |
| 2026-12-01 | Claude Code (Claude Opus 5.5) | Sửa phần chữ theo mã hiện tại: phân quyền, đăng ký, chấm phỏng vấn, dịch vụ ngoài, golden test | Mở đầu, 2.1–2.7, 3.1, 3.5, 3.6.3b, 3.7, Hướng phát triển | |
| 2026-12-01 | Claude Code (Claude Opus 5.5) | Viết script xuất số liệu (chấm lại dự đoán đã lưu, không chạy mô hình) và vẽ 9 biểu đồ EX-1–EX-9; viết câu dẫn và nhận xét cho từng biểu đồ; đề xuất `docs/figures.md`; thêm dòng vào `evidence/claims.csv` | 3.3.2, 3.6.1, 3.6.3a | |
| 2026-12-01 | Claude Code (Claude Opus 5.5) | Đối chiếu dữ liệu huấn luyện v4 với `all_pdf`; sửa biểu đồ EX-1 và phần chữ để phân biệt mẫu lấy từ `all_pdf` | 3.3.2 | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Render hình AI-6 từ spec có sẵn bằng plugin hirelens.tools (Visual Paradigm), đối chiếu spec với mã; thêm câu dẫn tới hình; dựng lại LaTeX và DOCX | 3.4.5 | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Sửa render_latex.py/render_docx.py: sơ đồ trong `docs/diagrams/output` dùng hết bề rộng và cao tối đa gần cả trang; sơ đồ rất ngang (2.35, 2.36, 2.39–2.42) đặt trên trang ngang; dựng lại LaTeX và DOCX | Chương 2 (hình vẽ) | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | render_docx.py dựng DOCX hai lượt: lượt 1 dàn trang bằng LibreOffice lấy số trang của từng hình, lượt 2 điền sẵn Danh sách hình vẽ (83 mục) vào field TOC | Danh sách hình vẽ | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Điền sẵn Mục lục (102 đề mục cấp 1–3 kèm số trang) theo cùng cơ chế dựng hai lượt của Danh sách hình vẽ | Mục lục | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Vẽ lại 6 biểu đồ hoạt động ACT-M1..M6 theo làn tác nhân (Candidate/HR/System) theo mẫu template.pdf: viết lại spec, thêm chế độ swimlane (swimlane dọc gốc VP) và đặt chữ decision vào plugin hirelens.tools; sửa đoạn dẫn 2.2.2; dựng lại LaTeX và DOCX | 2.2.2 (Hình 2.10–2.15) | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) | Vẽ lại Hình 2.1 (UC0) theo mẫu người dùng gửi: use case đăng nhập theo tác nhân có extension point, chức năng extend vào, kế thừa Đăng nhập; use case lấy từ route App.tsx; thêm generalization giữa use case, căn use case trung tâm và chế độ compact vào plugin; đặt Hình 2.1 trên trang ngang; sửa đoạn dẫn | 2.2.1 (Hình 2.1) | |
| 2026-12-03 | Claude Code (Claude Opus 5.5) điều phối; OpenAI gpt-6.1-terra qua OpenCode | gpt-6.1-terra gán nhãn JSON cho 173 CV thật trong `all_pdf` theo `labels_v7/GUIDE.md`; Claude rà soát nhãn (kiểm tra tự động, rà quy ước, đọc mẫu), loại 24 CV, sửa tay 5 CV | Dữ liệu huấn luyện mục 3.3.2 (`evidence/ft-compare-v7/training/review_log.json`) | |
| 2026-12-03 | OpenAI gpt-6.1-sol, gpt-6.1-terra, gpt-6-luna qua OpenCode; Claude Code (Claude Opus 5.5) review | Viết mã dựng tập dữ liệu v7, tăng cường dữ liệu, huấn luyện (`training/*_v7.py`), notebook Colab, script GPU; Claude review diff và chạy test | Mã nguồn mục 3.3.2 | |
| 2026-12-04 | Claude Code (Claude Opus 5.5) | Chạy huấn luyện v7-real và v7-aug trên GPU thuê; chạy suy luận mô hình gốc, v4, v7-real, v7-aug trên 34 CV bằng llama.cpp và chấm điểm (`eval.compare_v7`, viết bởi gpt-6.1-terra) | Số liệu mục 3.3.2, 3.6.3a (`evidence/ft-compare-v7`) | |
| 2026-12-04 | Claude Code (Claude Opus 5.5); OpenAI gpt-6.1-terra, gpt-6-luna vẽ hình | Viết lại 3.3.2, 3.6.1, 3.6.3a, kết luận Chương 3, Kết luận và hạn chế theo mô hình v7-aug (chỉ so với mô hình gốc theo yêu cầu sinh viên); vẽ lại EX-1–EX-8, bỏ EX-9; thêm dòng vào `evidence/claims.csv` | 3.3.2, 3.6.1, 3.6.3a, 3.7, Kết luận và hướng phát triển | |
