# Kế hoạch cải thiện mô hình trích xuất so với base

Cập nhật: 2026-12-05. Mốc so sánh: `evidence/ft-compare-v7b/report.md` (34 CV thật chưa thấy).

## Hiện trạng

| | base | v7-aug2 | Chênh lệch [CI95] |
|---|---:|---:|---|
| Macro F1, đầu ra trực tiếp (A) | 0,640 | 0,795 | +0,155 [0,056; 0,267] |
| Macro F1, sau hậu kiểm (B) | 0,719 | 0,802 | +0,083 [−0,011; 0,186] (không có ý nghĩa) |
| `experience.company` F1 (B) | 0,881 | 0,750 | −0,131 |
| `languages` F1 (B) | 0,842 | 0,727 | −0,115 |
| Hallucination (A) | 5,5% | 0,4% | −0,051 |
| Latency p95 | 13,3 s | 7,4 s | |

Nguyên nhân nghi ngờ:

- Tập test nhỏ.
- Dữ liệu tăng cường đã bão hòa.
- Quy ước nhãn train (v7) lệch với nhãn test (bộ cũ).
- Prompt khác nhau: base chạy prompt v4, v7-aug2 chạy prompt v7.

## Bước 1: chẩn đoán (chưa train)

- [x] **1a. Phân tích lỗi từng CV ở biến thể B** cho `experience.company` và `languages`, so base với v7-aug2:
  - Gán mỗi lỗi vào một loại: (i) lệch quy ước nhãn, (ii) bỏ sót, (iii) thừa hoặc bịa, (iv) sai ranh giới hoặc định dạng, (v) sai thật.
  - Ghi rõ lỗi nào hậu kiểm sửa được cho base mà không sửa được cho v7-aug2.
  - Đầu ra: `evidence/ft-compare-v7b/diagnosis/error_analysis.md` và file `.json` cùng tên.
- [x] **1b. Tách hiệu ứng prompt:** chạy base với prompt v7 trên cùng 34 CV, rồi chấm A và B bằng cùng harness.
  - Máy hiện không có GPU nên chạy bằng CPU. Ghi rõ điều này trong báo cáo.
  - Khi chạy CPU, chạy lại base với prompt v4 trên cùng máy làm đối chứng, để so cùng điều kiện.
  - Đầu ra: `evidence/ft-compare-v7b/diagnosis/base_v7prompt/`.
- [x] **1c. Chấm lại với nhãn test đã thống nhất quy ước** (`gold_reviewed_unseen_v7conv.jsonl`), cả A và B, cho base, base với prompt v7, và v7-aug2.
- [x] **1d. Kết luận chẩn đoán:** khoảng cách còn lại do quy ước nhãn, do prompt hay do mô hình? Kết luận này quyết định bước 2 và bước 3 có cần làm không.

## Bước 2: dữ liệu thật (chỉ làm sau khi bước 1 xong)

- [ ] 2a. Chốt một quy ước nhãn duy nhất cho chứng chỉ, giải thưởng, ngoại ngữ và tên công ty. Gán lại nhãn test theo quy ước đó.
- [ ] 2b. Mở rộng tập test lên khoảng 80–100 CV thật, không trùng với train.
- [ ] 2c. Thêm CV thật vào train, nâng từ 132 lên khoảng 300.
  - Ưu tiên CV nhiều công ty, có chứng chỉ, giải thưởng, ngoại ngữ, bố cục hai cột hoặc bảng.
  - Cách gán nhãn: gpt-6.1-terra gán trước, Claude rà, người kiểm.
- [ ] 2d. Giữ tỷ lệ dữ liệu tăng cường dưới khoảng 50% (hiện là 69%, 292/424).

## Bước 3: cách fine-tune (làm sau bước 2)

- [ ] 3a. Xác nhận loss chỉ tính trên phần đầu ra JSON (completion-only).
- [ ] 3b. Oversample hoặc tăng trọng số các trường hiếm, thay cho ghép CV (recombine).
- [ ] 3c. Nếu GPU đủ chỗ, thử Qwen3-4B. Phải đo cả latency.
- [ ] 3d. Train lại, chọn checkpoint theo F1 trên tập dev, chấm A và B trên tập test mới, có CI95.

## Bước 4: báo cáo

- [ ] 4a. Cập nhật mục 3.6 của Chương 3 bằng số liệu mới, ghi rõ giới hạn (cỡ mẫu, dữ liệu tăng cường, prompt).
- [ ] 4b. Cập nhật `evidence/claims.csv`.

## Nhật ký

Đề xuất khắc phục sau từng bước: xem `docs/note.md`.

| Ngày | Bước | Ai làm (model) | Kết quả |
|---|---|---|---|
| 2026-12-05 | 1a, 1c | OpenCode `openai/gpt-6.1-sol`; Claude rà | Script `eval/diagnose_v7b.py`, 17 test pass, số tính lại khớp `report.md` (96/96 giá trị). Nguyên nhân chính: v7-aug2 **bỏ sót** (company: 7/9 FN ở 3 CV, chỉ lấy công ty đầu; languages: 5/6 FN là ngoại ngữ ghi rõ, 8/9 FP là ngôn ngữ lập trình hoặc kỹ năng mềm). Base chủ yếu **thừa**, hậu kiểm loại được (26 FP company, 32 FP languages). Chấm theo nhãn v7conv không thu hẹp khoảng cách ở B. |
| 2026-12-05 | 1b | Claude chạy CPU | Base dùng prompt v7: macro F1 A 0,621, B 0,684, không tốt hơn prompt v4 → cải thiện của v7-aug2 do fine-tune. Đối chứng base dùng prompt v4 trên CPU đang chạy. |
| 2026-12-05 | N1-2 | OpenCode `openai/gpt-6.1-sol`; Claude rà | `training/audit_drop_v7.py`, `drop_audit.md`. Drop chỉ rò rỉ 1 ca experience (pdf-173); nhãn thiếu English ở 3 CV thật và 2 dòng recombine. Đề xuất N2-1..N2-5 trong `docs/note.md`. |
| 2026-12-05 | 1b đối chứng, 1d | Claude chạy CPU và chấm | Đối chứng phần cứng: base trên CPU so với GPU, macro F1 B −0,025 (không có ý nghĩa), languages B 0,842 → 0,716. Cùng điều kiện CPU, v7-aug2 hơn base +0,108 [0,022; 0,203] ở B. Kết luận 1d trong `docs/note.md`. |
| 2026-12-05 | N2-1, N2-3 | OpenCode `gpt-6.1-sol` / `gpt-6.1-terra`; Claude rà | Sửa `_drop` (rò rỉ 3 → 0, 142 test qua); thêm English cho pdf-105, pdf-106, pdf-191. Chưa build lại tập train. |
| 2026-12-06 | v8 (spec 016) Phase 1–3 | OpenCode `openai/gpt-6.1-sol`; Claude rà | Test là 50 CV có điểm chất lượng cao nhất (người dùng chọn; đã ghi hạn chế "thiên về CV dễ"), gồm 18 CV test cũ và 32 CV mới. Dev 15 (thay 6). Train 331 dòng: real 116, aug 116, synth 99 (29,9%). 314 test qua. Claude kiểm: không trùng doc hay người giữa các tập, mọi synth chỉ lấy nguồn từ train. Gói Colab ở `data/upload_v8/`. Chờ người dùng rà nhãn test rồi khóa. |
| 2026-12-06 | v8 train + chấm | Claude (GPU thuê RTX 5060 Ti) | Train 3 epoch (9,4 phút), chọn checkpoint-123 theo F1 dev (0,885). **GGUF, bộ sinh thật, test 50:** macro F1 A 0,612 → 0,787 (+0,174 [0,124; 0,233]); B 0,677 → 0,791 (+0,114 [0,067; 0,170]). Bịa A 7,6% → 0,3%. Không trường nào kém base có ý nghĩa. Bằng chứng: `evidence/ft-compare-v8/{gguf,hf}/`. Nhãn test chưa khóa. |
