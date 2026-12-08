# Chẩn đoán v7b — 34 CV

- Chỉ đọc dữ liệu đã có; không chạy suy luận hay đụng hai job nền.
- Đơn vị đếm là **FP/FN**, không phải CV; một tên sai có thể tạo cả FP và FN.
- Company: greedy token_set_ratio ≥90, 1–1; các trường còn lại: tập chuỗi normalize chính xác.
- Toàn bộ lỗi base/v7aug2 của hai trường chính đã đọc rà với CV; v7aug và certificates/honours chỉ heuristic.
- Phân loại nguyên nhân không đổi kết quả scorer. (iii) là không có căn cứ, không khẳng định ý định bịa.
- Chi tiết gold/pred mọi CV, A/B, assignment, phân loại trước/sau rà và chuyển tiếp: `error_analysis.json`.
- Không tạo bộ spec mới: đây là chẩn đoán chỉ đọc, giữ phạm vi bốn artifacts và hai file mã/test.

## Đếm lỗi theo loại

i: quy ước; ii: sót; iii: thừa không căn cứ; iv: ranh giới/định dạng/nhầm trường; v: khác.
Mỗi ô loại là **FP/FN**.

| Model | Trường | Biến thể | TP | FP | FN | i | ii | iii | iv | v |
|---|---|---|---:|---:|---:|---|---|---|---|---|
| base | experience.company | A | 27 | 32 | 0 | 0/0 | 0/0 | 1/0 | 31/0 | 0/0 |
| base | languages | A | 25 | 39 | 1 | 5/1 | 0/0 | 32/0 | 2/0 | 0/0 |
| base | certificates | A | 8 | 14 | 6 | 4/2 | 0/4 | 0/0 | 0/0 | 10/0 |
| base | honours | A | 0 | 17 | 7 | 0/4 | 0/3 | 3/0 | 0/0 | 14/0 |
| base | experience.company | B | 26 | 6 | 1 | 0/1 | 0/0 | 0/0 | 6/0 | 0/0 |
| base | languages | B | 24 | 7 | 2 | 4/2 | 0/0 | 1/0 | 2/0 | 0/0 |
| base | certificates | B | 8 | 14 | 6 | 4/2 | 0/4 | 0/0 | 0/0 | 10/0 |
| base | honours | B | 0 | 14 | 7 | 0/4 | 0/3 | 0/0 | 0/0 | 14/0 |
| v7aug | experience.company | A | 19 | 7 | 8 | 0/0 | 0/8 | 0/0 | 7/0 | 0/0 |
| v7aug | languages | A | 25 | 21 | 1 | 1/0 | 0/1 | 6/0 | 10/0 | 4/0 |
| v7aug | certificates | A | 4 | 15 | 10 | 9/8 | 0/2 | 0/0 | 0/0 | 6/0 |
| v7aug | honours | A | 4 | 7 | 3 | 0/3 | 0/0 | 0/0 | 0/0 | 7/0 |
| v7aug | experience.company | B | 19 | 2 | 8 | 0/1 | 0/7 | 0/0 | 2/0 | 0/0 |
| v7aug | languages | B | 25 | 18 | 1 | 1/0 | 0/1 | 3/0 | 10/0 | 4/0 |
| v7aug | certificates | B | 4 | 15 | 10 | 9/8 | 0/2 | 0/0 | 0/0 | 6/0 |
| v7aug | honours | B | 4 | 7 | 3 | 0/3 | 0/0 | 0/0 | 0/0 | 7/0 |
| v7aug2 | experience.company | A | 18 | 4 | 9 | 1/1 | 0/7 | 0/0 | 3/1 | 0/0 |
| v7aug2 | languages | A | 20 | 9 | 6 | 1/1 | 0/5 | 0/0 | 8/0 | 0/0 |
| v7aug2 | certificates | A | 11 | 10 | 3 | 3/2 | 0/1 | 0/0 | 0/0 | 7/0 |
| v7aug2 | honours | A | 5 | 5 | 2 | 0/2 | 0/0 | 0/0 | 0/0 | 5/0 |
| v7aug2 | experience.company | B | 18 | 3 | 9 | 1/2 | 0/7 | 0/0 | 2/0 | 0/0 |
| v7aug2 | languages | B | 20 | 9 | 6 | 1/1 | 0/5 | 0/0 | 8/0 | 0/0 |
| v7aug2 | certificates | B | 11 | 10 | 3 | 3/2 | 0/1 | 0/0 | 0/0 | 7/0 |
| v7aug2 | honours | B | 5 | 5 | 2 | 0/2 | 0/0 | 0/0 | 0/0 | 5/0 |

## Hậu kiểm A → B

| Model | Trường | FP giảm | FN giảm (âm = tăng) | Sửa, model kia vẫn lỗi | Sửa, model kia vốn đúng A | Cùng sửa |
|---|---|---:|---:|---:|---:|---:|
| base | experience.company | 26 | -1 | 2 | 24 | 0 |
| base | languages | 32 | -1 | 0 | 32 | 0 |
| v7aug2 | experience.company | 1 | 0 | 0 | 2 | 0 |
| v7aug2 | languages | 0 | 0 | 0 | 0 | 0 |

- Các số cột “sửa” đếm lỗi FP/FN riêng: sửa ranh giới Computing ở pdf-038 giải quyết **1 FP + 1 FN**.
- Chỉ base sửa được 2 FP company tại pdf-012 (Fpoly Library, Fiora); v7aug2 thiếu tên dự án tương ứng ở personal_projects nên B không nhận ra để chuyển loại.
- Ngược lại v7aug2 sửa 1 FP + 1 FN Computing tại pdf-038; base vốn khớp đúng company này ở A.
- B tạo FN company FPT University tại pdf-119 cho **cả hai** model (v7conv xác nhận đây là dự án học tập). B còn tạo FN English tại pdf-007 riêng base theo nhãn cũ.
- 32 FP languages được B bỏ khỏi base đều không còn lỗi tương ứng ở v7aug2 từ A; không được diễn giải là 32 lỗi v7aug2 mà B không sửa.


## Ví dụ — experience.company

| CV | Model | A → B (TP/FP/FN) | Gold cũ | Pred A → B | Nhận xét |
|---|---|---|---|---|---|
| pdf-005 | v7aug2 | 1/0/1 → 1/0/1 | ["LIMITED LIABILITY COMPANY GOOWEB", "FPT SOFTWARE"] | ["LIMITED LIABILITY COMPANY GOOWEB"] → ["LIMITED LIABILITY COMPANY GOOWEB"] | Có công ty trong khối kinh nghiệm CV, v7aug2 chỉ lấy công ty đầu; B không sinh thêm. |
| pdf-038 | v7aug2 | 0/1/5 → 1/0/4 | ["Công Ty Cổ Phần Công Nghệ Và Truyền Thông Computing", "VNPT - Vinaphone - Bình Dương", "Tòa nhà Trung tâm Hành chính tỉnh Bình Dương", "Công Ty Cổ Phần Viễn Thông FPT", "Công ty Tài chính TNHH Một thành viên Shinhan Việt Nam"] | ["Công Ty Cổ Phần Công Nghệ Và Truyền Thông Computing, Thực Tập Sinh"] → ["Công Ty Cổ Phần Công Nghệ Và Truyền Thông Computing"] | Company dính ', Thực Tập Sinh'; dấu phẩy làm token_set=87,805 < 90; B tách được.; Có công ty trong khối kinh nghiệm CV, v7aug2 chỉ lấy công ty đầu; B không sinh thêm. |
| pdf-055 | v7aug2 | 1/0/2 → 1/0/2 | ["MI-JACK MANUFACTURING GLOBAL VIETNAM", "VNG CORPORATION", "SHOPEE PTE. LTD AND THE SIGNATUREN JOINT-STOCK COMPANY"] | ["MI-JACK MANUFACTURING GLOBAL"] → ["MI-JACK MANUFACTURING GLOBAL"] | Có công ty trong khối kinh nghiệm CV, v7aug2 chỉ lấy công ty đầu; B không sinh thêm. |
| pdf-125 | v7aug2 | 0/1/1 → 0/1/1 | ["Inseclab/ University of Information Technology"] | ["Inseclab"] → ["Inseclab"] | Inseclab so với Inseclab/ University of Information Technology: cùng đơn vị, tên ngắn không qua matcher. |
| pdf-012 | v7aug2 | 0/2/0 → 0/2/0 | [] | ["Fpoly Library", "Fiora"] → ["Fpoly Library", "Fiora"] | Đã rà: tên dự án trong CV bị đưa vào company, không phải việc làm tại công ty. |
| pdf-064 | base | 0/2/0 → 0/2/0 | [] | ["PC Shop", "PC Shop"] → ["PC Shop", "PC Shop"] | Đã rà: tên dự án trong CV bị đưa vào company, không phải việc làm tại công ty. |
| pdf-119 | v7aug2 | 1/0/0 → 0/0/1 | ["FPT University"] | ["FPT University"] → [] | FPT University là dự án học tập; v7conv bỏ experience, B loại đúng loại. |
| pdf-072 | base | 1/3/0 → 1/1/0 | ["FPT Software"] | ["FPT Software", "Culture Quest Lite Project", "Coffee Management SaaS Project", "Beautyskin (E-commerce)"] → ["FPT Software", "Beautyskin (E-commerce)"] | Đã rà: tên dự án trong CV bị đưa vào company, không phải việc làm tại công ty. |

## Ví dụ — languages

| CV | Model | A → B (TP/FP/FN) | Gold cũ | Pred A → B | Nhận xét |
|---|---|---|---|---|---|
| pdf-125 | v7aug2 | 0/7/0 → 0/7/0 | [] | ["Python", "Dart", "C/C++", "Java", "JavaScript", "HTML/CSS", "SQL"] → ["Python", "Dart", "C/C++", "Java", "JavaScript", "HTML/CSS", "SQL"] | CV ghi Languages dưới TECHNICAL SKILLS; 7 ngôn ngữ lập trình, không phải ngoại ngữ. |
| pdf-038 | v7aug2 | 1/1/0 → 1/1/0 | ["Tiếng Anh"] | ["Tiếng Anh", "Làm việc nhóm"] → ["Tiếng Anh", "Làm việc nhóm"] | Làm việc nhóm là kỹ năng mềm ngay sau khối Tiếng Anh, không phải ngoại ngữ. |
| pdf-112 | v7aug2 | 0/0/2 → 0/0/2 | ["Tiếng Anh", "Tiếng Nhật"] | [] → [] | Không có mục dự đoán khớp nhãn. |
| pdf-055 | v7aug2 | 0/0/1 → 0/0/1 | ["English"] | [] → [] | Không có mục dự đoán khớp nhãn. |
| pdf-007 | v7aug2 | 0/0/1 → 0/0/1 | ["English"] | [] → [] | Nhãn cũ suy English từ TOEIC 815; không có tên ngoại ngữ tường minh, v7conv bỏ. |
| pdf-030 | v7aug2 | 0/1/0 → 0/1/0 | [] | ["English"] → ["English"] | CV ghi Good English reading; nhãn cũ bỏ sót, v7conv thêm English. |
| pdf-011 | base | 0/1/1 → 0/1/1 | ["Tiếng Anh"] | ["English"] → ["English"] | Cùng ngoại ngữ nhưng khác cách gọi Việt/Anh; scorer so tập chính xác. |
| pdf-040 | base | 0/1/0 → 0/1/0 | [] | ["English"] → ["English"] | CV ghi English: Aptis General B1, nhưng cả hai nhãn để rỗng; lỗi nhãn còn lại. |
| pdf-061 | base | 1/1/0 → 1/1/0 | ["English"] | ["English", "Vietnamese"] → ["English", "Vietnamese"] | Vietnamese xuất hiện trong mô tả dữ liệu/nhãn hàng, không phải năng lực ngoại ngữ. |

## Số liệu và nhận định

| Nhãn | Biến thể | Trường | base | v7aug | v7aug2 | v7aug2 − base [CI95] |
|---|---|---|---:|---:|---:|---|
| old | A | experience.company | 0,628 | 0,717 | 0,735 | 0,107 [-0,184; 0,402] |
| old | A | languages | 0,556 | 0,694 | 0,727 | 0,172 [-0,031; 0,378] |
| old | B | experience.company | 0,881 | 0,792 | 0,750 | -0,131 [-0,327; 0,096] |
| old | B | languages | 0,842 | 0,725 | 0,727 | -0,115 [-0,330; 0,083] |
| v7conv | A | experience.company | 0,612 | 0,692 | 0,708 | 0,097 [-0,195; 0,395] |
| v7conv | A | languages | 0,556 | 0,694 | 0,764 | 0,208 [0,003; 0,437] |
| v7conv | B | experience.company | 0,897 | 0,809 | 0,766 | -0,131 [-0,330; 0,103] |
| v7conv | B | languages | 0,877 | 0,725 | 0,764 | -0,114 [-0,336; 0,088] |

**Nguyên nhân chính (B, nhãn cũ):**

1. **Company: giảm recall do chỉ lấy công ty đầu.** v7aug2 có 18 TP/3 FP/9 FN, base 26/6/1. 7/9 FN v7aug2 là bỏ sót thật ở đúng 3 CV: pdf-005 (1), pdf-038 (4), pdf-055 (2); base lấy đủ cả 7. v7aug cũng chỉ có một experience ở cả 3 CV này. Precision v7aug2 tốt hơn base (0,857 so 0,812), nhưng recall thấp hơn (0,667 so 0,963).
2. **Company: quy ước chỉ là phần phụ.** 1 FP + 1 FN do tên ngắn Inseclab; 1 FN do FPT University trong gold cũ. Còn 2 FP là dự án Fpoly Library/Fiora. B loại 26/32 FP company của base nhưng chỉ sửa ranh giới Computing cho v7aug2; không phục hồi 7 công ty thiếu.
3. **Languages: nhầm loại trường + bỏ sót.** 8/9 FP v7aug2 là 7 ngôn ngữ lập trình tại pdf-125 và “Làm việc nhóm” tại pdf-038; 5/6 FN là ngoại ngữ ghi rõ ở pdf-011 (1), pdf-055 (1), pdf-112 (2), pdf-157 (1). Hai lỗi quy ước còn lại: English pdf-030 (FP), pdf-007 (FN). B không sửa lỗi languages nào của v7aug2.
4. **Tương tác hậu kiểm làm đảo thứ hạng A → B.** Base company tăng 0,628 → 0,881 và languages 0,556 → 0,842; v7aug2 chỉ tăng company 0,735 → 0,750, languages giữ 0,727. `app/postprocess/grounding.py:81–127` chấp nhận language/note xuất hiện trong CV trước khi kiểm tra nhóm alias; vì vậy Python và Làm việc nhóm vẫn qua B. Company được sửa/chuyển sang dự án dựa trên tên và cấu trúc `personal_projects` (`experience_fix.py:35–87`, `cleanup.py:140–176`), không sinh công ty thiếu.
5. **Đổi nhãn hiện tại không giải thích được khoảng cách.** Với v7conv, B company base/v7aug2 = 0,897/0,766 (Δ −0,131); languages = 0,877/0,764 (Δ −0,114), gần nguyên khoảng cách cũ. v7conv vẫn chưa giải quyết alias English/Tiếng Anh, tên ngắn Inseclab, và các nhãn ngoại ngữ rỗng ở pdf-032/pdf-040/pdf-064. Chưa thể coi v7conv là gold hoàn toàn sạch.

- Kiểm tra metadata của 3 CV mất company: v7aug2 xuất 531/1302/693 tokens, đều dưới max_new_tokens=4096 của run; không có cờ truncated được ghi cho các CV này. Không có bằng chứng lỗi do chạm giới hạn token. Đây là quan sát đầu ra, chưa chứng minh nguyên nhân huấn luyện (prompt, augmentation hay loss).

## Khả năng tái chạy

```bash
.venv/bin/python -m eval.diagnose_v7b --mode scores \
  --pred base=data/ft_compare/run_v7b/base/all_pdf/predictions.jsonl \
  --pred v7aug=data/ft_compare/run_v7b/v7aug/all_pdf/predictions.jsonl \
  --pred v7aug2=data/ft_compare/run_v7b/v7aug2/all_pdf/predictions.jsonl \
  --pred base_v7prompt=data/ft_compare/diag_v7b/base_v7prompt/all_pdf/predictions.jsonl \
  --pred base_v4prompt_cpu=data/ft_compare/diag_v7b/base_v4prompt_cpu/all_pdf/predictions.jsonl
```

- Chạy từ `ai-service/extraction`; thêm model chỉ sau khi job hoàn tất. Thiếu CV/status không hợp lệ được báo, không âm thầm chấm tập con.
- Chưa tách hiệu ứng prompt v4/v7 và GPU/CPU; không thể quy kết chênh lệch hiện tại riêng cho fine-tune.
- CI95 của hai chênh lệch B cũ đều chứa 0; 34 CV chưa đủ kết luận model thua có ý nghĩa thống kê.
- Đối chiếu report: match, 96 giá trị điểm làm tròn.
- Phân loại thủ công khóa SHA256 nguồn base/v7aug2 và hai gold/cases đã rà; muốn thay hai nguồn này dùng chế độ scores, không giả nhận đã rà.
