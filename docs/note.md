# Ghi chú đề xuất khắc phục theo từng bước

Đi kèm `docs/ft-improve-plan.md`. Sau mỗi bước, ghi lại: điều quan sát được (có số liệu và nguồn), đề xuất khắc phục, và trạng thái của từng đề xuất.

Trạng thái đề xuất: `mở`, `đang làm`, `đã làm`, `bỏ` (ghi lý do).

---

## Sau bước 1: chẩn đoán (2026-12-05; 1a và 1c đã xong, 1b đang chạy)

Nguồn: `evidence/ft-compare-v7b/diagnosis/error_analysis.md` và `scores_oldgold_vs_v7conv.md`.

### Quan sát

- v7-aug2 sai chủ yếu do **bỏ sót**. Base sai chủ yếu do **lấy thừa**. Tầng hậu kiểm chỉ loại được mục thừa, không bù được mục thiếu, nên ở biến thể B base thắng hai trường:
  - `experience.company`: 0,881 so với 0,750;
  - `languages`: 0,842 so với 0,727.
- Company (biến thể B):
  - v7-aug2 có 9 FN, trong đó 7 FN nằm ở 3 CV. Ở cả 3 CV, mô hình chỉ lấy công ty đầu tiên (pdf-005, pdf-038, pdf-055).
  - Base có 32 FP ở biến thể A, phần lớn là tên dự án hoặc tên trường. Hậu kiểm loại được 26.
- Languages:
  - v7-aug2 có 6 FN, trong đó 5 là ngoại ngữ ghi rõ trong CV.
  - v7-aug2 có 9 FP, trong đó 8 là ngôn ngữ lập trình hoặc kỹ năng mềm.
- Quy ước nhãn không phải nguyên nhân chính. Chấm bằng nhãn v7conv, khoảng cách ở B gần như không đổi:
  - company −0,131;
  - languages −0,114.

### Đề xuất

| # | Đề xuất | Bước áp dụng | Trạng thái |
|---|---|---|---|
| N1-1 | Thêm CV thật có **nhiều kinh nghiệm** (từ 3 công ty trở lên) và **nhiều ngoại ngữ** vào train | 2c | mở |
| N1-2 | Kiểm xem augmentation `drop` (xóa mục) có dạy mô hình bỏ mục không. Đếm số dòng `drop` có nhãn bị cắt bớt kinh nghiệm; nếu cần thì giảm tỷ lệ hoặc bỏ hẳn | 3b | đã làm (xem N2-x bên dưới) |
| N1-3 | Thêm ví dụ đối chứng vào train: ngoại ngữ thật (English, Japanese…) đặt cạnh ngôn ngữ lập trình (Java, Python…) trong cùng CV, nhãn chỉ giữ ngoại ngữ | 2c / 3b | mở |
| N1-4 | Cân nhắc thêm luật hậu kiểm loại ngôn ngữ lập trình khỏi `languages`, có thể dùng danh sách kỹ năng trong KB. Rẻ, nhưng không bù được phần bỏ sót | tùy chọn | mở |

### Kết quả 1b: tách hiệu ứng prompt (base dùng prompt v7, chạy CPU)

Nguồn: `ai-service/extraction/data/ft_compare/diag_v7b/base_v7prompt/`. Chấm bằng `eval.diagnose_v7b`, nhãn cũ, bootstrap 2000 vòng.

| Macro F1 | base, prompt v4 | base, prompt v7 (CPU) | v7-aug2 |
|---|---:|---:|---:|
| A (đầu ra trực tiếp) | 0,640 | 0,621 | 0,795 |
| B (sau hậu kiểm) | 0,719 | 0,684 | 0,802 |

- Đổi sang prompt v7 không giúp base: A −0,020 [−0,056; 0,037], B −0,036.
- Vì vậy phần cải thiện của v7-aug2 **đến từ fine-tune, không phải từ prompt**. So cùng prompt v7, ở A:
  - macro F1 +0,175 [0,079; 0,264];
  - hallucination −0,061.
- Đối chứng phần cứng: base dùng prompt v4 chạy lại trên CPU, so với cùng cấu hình trên GPU (nguồn: `evidence/ft-compare-v7b/diagnosis/prompt_cpu/`):
  - Macro F1 lệch nhỏ và không có ý nghĩa thống kê: A −0,015 [−0,037; 0,014], B −0,025.
  - **Riêng `languages` ở B lệch lớn: 0,842 trên GPU so với 0,716 trên CPU.** Lợi thế ngoại ngữ của base sau hậu kiểm vì vậy không ổn định, phụ thuộc phần cứng hoặc khác biệt số học khi giải mã.
- So cùng điều kiện CPU, macro F1 của v7-aug2 cao hơn base dùng prompt v4:
  - A: +0,170 [0,073; 0,272];
  - B: **+0,108 [0,022; 0,203], có ý nghĩa thống kê**.
- Lưu ý: v7-aug2 chạy trên GPU. Để so trọn cùng điều kiện, cần chạy lại v7-aug2 trên CPU.

### Kết luận 1d

1. Phần cải thiện của v7-aug2 **đến từ fine-tune**. Prompt v7 không giúp base: macro F1 chênh −0,005 khi so cùng điều kiện CPU.
2. Đổi nhãn sang quy ước v7conv **không** giải thích khoảng cách ở company và languages.
3. Phần thua ở B có hai nguồn:
   - company: v7-aug2 **bỏ sót** thật (khoảng 7 FN ở 3 CV có bố cục khó);
   - languages: chênh lệch nằm trong mức dao động do phần cứng.
4. Nguồn dao động lớn nhất là **cỡ mẫu nhỏ và chênh lệch phần cứng**. Chương 3 nên nêu rằng chênh lệch dưới khoảng 0,03 macro F1 nằm trong mức nhiễu.

→ Bước tiếp theo nên ưu tiên N2-4 (CV có bố cục khó và ngoại ngữ) và 2b (mở rộng tập test). Sửa augmentation (N2-1) và nhãn (N2-3) đã xong, chờ build lại.

---

## Sau N1-2: kiểm augmentation và nhãn train (2026-12-05)

Nguồn: `evidence/ft-compare-v7b/diagnosis/drop_audit.md` và `.json`. Script `training/audit_drop_v7.py`.

### Quan sát

- **Phân bố 424 dòng train:**
  - 132 dòng thật, 51 swap, 47 layout, 34 drop;
  - 118 recombine, 30 header_swap, 12 oversample.
- **Drop xóa mục nào:** 19 dòng personal_info, 10 personal_projects, 3 certificates, **2 experience**, 0 languages.
- **Drop rò rỉ:**
  - 13/34 dòng drop vẫn còn giá trị đã xóa trong văn bản;
  - với experience, **1/2 là rò rỉ thật**: dòng `v7-pdf-173-aug` có nhãn experience rỗng nhưng văn bản còn VNPT (Claude đã kiểm lại);
  - 1/2 rò rỉ theo nghĩa: pdf-022 vẫn còn tóm tắt hai đợt thực tập.

  → Drop có dạy mô hình bỏ sót, nhưng quy mô quá nhỏ để giải thích 7 FN company ở test.
- **Nhãn thật thiếu ngoại ngữ:** pdf-105 và pdf-106 (cùng nội dung), pdf-191 thiếu English. Kiểm theo heuristic, chưa xác nhận CV nào thiếu nhãn kinh nghiệm.
- **Recombine:**
  - không làm mất company;
  - tạo mới 2 dòng thiếu nhãn English (recombine-48, recombine-118) và kế thừa thêm 1 dòng.
- **Phân bố ngoại ngữ:**
  - train có 59,4% dòng không có ngoại ngữ, trong khi test chỉ 38,2%;
  - train ít ví dụ ngoại ngữ hơn test.
- **Đa kinh nghiệm không thiếu:** 34,2% dòng train có ≥2 experience, so với 14,7% ở test.
- **Bố cục:** CV test pdf-055 có mục SKILLS chen giữa các công ty và tên bị tách dòng. Train chỉ có khoảng 1 CV giống như vậy.

### Đề xuất

| # | Đề xuất | Bước áp dụng | Trạng thái |
|---|---|---|---|
| N2-1 | Sửa `_drop`: sau khi xóa, kiểm toàn văn bản xem còn company, job_title, ngoại ngữ của mục đã xóa không; còn thì bỏ variant đó. Thêm test hồi quy pdf-173 | 3b | đã làm (code; chưa build lại) |
| N2-2 | Sửa recombine: nhãn phải gồm cả thông tin xuyên mục trong đoạn được chép (vd English trong mô tả kinh nghiệm); lưu donor/section/span để kiểm | 3b | mở |
| N2-3 | Sửa nhãn English cho pdf-105, pdf-106, pdf-191 theo một quy ước thống nhất (giữ quy tắc: không tự suy ngoại ngữ từ TOEIC/IELTS nằm trong chứng chỉ), rồi build lại augmentation | 2a | đã làm (sửa nhãn; chưa build lại) |
| N2-4 | Thêm CV thật (đã rà) có mục xen kẽ (SKILLS giữa các công ty), tên công ty hoặc ngày bị tách dòng, và nhiều ngoại ngữ; ưu tiên hơn CV "nhiều công ty" nói chung (N1-1 cần thu hẹp) | 2c | mở |
| N2-5 | Ablation: train sạch / bỏ drop / bỏ recombine, cùng prompt, seed và scorer, trên tập held-out mới, để chứng minh nhân quả | 3d | mở |

Kết luận: nguyên nhân bỏ sót **chủ yếu không do drop**, mà do (a) thiếu ví dụ bố cục khó giống test và (b) độ phủ ngoại ngữ thấp cộng một vài nhãn thiếu English. Sửa drop và recombine vẫn nên làm vì rẻ và đúng nguyên tắc.

### Kết quả N2-3 (2026-12-05, OpenCode `openai/gpt-6.1-terra`, Claude rà)

- Nhãn `languages` của pdf-105, pdf-106, pdf-191 đổi từ `[]` sang `[{"language": "English", "note": null}]`. Không đổi trường nào khác.
- Căn cứ (Claude đã đọc lại văn bản gốc):
  - pdf-105 và pdf-106: "strong problem-solving and English skills". Hai CV cùng nội dung.
  - pdf-191: bằng Bachelor of Arts in English Language và dịch vụ dịch Anh–Việt.
- Kiểm tra: `schema_errors=0`, `ungrounded=0`; `test_build_dataset_v7` 18 test qua.
- Bản gốc sao lưu ở `data/labels_v7/out_before_n2_3/`, log ở `data/labels_v7/fix_n2_3.json`. Thư mục `data/` bị gitignore nên không có lịch sử git.
- Rà thêm: không còn ca thiếu English rõ ràng nào khác. pdf-023 chỉ có điểm môn English; pdf-165 và pdf-177 là mô tả sản phẩm.
- **Chưa build lại** `data/retrain_v7/`. Khi train lần sau phải build lại để nhãn mới có hiệu lực, kể cả các dòng augmentation sinh từ 3 CV này.

### Kết quả N2-1 (2026-12-05, OpenCode `openai/gpt-6.1-sol`, Claude rà diff)

- `training/augment_v7.py` (`_drop`): bỏ variant nếu "anchor" của mục bị xóa vẫn còn trong văn bản mới.
  - Anchor gồm: company, job_title, tên dự án, github_url, ngoại ngữ, chuỗi chứng chỉ hoặc giải thưởng, trường personal_info.
  - So khớp bỏ dấu, bỏ khoảng trắng, không phân biệt hoa thường; anchor ngắn hơn 3 ký tự thì bỏ qua.
  - Không gọi thêm RNG, nên các dòng không bị ảnh hưởng giữ nguyên kết quả.
- Đo trên 132 dòng thật, cùng seed với builder:
  - số dòng drop vẫn là 34;
  - số dòng rò rỉ giảm từ 3 xuống 0 (pdf-004, pdf-069, pdf-173 được thay bằng drop an toàn khác);
  - 129/132 kết quả giữ nguyên.
- Test: 142 test (augment v7, v7b, build dataset, audit) đều qua. `data/retrain_v7/` không đổi (kiểm sha256 của 26 file).
- Hạn chế: so khớp chuỗi con không có ranh giới từ, nên có thể chặn thừa (vd job_title "Intern" khớp cả "internship"). Sai theo hướng an toàn, chỉ làm giảm số dòng drop; số đo hiện tại không giảm.

---

## Sau v8 (2026-12-06)

Nguồn: `evidence/ft-compare-v8/gguf/report.md`. Chấm GGUF Q4_K_M trên GPU bằng bộ sinh của hệ thống, 50 CV test, bootstrap 2000 vòng. Base được chuyển đổi bằng cùng `llama.cpp` với v8.

- Macro F1: A +0,174, B +0,114, cả hai có ý nghĩa thống kê.
- Các trường tăng có ý nghĩa: languages (A +0,342), skills, honours.
- company: A +0,285, có ý nghĩa; B +0,140, sát ngưỡng ý nghĩa.
- education.school: −0,024 ở A và −0,034 ở B, không có ý nghĩa. Đây là điểm cần theo dõi.
- certificates vẫn thấp (0,34) dù tăng.

### Đề xuất

| # | Đề xuất | Trạng thái |
|---|---|---|
| N3-1 | Phân tích lỗi certificates và education.school của v8 | mở |
| N3-2 | 2 CV bị cắt hoặc lặp ở v8: kiểm loop guard, cân nhắc 2 epoch | mở |
| N3-3 | Khóa nhãn test (người dùng rà 046, 175 và các nhãn đã sửa), rồi chấm lại | mở |
