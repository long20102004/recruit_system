# Ghi chú luyện bảo vệ — Mô-đun trích xuất CV

Ngày: 2026-12-10 · Commit đọc: `df83c0b` (nhánh `dev_hocnv`) · Trường: PTIT, Khoa CNTT1 (`.thesis/config.json`, loại `build`).

**Phạm vi:** chỉ mô-đun trích xuất CV: luận văn mục 3.3.2, 3.6.1, 3.6.3a, kết quả và hạn chế (`docs/reports/final/v7/*.tex`), code
`backend/recruitment-service` (phần đọc PDF và gọi AI) và `ai-service/extraction/`, evidence `evidence/ft-compare-v8/`.
**Không gồm:** đối sánh CV–JD, chấm phỏng vấn, chương 1–2, định dạng. Không phải một lượt rà 5 cổng.

Đây là tài liệu luyện tập, **không phải đánh giá đạt/không đạt**. Phần "evidence cho thấy" chỉ nêu điều file trong repo chứng minh được,
không phải câu trả lời mẫu để học thuộc. Hội đồng kiểm tra bạn có hiểu hay không.

Người soạn: Claude Code (phiên điều phối). Đọc code: Gemini 4 Hydrogen (`agy`), Claude kiểm lại các điểm chính trực tiếp trong code.

---

## 0. Ba việc cần xử lý trước khi bảo vệ

| # | Vấn đề | Vị trí | Mức |
|---|---|---|---|
| 1 | **Luận văn mô tả v7, hệ thống chạy v8.** Mục 3.3.2 và 3.6.3a nói về v7 (424 mẫu, test 34 CV, F1 0,640 → 0,795). Dịch vụ hiện nạp `model-finetune-q4_k_m.gguf` = v8 (325 dòng, test 50 CV, F1 0,612 → 0,787). Hội đồng chạy thử hoặc đọc code sẽ thấy khác. | `final/v7/3.3.2.tex:1,13,27`; `final/v7/3.6.3a.tex:1`; `ai-service/extraction/app/core/config.py:13-18`; `specs/017-extraction-single-finetune/spec.md` | high |
| 2 | **Luận văn viết "không sử dụng CV do mô hình ngôn ngữ sinh ra", v8 có 29,8% CV tổng hợp** (97/325 dòng). | `final/v7/3.3.2.tex:1`; `evidence/ft-compare-v8/README.md` §2 | high |
| 3 | **Tập test 50 CV của v8 được chọn từ CV "format đẹp nhất"**, CV lỗi OCR/trộn cột bị đưa sang train. Điểm tuyệt đối vì vậy lạc quan. Nếu báo cáo v8 thì phải nêu rõ điều này. | `evidence/ft-compare-v8/README.md` §6.1 | high |

Ngoài ra: 5 chỗ `[MISSING: …]` còn trong `final/v7/*.tex` (ví dụ `3.6.3a.tex:3`, `:115`, `3.6.1.tex:49`); cột `verified` của
`evidence/claims.csv` trống ở cả 1.199 dòng; `specs/016-train-v8/tasks.md:78-83` (T008–T010) chưa đánh dấu dù evidence đã có;
`backend/README.md` và `backend/scripts/smoke-stack.py` còn nhắc `model-v4-q4_k_m.gguf` và trường `prompt_version` đã bị xoá.

Quyết định chuyển luận văn sang v8 hay giữ v7 và giải thích là của bạn và GVHD.

---

## 1. Luồng thực tế trong code (đọc để trả lời "chỉ vào code")

```
Ứng viên tải PDF/DOCX
 → CvServiceImpl.store                          backend/recruitment-service/.../service/impl/CvServiceImpl.java:240-290
 → CvExtractionModule.extract                   .../service/cv/CvExtractionModule.java:49-111
     PDF: PdfTextExtractor (PDFBox, XY-cut)     .../extraction/pdf/PdfTextExtractor.java
     DOCX: DocxTextExtractor (Apache POI)       .../extraction/docx/DocxTextExtractor.java
 → POST {CV_EXTRACTION_URL}/api/v1/extract-cv?include=kg   (AiJsonClient, timeout 180 s, header X-Service-Token)
 → FastAPI ai-service/extraction                app/api/routes.py:37
     prompt ChatML + schema                     app/services/prompt.py:10-54
     llama.cpp, GGUF Q4_K_M, greedy             app/services/generator.py:40-47
     LoopGuard + sinh nối tiếp                  app/services/generator.py
     sửa JSON (json_repair, ghép mảnh)          app/utils/json_parse.py:42-75
     hậu kiểm (postprocess)                     app/postprocess/pipeline.py:51-61
     chuẩn hoá kỹ năng/trường theo KB, KG       app/kb/normalize.py, app/kg/enrich.py
 → JSON về backend: lưu R2, ghi PROFILE_JSON, map trường, phát sự kiện CV_PROCESSED
```

Chi tiết cần nắm:

| Điểm | Giá trị trong code | Vị trí |
|---|---|---|
| Giới hạn đầu vào | PDF ≤ 10 trang; chữ đọc được ≥ 50 ký tự, nếu ít hơn → 422 "cần OCR" | `PdfTextExtractor.java:27-30`, `CvExtractionModule.java:86-101` |
| Đọc PDF hai cột | `setSortByPosition(true)`, gom dòng theo toạ độ Y, **recursive XY-cut** tách cột (cột thật cần ≥ 3 đoạn và rộng ≥ 25%) | `PdfTextExtractor.java:168-189, 281-360` |
| Mô hình | `unsloth/Qwen3-1.7B` + LoRA v8, gộp, GGUF Q4_K_M (~1,1 GB), tự tải từ Hugging Face và kiểm sha256 | `app/core/config.py:13-18`, `app/services/model_fetch.py` |
| Giải mã | `temperature=0` (tham lam), `repeat_penalty=1.0`, tối đa 4.096 token ra, ngữ cảnh 12.288 | `generator.py:40-47`, `config.py` |
| Ép JSON | **Không** dùng grammar/JSON-schema của llama.cpp; dựa vào fine-tune + sửa JSON sau | `generator.py`, `json_parse.py` |
| Chống lặp | `LoopGuard`: dừng khi một chuỗi > 2.000 ký tự hoặc một giá trị ≥ 15 ký tự lặp lần thứ ba | `generator.py`; luận văn `3.6.3a.tex` |
| Một request/lần | khoá toàn cục, chờ tối đa `QUEUE_WAIT_SECONDS=30` → 503 | `generator.py:156-164` |
| Quá dài | prompt > 12.288 − 4.096 = 8.192 token → 413 | `generator.py:162` |
| Hậu kiểm | đổi alias/ép kiểu; làm sạch kỹ năng; **grounding**: bỏ thực thể không có trong CV, "kéo" tên gần đúng về đúng chữ trong CV (fuzzy ≥ 85); tách dự án lẫn vào kinh nghiệm; đảo ngày nếu start > end | `app/postprocess/*.py` |
| `include=kg` | thêm `skills_normalized`, `implied_skills` (duyệt đồ thị REQUIRES/PART_OF), `related_skills`, `school_normalized` | `app/kg/enrich.py` |

---

## 2. Kiến thức nền cần học (guideline)

Mỗi mục: khái niệm → nó nằm ở đâu trong dự án → điều hội đồng hay hỏi. Học theo thứ tự.

### 2.1 Mô hình ngôn ngữ và bài toán
- **LLM sinh văn bản theo token.** Token là mẩu chữ (thường < 1 từ). Mô hình dự đoán token tiếp theo; JSON đầu ra cũng chỉ là chuỗi token.
- **Trích xuất thông tin (IE) bằng LLM:** đưa văn bản CV + lược đồ, mô hình sinh JSON. Khác NER cổ điển (gán nhãn từng từ): LLM vừa nhận ra vừa
  sắp vào cấu trúc lồng nhau (danh sách kinh nghiệm, mỗi mục có công ty, chức danh…).
- **Qwen3-1.7B:** mô hình mở 1,7 tỷ tham số. Vì sao nhỏ: chạy được trên 1 GPU phổ thông/CPU, độ trễ vài giây, tự chủ dữ liệu CV (không gửi ra
  API ngoài). Đánh đổi: hiểu kém hơn mô hình lớn → bù bằng fine-tune.
- **ChatML và `<think>`:** Qwen3 có chế độ "suy nghĩ". Prompt chèn sẵn `<think>\n\n</think>` rỗng để tắt suy nghĩ, buộc trả JSON ngay
  (`prompt.py:30-54`).

### 2.2 Fine-tune
- **SFT (supervised fine-tuning):** học từ cặp (văn bản CV → JSON nhãn). **Loss chỉ tính trên phần trả lời** (`train_on_responses_only`):
  mô hình không bị phạt khi "đoán" lại văn bản CV, chỉ học sinh JSON.
- **LoRA:** không sửa toàn bộ trọng số W; học thêm hai ma trận nhỏ A (r×k), B (d×r), cập nhật W' = W + (α/r)·B·A. Với r = 16, α = 32 →
  hệ số 2. Chỉ ~1% tham số được học → nhanh, ít VRAM, ít quên kiến thức cũ. Áp vào các phép chiếu attention (q,k,v,o) và MLP.
- **QLoRA:** trọng số nền giữ ở 4 bit (NF4) trong lúc train để vừa 16 GB VRAM; LoRA vẫn học ở độ chính xác cao hơn.
- **Siêu tham số v8:** 3 epoch, 123 bước, batch hiệu dụng 8 (batch 1 × tích luỹ gradient 8), lr 2e-4 lịch cosine, warmup 5%, AdamW 8 bit,
  max_seq_len 6.144, 9,4 phút trên RTX 5060 Ti (`evidence/ft-compare-v8/README.md` §1). Biết giải thích: epoch, step, gradient accumulation,
  learning rate schedule, vì sao lr của LoRA lớn hơn full fine-tune.
- **Overfitting và chọn checkpoint:** dev loss thấp nhất (bước 70) không cho F1 cao nhất; chọn bước 123 theo macro F1 dev 0,885
  (`README.md` §3). Loss đo việc đoán token, F1 đo đúng giá trị — hai thứ khác nhau.

### 2.3 Dữ liệu
- **Nhãn "bạc" (silver labels):** nhãn do `gpt-6.1-terra` gán theo 10 quy ước, Claude rà; **chưa có người rà** (`3.3.2.tex:5`). Đây là điểm
  yếu lớn nhất về phương pháp — biết nói rõ ảnh hưởng: mô hình học cả lỗi nhãn; điểm test đo độ giống "nhãn của GPT", không phải sự thật.
- **Tăng cường dữ liệu (augmentation):** thay danh tính, bỏ mục, đổi tiêu đề Anh/Việt, ghép mục từ nhiều CV, đổi tiêu đề kinh nghiệm/dự án.
  Mục đích: dạy mô hình phân loại theo nội dung, không theo tiêu đề; liệt kê đủ khi có nhiều công ty.
- **CV tổng hợp (v8):** ghép nguyên văn các mục từ nhãn CV train, danh tính hư cấu, render PDF bố cục khó rồi đọc lại bằng chính
  `PdfTextExtractor` → mô hình học đúng kiểu văn bản lỗi khi vận hành.
- **Rò rỉ dữ liệu (data leakage):** chia theo **người** (gom theo SĐT, email, GitHub, tên bỏ dấu), loại cặp gần trùng, CV tổng hợp chỉ lấy từ
  train. Biết giải thích vì sao chia theo người chứ không theo file.

### 2.4 Triển khai suy luận
- **GGUF và lượng tử hoá Q4_K_M:** gộp LoRA vào trọng số, chuyển sang định dạng của llama.cpp, nén ~4–5 bit/trọng số (K-quant, nhóm khối).
  Đổi lại: file ~1,1 GB, chạy được CPU/GPU nhỏ; giảm chút chất lượng. Base cũng được lượng tử giống hệt để so sánh công bằng.
- **Giải mã tham lam (temperature 0):** luôn chọn token xác suất cao nhất → kết quả lặp lại được, hợp với trích xuất.
- **Cửa sổ ngữ cảnh:** 12.288 token = prompt + đầu ra. Vì sao giới hạn 413 ở 8.192 token đầu vào.
- **Lặp vô hạn và cắt cụt:** mô hình nhỏ đôi khi lặp một giá trị → LoopGuard; khi hết 4.096 token giữa chừng → sinh nối tiếp các khoá còn
  thiếu rồi ghép JSON.

### 2.5 Hậu kiểm và chống "bịa" (hallucination)
- **Hallucination ở đây** = giá trị trong đầu ra không tìm thấy trong văn bản CV (trường học, công ty, dự án, chứng chỉ, giải thưởng, email,
  github, phone) (`eval/metrics.py:153-245`). Không đo kỹ năng suy luận ngầm.
- **Grounding:** hậu kiểm xoá thực thể không có trong CV → tỷ lệ bịa về 0 ở cả hai mô hình (biến thể B). Đánh đổi: có thể xoá nhầm giá trị
  đúng nhưng viết khác văn bản.
- **Vì sao báo cáo cả A (trước hậu kiểm) và B (sau):** A đo năng lực mô hình; B đo hệ thống thực tế. Hậu kiểm giúp base nhiều hơn v8.

### 2.6 Đánh giá
- **Precision / Recall / F1** cho trường dạng danh sách: TP = giá trị đoán đúng, FP = đoán thừa/sai, FN = bỏ sót.
  F1 = 2TP / (2TP + FP + FN).
- **Cách so khớp** (`eval/metrics.py`):
  - trường học, công ty, tên dự án: ghép 1-1 tham lam theo `rapidfuzz.token_set_ratio ≥ 90` (`:88-133`, `:312-359`);
  - chức danh: chỉ xét trong các cặp kinh nghiệm đã ghép được, trùng hoặc fuzzy ≥ 90 (`:330-350`);
  - kỹ năng, chứng chỉ, giải thưởng, ngoại ngữ: so tập **trùng khớp sau chuẩn hoá** (bỏ dấu, `đ→d`, chữ thường, gộp khoảng trắng)
    (`:135-151`, `app/postprocess/text_match.py:98`);
  - họ tên, email, SĐT, GitHub: độ chính xác (accuracy).
- **Macro F1** = trung bình F1 của 8 trường (mỗi trường nặng như nhau, kể cả trường ít dữ liệu như giải thưởng).
- **F1 theo CV** (luận văn v7): cộng TP/FP/FN trên 8 trường của một hồ sơ → xem chất lượng có đều giữa các hồ sơ không.
- **Bootstrap ghép cặp, 2.000 vòng, KTC 95%:** lấy mẫu lại có hoàn lại 50 CV, mỗi lần tính chênh lệch v8 − base trên **cùng** các CV;
  lấy phân vị 2,5% và 97,5%. KTC không chứa 0 → chênh lệch khó là ngẫu nhiên. Biết nói: đây không phải kiểm định nhiều lần có hiệu chỉnh;
  50 CV là nhỏ; KTC rộng ở trường ít mục.
- **Tập dev vs test:** dev (15 CV) chọn checkpoint; test (50 CV) chỉ dùng báo cáo. Nhưng ở v7, lượt tăng cường thứ hai và quy tắc hậu kiểm
  được thiết kế sau khi xem lỗi trên chính tập test (`3.6.3a.tex:113`) — biết nhận đây là giới hạn.

### 2.7 Đọc PDF
- PDF không lưu "đoạn văn", chỉ lưu ký tự kèm toạ độ. Hai cột bị đọc trộn dòng nếu chỉ sắp theo Y. **XY-cut**: cắt trang theo khoảng trắng
  dọc/ngang lớn một cách đệ quy để tách khối, đọc từng khối. PDF ảnh quét không có lớp chữ → cần OCR (hệ thống không làm OCR).

---

## 3. Claim và evidence

| Claim | Vị trí | Evidence | Còn mở |
|---|---|---|---|
| Fine-tune giảm bịa trên đầu ra trực tiếp | v7: `3.6.3a.tex` bảng A (0,055 → 0,004); v8: `README.md` §4 (0,076 → 0,003, KTC [−0,109; −0,041]) | Có, cả v7 và v8 | Định nghĩa "bịa" chỉ gồm 8 nhóm thực thể |
| Fine-tune tăng macro F1 | v7: +0,155 [0,056; 0,267]; v8: +0,174 [0,124; 0,233] (A), +0,114 [0,067; 0,170] (B) | Có | v7 sau hậu kiểm KTC chứa 0 (+0,083 [−0,011; 0,186]); v8 test chọn CV dễ |
| v8 tốt hơn v7 | `subset18/report.md` | **Không**: trên 18 CV chung, v8 − v7-aug2 = +0,015 [−0,052; 0,069], ngang nhau | Lý do chọn v8 phải là lý do khác (ngoại ngữ +0,153 có ý nghĩa, dữ liệu sạch hơn…) — bạn cần nêu |
| v8 nhanh hơn base | `README.md` §4: 4,62 s vs 4,93 s trung bình; p95 7,53 vs 10,16 | Có, do sinh ít token hơn (945 vs 1.079) | Đo trên GPU thuê, không phải máy triển khai thật |
| JSON hợp lệ 100% | `README.md` §4 | Có (sau sửa JSON) | 2/50 CV bị cắt hoặc lặp ở v8 |
| Nhãn đáng tin | `3.3.2.tex:5` | Nhãn GPT + Claude rà, **chưa có người rà** | Điểm yếu phương pháp lớn nhất |
| Kết quả tái lập được | `3.6.3a.tex:3` | Huấn luyện và đo do Claude Code chạy; **nhóm chưa chạy lại**; `claims.csv` chưa có dòng nào `verified` | Cần chạy lại ít nhất bước chấm (không cần GPU: `eval/compare_models.py` trên dự đoán đã lưu) |

---

## 4. Câu hỏi phản biện có thể gặp

Mỗi câu: claim + vị trí → điều evidence cho thấy → điều bạn phải tự kiểm tra hoặc quyết định.

### A. Đo như thế nào
1. **"F1 0,787 được tính thế nào? Thế nào là một giá trị đúng?"** → `eval/metrics.py`: fuzzy ≥ 90 cho thực thể, khớp tập sau chuẩn hoá cho
   kỹ năng. *Mở:* vì sao ngưỡng 90; thử 85/95 có đổi kết luận không (chưa đo).
2. **"Tập test 50 CV chọn thế nào? Có thiên lệch không?"** → `README.md` §2, §6.1: chọn CV chất lượng cao nhất, có chủ đích. *Mở:* bạn phải
   nói thẳng; nếu có thời gian, đo thêm trên nhóm CV khó.
3. **"Nhãn ai gán? Làm sao biết nhãn đúng?"** → `3.3.2.tex:5`: GPT gán, Claude rà, chưa có người rà. *Mở:* có rà tay một mẫu nhỏ được không
   (ví dụ 10 CV test) và báo tỷ lệ sửa.
4. **"Base và v8 dùng prompt khác nhau (v4 vs v7) — so sánh có công bằng?"** → `README.md` §6.4: chẩn đoán cho base dùng prompt v7 kém hơn
   0,005. *Mở:* số này nằm ở `docs/note.md` — mở ra đọc trước.
5. **"Hallucination rate đo gì, không đo gì?"** → `metrics.py:153-245`: 8 nhóm thực thể, so với văn bản CV. Không đo kỹ năng hay mô tả bị bịa.
6. **"Khoảng tin cậy 95% nghĩa là gì? Bootstrap làm thế nào?"** → mục 2.6. Biết vẽ lại bằng lời.
7. **"Vì sao F1 trường học của v8 thấp hơn base?"** → −0,024/−0,034, KTC chứa 0 (`README.md` §4). Không khẳng định là kém hơn.
8. **"Đo độ trễ ở đâu? Máy triển khai thật có nhanh vậy không?"** → GPU RTX 5060 Ti thuê. *Mở:* đo trên máy/Colab đang dùng để demo.

### B. Vì sao làm thế này
9. **"Vì sao không gọi thẳng GPT/Gemini qua API?"** → chi phí, độ trễ, dữ liệu CV cá nhân không gửi ra ngoài, tự chủ. *Mở:* bạn có số so
   sánh chất lượng với API lớn không? (không có trong evidence).
10. **"Vì sao Qwen3-1.7B, không phải 4B/7B?"** → chạy trên GPU 16 GB/CPU, ~1,1 GB. *Mở:* chưa thử mô hình lớn hơn — nêu là giới hạn.
11. **"Vì sao LoRA/QLoRA, r=16, α=32?"** → mục 2.2. *Mở:* không có thí nghiệm dò r; giá trị phổ biến của Unsloth.
12. **"Vì sao không dùng grammar/JSON-schema ép định dạng?"** → code không dùng (`generator.py`), dựa vào fine-tune + sửa JSON, JSON hợp lệ
    100% trên test. *Mở:* grammar làm chậm/có thể làm hỏng chất lượng — chưa đo, đừng khẳng định.
13. **"Vì sao chọn checkpoint theo F1, không theo loss?"** → `README.md` §3. Có số cụ thể.
14. **"Vì sao thêm CV tổng hợp? Có làm mô hình học sai không?"** → nhắm 5 nhóm lỗi, chỉ dùng train, dev/test 100% thật. *Mở:* chưa có thí
    nghiệm bỏ CV tổng hợp (ablation) để chứng minh nó giúp.
15. **"Vì sao cần hậu kiểm khi đã fine-tune?"** → bảng A/B: hậu kiểm đưa bịa về 0. Nhưng nó giúp base nhiều hơn — biết giải thích.

### C. Giới hạn
16. **"CV ảnh quét thì sao?"** → < 50 ký tự → 422 "cần OCR". Hệ thống không OCR.
17. **"CV > 10 trang, quá 8.192 token?"** → 400 / 413.
18. **"Nhiều người tải cùng lúc?"** → khoá một request, chờ 30 s → 503; luồng nhập hàng loạt nhường ứng viên. Không mở rộng ngang.
19. **"CV tiếng Anh/tiếng Việt, bố cục lạ?"** → test chủ yếu CV IT Việt Nam; *mở:* không có số tách theo ngôn ngữ.
20. **"2 CV bị cắt/lặp ở v8 — người dùng thấy gì?"** → LoopGuard + sinh nối tiếp; *mở:* mở `gguf/results.json` xem 2 CV đó mất trường nào.
21. **"Chứng chỉ F1 0,34 — có dùng được không?"** → thấp, KTC rộng vì ít mục. Nói rõ là điểm yếu.

### D. Phần nào là của bạn
22. **"Chỉ vào code đoạn đọc PDF hai cột / đoạn gọi mô hình / đoạn tính F1."** → mục 1 và 2.6 có `file:dòng`. Mở và đọc trước.
23. **"Chạy thử một CV trước hội đồng."** → `/api/v1/extract-cv`; chuẩn bị CV hư cấu, không dùng CV thật của người khác.
24. **"Notebook train ở đâu, chạy lại được không?"** → `training/retrain_v8_colab.ipynb`, `split_v8.py`, `build_dataset_v8.py`.

### E. Kết quả có chứng minh kết luận không
25. **"Luận văn nói v7, hệ thống chạy v8 — số nào là thật?"** → mục 0, việc 1. Phải thống nhất trước khi bảo vệ.
26. **"v8 có tốt hơn v7 không?"** → trên 18 CV chung: ngang (KTC chứa 0). Đừng nói "v8 tốt hơn v7" chung chung.
27. **"Sau hậu kiểm v7, công ty và ngoại ngữ thấp hơn base — sao vẫn chọn?"** → `3.6.3a.tex:115` còn `[MISSING]` đúng câu này.
28. **"Tập test v7 đã bị nhìn trước khi thiết kế dữ liệu?"** → `3.6.3a.tex:113` tự thừa nhận. Biết giải thích vì sao điều đó làm kết quả lạc quan.

### F. Dùng AI
29. **"Phần nào AI làm? Bạn kiểm tra thế nào?"** → `3.6.3a.tex:3`: huấn luyện và đo do Claude Code chạy trên GPU thuê; nhãn do GPT gán.
    *Mở:* `docs/ai-log.md` hiện **không nhắc v8 lần nào** — phải bổ sung việc AI gán nhãn, sinh CV tổng hợp, train và chấm v8; cột
    `verified` trong `claims.csv` đang trống — nên tự chạy lại bước chấm và ghi ngày.
30. **"Nhãn do GPT gán, đánh giá cũng bằng nhãn GPT — có vòng tròn không?"** → có rủi ro; bảng `tab:v7-conv` tự nêu điều này cho v7.

---

## 5. Cách luyện

1. Đọc mục 2 theo thứ tự, mỗi mục tự giải thích bằng lời của mình trong 1 phút.
2. Mở từng `file:dòng` ở mục 1 và 2.6, đọc code thật.
3. Tự trả lời mục 4 không nhìn ghi chú; đối chiếu với cột evidence.
4. Muốn luyện hỏi–đáp từng câu: nhờ Claude đóng vai hội đồng, một câu một lần, chấm điểm yếu trong câu trả lời.

## 6. Việc còn mở (cột quyết định để trống cho bạn)

| Việc | Quyết định của sinh viên |
|---|---|
| Chuyển mục 3.3.2/3.6.3a sang v8, hay giữ v7 và ghi rõ hệ thống chạy v8 | |
| Câu "không sử dụng CV do mô hình ngôn ngữ sinh ra" (`3.3.2.tex:1`) | |
| Nêu việc tập test 50 CV được chọn từ CV dễ | |
| Rà tay một mẫu nhãn test | |
| Chạy lại bước chấm và điền cột `verified` trong `evidence/claims.csv` | |
| 5 chỗ `[MISSING]` trong `final/v7/*.tex` | |
| Cập nhật `backend/README.md`, `smoke-stack.py` (còn `model-v4`, `prompt_version`) | |
| Bổ sung phần v8 vào `docs/ai-log.md` | |
