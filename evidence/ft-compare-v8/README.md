# So sánh mô hình gốc (base) và v8: dữ liệu cho báo cáo

Ngày chạy: 2026-12-06. Spec: `specs/016-train-v8/`. Mỗi con số trong tài liệu này đều có dòng `ft8*` tương ứng trong `evidence/claims.csv`.

## 1. Thiết lập

| Mục | Giá trị |
|---|---|
| Mô hình nền | Qwen3-1.7B (`unsloth/Qwen3-1.7B`, snapshot `6262b50d`) |
| Fine-tune | LoRA r=16, α=32, 4-bit, 3 epoch (123 bước), lr 2e-4, độ dài tối đa 6.144 token |
| Phần cứng train | 1× RTX 5060 Ti 16 GB (thuê), driver 610.57.04; torch 2.14.1, transformers 5.17.0, trl 1.14.2, unsloth 2026.12.3, peft 0.21.3 |
| Thời gian train | 560,9 giây (9,4 phút); train loss cuối 0,044 |
| Chọn checkpoint | Theo macro F1 trên dev (15 CV), giữa 4 ứng viên (bảng 3) |
| Xuất mô hình | GGUF Q4_K_M, llama.cpp build 12966 (commit `8c5da94e7`) |
| GGUF v8 | sha256 `ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2` |
| GGUF base | Chuyển đổi từ cùng snapshot, cùng llama.cpp, cùng Q4_K_M; sha256 `350fd7ee02e982e31aea0afc2c12bcb94aeedca0b5cf009b924dd69ddd339c85` |
| Chấm (kết quả chính) | Bộ sinh của hệ thống (`app.services.generator`: LoopGuard, sinh tiếp khi bị cắt, ghép JSON), llama-server CUDA trên cùng GPU, giải mã tham lam, ngữ cảnh 12.288 token, tối đa 4.096 token đầu ra. Base dùng prompt v4 (đang triển khai), v8 dùng prompt v7 |
| Thống kê | Bootstrap ghép cặp theo CV, 2.000 vòng, seed 20261130. Biến thể A = đầu ra trực tiếp của mô hình; B = sau tầng hậu kiểm |

## 2. Dữ liệu (`data/train_summary.json`, `data/split.json`)

| Tập | Số lượng | Thành phần |
|---|---:|---|
| Train | 325 dòng | 114 CV thật (35,1%), 114 dòng tăng cường từ chính các CV thật đó (35,1%), 97 CV tổng hợp (29,8%) |
| Dev | 15 CV thật | Dùng để chọn checkpoint |
| Test | 50 CV thật | Chọn 50 CV có điểm chất lượng văn bản và nhãn cao nhất (gồm 18 CV test cũ). Nhãn theo quy ước v7 cộng bổ sung v8 |

- **CV tổng hợp:** ghép nguyên văn các mục từ nhãn CV thật của tập train. Họ tên, email, SĐT, GitHub là hư cấu. CV được render sang PDF với bố cục khó, rồi trích văn bản bằng `PdfTextExtractor` của hệ thống.
- **Nhóm điểm yếu mà CV tổng hợp nhắm vào** (một CV có thể thuộc nhiều nhóm):
  - mục chen giữa kinh nghiệm: 35;
  - xuống dòng hoặc hai cột: 62;
  - có ngoại ngữ: 59, trong đó 35 CV có ngoại ngữ đặt cạnh ngôn ngữ lập trình;
  - link ở phần đầu CV: 12;
  - nhiều mục học vấn: 12.
- **Chống rò rỉ giữa các tập:**
  - mỗi người chỉ nằm trong một tập; người được gom theo SĐT, email, GitHub và tên bỏ dấu;
  - 2 cặp CV trùng nội dung đã bị loại;
  - không có cặp văn bản gần trùng nào nằm ở hai tập khác nhau;
  - CV tổng hợp chỉ lấy nguồn từ tập train.

## 3. Chọn checkpoint (`training/checkpoint_selection.json`)

| Checkpoint | Epoch | Dev loss | Macro F1 dev |
|---|---|---:|---:|
| 40 | 1 | 0,0747 | 0,775 |
| 70 | 2 (loss thấp nhất) | 0,0675 | 0,775 |
| 80 | 2 | 0,0682 | 0,878 |
| **123** | **3, được chọn** | 0,0716 | **0,885** |

Checkpoint có dev loss thấp nhất không phải checkpoint trích xuất tốt nhất, nên chọn theo F1.

## 4. Kết quả chính: GGUF trên test 50 CV (`gguf/report.md`, `gguf/results.json`)

| Chỉ số | A: base | A: v8 | A: v8 − base [CI95] | B: base | B: v8 | B: v8 − base [CI95] |
|---|---:|---:|---|---:|---:|---|
| **Macro F1** | 0,612 | **0,787** | **+0,174 [0,124; 0,233]** | 0,677 | **0,791** | **+0,114 [0,067; 0,170]** |
| Tỷ lệ bịa | 0,076 | 0,003 | **−0,073 [−0,109; −0,041]** | 0,003 | 0,000 | −0,003 [−0,008; 0,000] |
| JSON hợp lệ | 1,000 | 1,000 | | 1,000 | 1,000 | |
| experience.company F1 | 0,560 | 0,845 | **+0,285 [0,090; 0,472]** | 0,725 | 0,866 | +0,140 [−0,003; 0,305] |
| experience.job_title F1 | 0,912 | 0,963 | +0,051 | 0,931 | 0,962 | +0,031 |
| education.school F1 | 0,948 | 0,925 | −0,024 | 0,958 | 0,925 | −0,034 [−0,110; 0,031] |
| personal_projects.name F1 | 0,771 | 0,861 | +0,090 | 0,779 | 0,861 | +0,082 |
| skills F1 | 0,780 | 0,927 | **+0,147 [0,103; 0,197]** | 0,811 | 0,941 | **+0,131 [0,087; 0,179]** |
| certificates F1 | 0,185 | 0,340 | +0,154 [−0,002; 0,412] | 0,185 | 0,340 | +0,154 |
| honours F1 | 0,140 | 0,486 | **+0,347 [0,017; 0,625]** | 0,143 | 0,486 | **+0,344 [0,012; 0,618]** |
| languages F1 | 0,603 | 0,945 | **+0,342 [0,231; 0,457]** | 0,880 | 0,945 | **+0,065 [0,005; 0,138]** |
| full_name / email / phone / github (Acc) | 0,970 / 0,917 / 0,970 / 0,957 | 0,970 / 0,972 / 1,000 / 0,957 | không có ý nghĩa | như A | như A | |

In đậm: khoảng tin cậy không chứa 0.

| Vận hành (GPU, GGUF) | base | v8 |
|---|---:|---:|
| Độ trễ trung bình / p50 / p95 (giây) | 4,93 / 4,43 / 10,16 | 4,62 / 3,40 / 7,53 |
| Token đầu ra trung bình | 1.079 | 945 |
| Bị cắt hoặc lặp | 0 | 2 |
| Lỗi | 0 | 0 |

**Đối chiếu tiêu chí spec 016:**
- SC-002 (macro F1 hơn base, khoảng tin cậy không chứa 0, ở cả A và B): đạt.
- SC-003 (không trường nào kém base có ý nghĩa thống kê): đạt.
- SC-004 (tỷ lệ bịa không cao hơn base, đầu ra hợp lệ 100%): đạt.

## 5. Kiểm tra bổ sung

**5a. Chấm bằng HF/Unsloth, cùng prompt v7, tối đa 2.048 token** (`hf/report.md`): macro F1 A +0,252 [0,199; 0,315], B +0,198 [0,140; 0,263]. Bộ sinh HF không có cơ chế chặn lặp hay cứu JSON, nên base có 6/50 JSON hỏng. Vì vậy chênh lệch ở đây lớn hơn thực tế; chỉ dùng làm kiểm tra chéo.

**5b. Phần giao 18 CV test cũ, nối với kết quả v7** (`subset18/report.md`): cùng nhãn v8, base và v7-aug2 lấy từ lượt chạy GPU 3090 ngày 2026-12-04.

| Macro F1 | base cũ | v7-aug2 | base mới | v8 | v8 − v7-aug2 |
|---|---:|---:|---:|---:|---|
| A | 0,584 | 0,789 | 0,597 | 0,804 | +0,015 [−0,052; 0,069] |
| B | 0,660 | 0,799 | 0,673 | 0,816 | +0,017 [−0,051; 0,070] |

- Hai bản base cho kết quả gần nhau (0,584 và 0,597), nên khác biệt do phần cứng và phiên bản công cụ là nhỏ.
- Trên 18 CV này, **v8 ngang v7-aug2**; khác biệt không có ý nghĩa thống kê.
- Riêng `languages`, v8 tăng có ý nghĩa so với v7-aug2: +0,153 [0,004; 0,412].

## 6. Hạn chế cần nêu trong báo cáo

1. **Tập test thiên về CV dễ.** Người dùng chủ đích chọn 50 CV có format đẹp nhất để kết quả trực quan, nên điểm tuyệt đối cao hơn so với CV thực tế. Các CV có lỗi OCR hoặc trộn cột đã bị đưa sang train.
2. **Cỡ mẫu nhỏ:** test 50 CV, dev 15 CV. Các trường ít mục như certificates và honours có khoảng tin cậy rộng.
3. **Nhãn test chưa khóa sha256.** 2 CV bổ sung (pdf-046, pdf-175) và các sửa đổi trong `ai-service/extraction/data/retrain_v8/test50/label_fixes.json` còn chờ người dùng rà. Nếu nhãn đổi thì chấm lại; không cần chạy lại mô hình.
4. **Base và v8 dùng prompt khác nhau** (v4 và v7). Theo bước chẩn đoán 1b (`docs/note.md`), base dùng prompt v7 không tốt hơn (−0,005 macro F1), nên phần cải thiện đến từ fine-tune.
5. **29,8% dữ liệu train là CV tổng hợp**, ghép từ nhãn CV thật với danh tính hư cấu, và chỉ dùng cho train. Tập dev và test là 100% CV thật.
6. **Điểm v8 chưa tốt hơn base:** `education.school` giảm nhẹ (−0,024 ở A, −0,034 ở B, không có ý nghĩa). `certificates` vẫn thấp (0,34). Có 2 CV bị cắt hoặc lặp.

## 7. Vị trí file

| File | Nội dung |
|---|---|
| `gguf/report.md`, `gguf/results.json`, `gguf/gguf_eval.log` | Kết quả chính |
| `hf/report.md`, `hf/results.json` | Kiểm tra chéo bằng HF |
| `subset18/report.md`, `subset18/results.json` | Nối với kết quả v7 |
| `training/` | `env.json`, `train_log.json`, `checkpoint_selection.json`, `step0_eval.json` |
| `env/` | `gpu_env.txt` (GPU, phiên bản, sha256), log chuyển đổi base, log llama-server |
| `data/` | Tóm tắt tập train, CV tổng hợp và cách chia (chỉ doc id, không có thông tin cá nhân) |

Dự đoán từng CV có chứa thông tin cá nhân nên **không** để ở đây. Chúng nằm trong `ai-service/extraction/data/ft_compare/run_v8/` (gitignore).

## 8. Chấm lại với nhãn tác giả đối chiếu (2026-12-12)

Tác giả đối chiếu 50 CV của tập test với PDF gốc bằng `ai-service/extraction/tools/label_review` (giao diện không hiện dự đoán của mô hình) và sửa nhãn ở 23 CV. Sáu giá trị không có trong văn bản đầu vào được trả về nhãn cũ theo quyết định của người đối chiếu, sau lần chấm đầu. Dự đoán của hai mô hình giữ nguyên. Kết quả ở `human/report.md` và `human/results.json`, là số liệu dùng trong báo cáo; các mục 4–5 ở trên là số liệu với nhãn cũ.

| Macro F1 | base | v8 | v8 − base [CI95] |
|---|---:|---:|---|
| A | 0,618 | 0,800 | +0,181 [0,130; 0,241] |
| B | 0,683 | 0,804 | +0,121 [0,075; 0,177] |

## 9. Đo lại trên RTX 3090 (2026-12-12)

Báo cáo dùng số liệu suy luận đo lại trên RTX 3090, xem `evidence/rtx3090`. Các mục trên là số liệu đo trên RTX 5060 Ti, giữ để đối chiếu.
