# Kiến thức module 1: Trích xuất CV (phần của Hocnv)

Cập nhật 2026-12-18, theo mô hình **v9** và quyển `docs/reports/do_an_final_Long_Học_Lộc.pdf`. Bản cũ theo v4 nằm trong lịch sử Git.

**Cách dùng.** File này dạy kiến thức. [defense-notes.md](defense-notes.md) là bộ câu hỏi phản biện (mã A1–A9, B1–B8, C1–C9). Học xong một phần thì
mở các câu có mã ghi ở cuối phần đó và tự trả lời thành tiếng. Các "ý chính" dưới đây là dữ kiện để bạn tự nói bằng lời mình, không phải lời văn để thuộc.

Viết tắt: `EXT` = `ai-service/extraction`, `REC` = `backend/recruitment-service/src/main/java/recruit/demo`, `IDN` = `backend/identity-service/src/main/java/recruit/demo`.

| Phần | Nội dung | Mức dễ bị hỏi |
|---|---|---|
| 1 | Toàn cảnh, số phải nhớ | Chắc chắn |
| 2 | Đọc PDF, DOCX | Cao |
| 3 | Mô hình ngôn ngữ, LoRA, QLoRA | Cao |
| 4 | Dữ liệu và nhãn | Rất cao |
| 5 | Đánh giá | Rất cao |
| 6 | Hậu kiểm và chuẩn hoá kỹ năng | Cao |
| 7 | Phục vụ mô hình | Vừa |
| 8 | Backend: tải CV, nhập hàng loạt, mẫu CV | Cao |
| 9 | Tài khoản và đăng nhập | Vừa |
| 10 | Điểm yếu phải tự nói ra, lịch học | Chắc chắn |

---

## 1. Toàn cảnh

**Nói trong 30 giây:** ứng viên tải CV PDF hoặc DOCX; backend Java đọc ra chữ; mô hình Qwen3-1.7B đã tinh chỉnh chuyển chữ thành JSON; hệ thống đối chiếu JSON với CV gốc
để bỏ thông tin bịa; chuẩn hoá tên kỹ năng; ứng viên xem, sửa và xác nhận.

```
PDF/DOCX ─► Java đọc chữ ─► lời nhắc ─► Qwen3-1.7B ─► sửa JSON ─► hậu kiểm ─► chuẩn hoá kỹ năng ─► form ứng viên sửa
         PDFBox/POI      prompt.py   llama.cpp     json_parse   postprocess/   kb/linker, kg/enrich
```

Nhìn theo kiểu backend: dịch vụ AI là một hàm `String cvText → JSON`. Nó không giữ trạng thái, không đọc MySQL của hệ thống. Phần khó nằm ở chỗ hàm này **có thể trả sai**,
nên trước và sau nó đều có lớp kiểm tra.

| Lỗi | Mã HTTP ứng viên nhận | Nơi phát sinh |
|---|---|---|
| Tệp hỏng, sai đuôi, quá 10 trang | 400 | Java |
| Đọc được dưới 50 ký tự (PDF ảnh) | 422 | Java |
| CV dài quá ngữ cảnh mô hình | 413 | Dịch vụ AI |
| Mô hình trả rỗng hoặc không đọc được JSON | 502 | Dịch vụ AI |
| Đang bận quá 30 giây, hoặc dịch vụ tắt | 503 | Dịch vụ AI / Java |

### Các số phải nhớ

| Nhóm | Số |
|---|---|
| Dữ liệu | 693 CV PDF thật → lọc còn 569 = **479** huấn luyện + **30** theo dõi + **60** đánh giá |
| Mô hình | Qwen3-1.7B; LoRA r = 16, α = 32; học ~17,4 triệu tham số (~1%) |
| Huấn luyện | 3 epoch, 180 bước, RTX 3090, 9,2 phút, VRAM đỉnh 12,85 GB |
| F1 trước hậu kiểm | 0,558 → **0,852** |
| F1 sau hậu kiểm | 0,572 → **0,848**; chênh +0,276, KTC 95% [0,235; 0,324] |
| Thông tin ngoài nguồn, trước hậu kiểm | 0,041 → 0,004 (18/437 → 2/447 giá trị) |
| JSON hợp lệ | 50/60 → 60/60 |
| Khi chạy thật | GGUF Q4_K_M, ~1,1 GB, llama.cpp |

Tự kiểm: vẽ lại sơ đồ trên giấy, chỉ được từng ô nằm ở file nào.

---

## 2. Đọc chữ từ PDF và DOCX

**Vì sao khó.** PDF là bản vẽ: nó lưu "ký tự này ở toạ độ (x, y)", không lưu đoạn văn hay cột. Đọc theo hàng ngang thì CV hai cột bị trộn:

```
Trang:    Java, SQL      | FPT Software          Đọc ngang: "Java, SQL FPT Software / Git 2023 - nay"   (sai)
          Git            | 2023 - nay            Cắt cột:   "Java, SQL / Git" rồi "FPT Software / 2023 - nay"
```

**XY-cut đệ quy** (`REC/extraction/pdf/PdfTextExtractor.java`):

1. PDFBox cho các cụm chữ kèm toạ độ; gom cụm có y gần nhau thành dòng; tách dòng ở khe ngang lớn.
2. Tìm dải trắng **dọc** rộng nhất. Chỉ coi là hai cột khi mỗi bên có ít nhất 3 dòng và rộng ít nhất 25% vùng. Có thì cắt, đọc trái trước rồi phải.
3. Không có thì tìm dải trắng **ngang** đủ lớn, cắt trên và dưới.
4. Lặp lại cho từng phần tới khi không cắt được nữa.

Điều kiện 25% để cột ngày tháng hẹp bên lề không bị hiểu nhầm là một cột nội dung.

**DOCX** dùng Apache POI lấy chữ, không cần xét toạ độ vì Word có lưu đoạn văn và bảng.

**Câu hay hỏi**

- *CV scan?* Trả 422, hệ thống không có OCR. "Scan" trong Bảng 3.2 là PDF đã có sẵn lớp chữ.
- *Điểm F1 có tính lỗi đọc PDF không?* Không. Phép đo bắt đầu từ văn bản đã đọc. Đây là hạn chế quyển đã nêu.
- *Khi nào XY-cut sai?* Khi tiêu đề chạy ngang qua khe giữa hai cột, hoặc khe quá hẹp. Nên thử trước vài CV mẫu.

→ Luyện: **A7**, **B8**.

---

## 3. Mô hình ngôn ngữ, LoRA, QLoRA

### 3.1. Mô hình sinh chữ thế nào

- Văn bản cắt thành **token** (mảnh từ). Mô hình nhận chuỗi token, dự đoán token kế tiếp, nối vào rồi lặp lại. Gọi là **tự hồi quy**.
- **Tự chú ý** (self-attention): khi xử lý một token, mô hình cân nhắc mức liên quan của các token đứng trước. Nhờ đó "Java" trong mục Dự án khác "Java" trong mục Kỹ năng.
- **Giải mã tham lam** (temperature = 0): luôn chọn token xác suất cao nhất. Trích xuất cần ổn định, không cần sáng tạo, nên cùng CV cho cùng kết quả.

### 3.2. Vì sao LLM, vì sao cỡ 1,7 tỷ

| Cách | Được | Vướng |
|---|---|---|
| Regex | Email, số điện thoại | Không bao quát được bố cục tự do |
| NER | Tìm được từng tên công ty, ngày | Còn phải ghép công ty – chức danh – thời gian thành một mục; cần nhãn mức token |
| API ngoài (GPT…) | Không cần huấn luyện | CV là dữ liệu cá nhân, phải gửi ra ngoài |
| LLM nhỏ chạy nội bộ | Sinh thẳng JSON lồng nhau, dữ liệu ở lại | Có thể bịa, cần tinh chỉnh và hậu kiểm |

Trong 12 mô hình sàng lọc trên 50 CV (Bảng 3.5), Qwen3-4B cao hơn (0,720 so với 0,684) nhưng cần 4.348 MiB và 12,3 giây, so với 2.608 MiB và 7,3 giây. Chọn 1.7B là **đánh đổi**.
Nhóm chưa đo NER, GPT, và chưa tinh chỉnh bản 4B.

### 3.3. LoRA

Ví dụ dễ hình dung: có một thư viện rất lớn không muốn sửa mã nguồn, bạn viết một lớp bọc nhỏ chỉnh lại đầu ra. LoRA giống vậy: khoá ma trận gốc W, chỉ học phần chỉnh nhỏ.

```
W' = W + (α/r) · B · A          α/r = 32/16 = 2
W: 2048 × 2048 = 4,19 triệu số (khoá)
B: 2048 × 16 và A: 16 × 2048 = 65.536 số (học)
```

- **r (hạng)**: độ rộng của phần chỉnh. Lớn hơn thì học được nhiều hơn, tốn hơn, dễ quá khớp hơn.
- **α**: hệ số khuếch đại phần chỉnh. Quyển viết gọn `W' = W + BA`; hệ số α/r được gộp vào, cần nói được khi bị hỏi.
- B khởi tạo bằng 0, nên lúc bắt đầu mô hình y hệt mô hình gốc.
- Gắn vào 7 phép chiếu mỗi lớp: 4 của chú ý (q, k, v, o) và 3 của mạng truyền thẳng (gate, up, down).
- Tự tính: q, o mỗi cái 65.536; k, v mỗi cái 16·(2048+1024) = 49.152; gate, up, down mỗi cái 16·(2048+6144) = 131.072. Một lớp 622.592, nhân 28 lớp ≈ **17,4 triệu**.

### 3.4. QLoRA và hai lần "4 bit"

QLoRA = LoRA, nhưng W được nén còn 4 bit trong lúc huấn luyện để tốn ít bộ nhớ. Đừng nhầm:

| | Khi nào | Kiểu nén | Mục đích |
|---|---|---|---|
| Lần 1 | Huấn luyện và khi đo F1 | NF4 (bitsandbytes) | Vừa bộ nhớ GPU |
| Lần 2 | Chạy thật | Q4_K_M (GGUF, llama.cpp) | Tệp nhỏ, chạy nhanh |

### 3.5. Huấn luyện

- **Mẫu học** = lời nhắc + văn bản CV + JSON đúng. **Mất mát** đo mức mô hình đoán sai token; chỉ tính trên phần JSON, vì không cần dạy mô hình viết lại CV.
- **Epoch** = đi hết 479 CV một lượt. Cập nhật trọng số sau mỗi 8 mẫu: 479/8 ≈ 60 bước mỗi epoch, 3 epoch = 180 bước.
- **Tích luỹ gradient**: GPU xử lý 1 mẫu mỗi lượt, cộng dồn 8 lượt rồi mới cập nhật. Kết quả gần như lô 8 mà tốn ít bộ nhớ.
- **Tốc độ học** 2·10⁻⁴: bước chỉnh lớn cỡ nào. "Cosine, warmup 5%" = tăng dần lúc đầu, giảm dần về cuối.
- **Quá khớp**: học thuộc dữ liệu huấn luyện. Dấu hiệu: mất mát huấn luyện giảm nhưng mất mát tập theo dõi tăng.

| Bước | Mất mát theo dõi | F1 theo dõi |
|---|---|---|
| 60 | 0,0460 | 0,632 |
| 120 | **0,0386** | 0,766 |
| 180 (chọn) | 0,0394 | **0,797** |

*Sao chọn bước 180 khi mất mát thấp nhất ở bước 120?* Mất mát đo từng token, kể cả dấu ngoặc và cách viết mô tả. F1 đo đúng thứ người dùng cần: trường có điền đúng không. Mức tăng
mất mát rất nhỏ (0,0008) còn F1 tăng 0,031. Phần phải thừa nhận: tập theo dõi chỉ có 30 CV, chỉ so 3 bản lưu, và chưa thử huấn luyện lâu hơn.

→ Luyện: **A1**, **A2**. File: `EXT/training/train_v7.py` (tên cũ nhưng dùng cho v9), `EXT/app/services/prompt.py`.

---

## 4. Dữ liệu và nhãn

### 4.1. Từ 693 xuống 569

210 CV thu thập trước + 483 CV từ bộ `resumes-raw-pdf` (Hugging Face). Loại CV quá số trang, trùng người, ngoài ngành, không đọc được, nhãn lỗi, quá dài. v9 chỉ dùng **CV thật**, không có CV sinh.

### 4.2. Ba tập, ba vai trò

Giống ôn thi: **huấn luyện** là bài tập về nhà, **theo dõi** là đề thi thử để chọn phương án, **đánh giá** là đề thi thật chỉ mở khi chốt xong. Nếu dùng đề thi thật để chọn
phương án thì điểm không còn đáng tin.

**Rò rỉ dữ liệu**: cùng một người có hai bản CV nằm ở cả huấn luyện và đánh giá thì mô hình "đã thấy đề". Vì vậy chia **theo người**, không theo tệp.

### 4.3. Nhãn

| Tập | Ai gán lần đầu | Người đối chiếu |
|---|---|---|
| 479 + 30 | LLM (gpt-6.3-astra, Gemini) theo tài liệu hướng dẫn | **Chưa có**, chỉ kiểm tra tự động |
| 60 | LLM | **Bạn** đối chiếu cả 60 với PDF, sửa 8 CV |

- **Nhãn bạc** = máy gán; **nhãn vàng** = người xác nhận. Học trên nhãn bạc, chấm trên nhãn vàng.
- **Thiên lệch neo**: người rà nhìn thấy nhãn có sẵn nên dễ đồng ý. Cách khắc phục là hai người gán độc lập rồi đo độ đồng thuận (Cohen's kappa). Nhóm chưa làm.
- Ngay trong nhãn 60 CV cũng có 1,4% giá trị không tìm thấy trong văn bản: nhãn không hoàn hảo.

### 4.4. Tập đánh giá dễ hơn tập huấn luyện

Bản quét chiếm 121/479 (25%) ở huấn luyện nhưng chỉ 2/60 (3%) ở đánh giá. Vậy 0,848 là điểm trên **CV tương đối sạch**; với CV quét, điểm có thể thấp hơn và chưa đo.

→ Luyện: **A5**. Nguồn: `docs/ai-log.md` dòng 54–55, `EXT/data/labels_v9/GUIDE.md`, `EXT/data/retrain_v9/summary.json`.

---

## 5. Đánh giá

### 5.1. Precision, Recall, F1

Nhãn: Java, SQL, Git, Docker. Mô hình trả: Java, SQL, Python. Đúng 2.

```
Precision = đúng / số đã trả = 2/3 = 0,67    "trả ra có đáng tin không"
Recall    = đúng / số cần có = 2/4 = 0,50    "có bỏ sót không"
F1        = 2·P·R/(P+R)      = 0,57          thấp nếu một trong hai thấp
```

**Hai tầng gộp.** Trong một trường, cộng dồn số đúng, thừa, thiếu của cả 60 CV rồi tính F1 (kiểu *micro*). Sau đó lấy trung bình cộng 8 trường (kiểu *macro*). Hệ quả: trường ít dữ liệu có
trọng số ngang trường nhiều dữ liệu.

**Thế nào là "đúng"** (`EXT/eval/metrics.py`): tên công ty, trường, dự án khớp mờ ≥ 90/100; chức danh chỉ chấm khi công ty đã khớp; kỹ năng, chứng chỉ, giải thưởng phải trùng sau khi bỏ dấu
và chữ hoa. CV có JSON hỏng tính là dự đoán rỗng, vẫn bị trừ Recall.

### 5.2. Kết quả theo trường (trước hậu kiểm)

| Trường | Nền | Tinh chỉnh | Số mục trong nhãn |
|---|---|---|---|
| Chức danh | 0,924 | 0,985 | ~166 |
| Trường học | 0,769 | 0,934 | 73 |
| Ngoại ngữ | 0,667 | 0,923 | 42 |
| Công ty | 0,745 | 0,916 | 181 |
| Dự án | 0,550 | 0,859 | 77 |
| Kỹ năng | 0,575 | 0,833 | 1.052 |
| Giải thưởng | 0,000 | 0,780 | **18 mục, trong 6 CV** |
| Chứng chỉ | 0,231 | **0,588** | 64 |

### 5.3. Mức tăng đến từ đâu

Tính lại từ dự đoán đã lưu ngày 18/12. **Chưa có trong quyển**; chạy lại bằng `cd ai-service/extraction && .venv/bin/python -m eval.breakdown_v9`.

| Cách nhìn (trước hậu kiểm) | Nền | Tinh chỉnh | Tăng |
|---|---|---|---|
| Cả 60 CV, 8 trường | 0,558 | 0,852 | 0,295 |
| Bỏ trường giải thưởng | 0,637 | 0,863 | 0,226 |
| Chỉ 50 CV mà mô hình nền ra JSON đúng | 0,588 | 0,869 | 0,281 |
| 21 CV tiếng Việt | 0,578 | 0,848 | 0,270 |
| 39 CV tiếng Anh | 0,545 | 0,854 | 0,309 |

Đọc bảng này:

- Mô hình nền hỏng JSON ở 10 CV, nhưng phần tăng **không chủ yếu** đến từ đó: trên 50 CV còn lại vẫn tăng 0,281.
- Trường giải thưởng đẩy con số lên đáng kể dù chỉ có 18 mục; bỏ đi vẫn tăng 0,226.
- Hai ngôn ngữ cho kết quả gần nhau, nhưng nhóm 21 và 39 CV còn nhỏ.

**Email giảm từ 1,000 xuống 0,909** là một CV: chỉ 11/60 CV có email trong nhãn, mô hình tinh chỉnh bỏ sót 1 (trả `null`, không bịa). Chiều ngược lại: mô hình nền điền email cho 5 CV không có email,
bản tinh chỉnh không điền thừa CV nào. Thước đo "độ chính xác" ở đây chỉ xét CV có nhãn nên không thấy điều thứ hai.

### 5.4. Khoảng tin cậy (bootstrap ghép cặp)

Câu hỏi: nếu 60 CV này là 60 CV khác thì kết quả có đổi không? Cách làm: rút ngẫu nhiên **có hoàn lại** 60 CV từ 60 CV, tính chênh lệch hai mô hình trên đúng tập vừa rút, lặp 2.000 lần, lấy phân vị
2,5% và 97,5%. "Ghép cặp" vì cả hai mô hình luôn được chấm trên cùng CV. Khoảng [0,235; 0,324] không chứa 0, nên khó giải thích chênh lệch bằng may rủi do chọn mẫu.

Nó **không** bù được nhãn sai, tập CV thiên lệch, hay khác biệt giữa máy đo và hệ thống thật.

### 5.5. Ba câu hỏi hóc về số liệu

1. ***Bảng 3.5 ghi Qwen3-1.7B đạt 0,684, Bảng 3.6 ghi nền 0,572. Sao cùng mô hình mà khác?*** Khác tập (50 CV và 60 CV) và khác cách chạy (Bảng 3.6 dùng Unsloth 4 bit; Bảng 3.5 đo bản GGUF). Vì vậy
   không so ngang hai bảng. Lần sàng lọc mô hình này cho 50/50 JSON hợp lệ, lần đo 60 CV chỉ 50/60; nhóm không lưu văn bản thô của 10 CV hỏng nên chưa giải thích được nguyên nhân.
2. ***0,848 có phải chất lượng hệ thống đang chạy?*** Không hoàn toàn: đo bằng Unsloth, 2.048 token, không có chống lặp và sinh tiếp; hệ thống chạy GGUF Q4_K_M, 4.096 token. Chưa đo bản GGUF v9.
3. ***Thời gian 6,70 giây/CV là một CV chờ bao lâu?*** Không. Khi đo, mô hình xử lý **lô 4 CV** rồi chia đều thời gian (`train_v7.py`, `evaluate_model`). Đó là thời gian quy đổi; một CV chạy riêng sẽ khác.
   Phân vị 95 cũng chỉ dựa trên 15 lô.

→ Luyện: **A3**, **A4**, **A5**, **A6**.

---

## 6. Hậu kiểm và chuẩn hoá kỹ năng

### 6.1. Hậu kiểm

**Ảo giác** (hallucination): mô hình viết điều trôi chảy nhưng không có trong CV. Cách chống là **bám nguồn** (grounding): mọi giá trị phải tìm lại được trong văn bản CV.

Các bước trong `EXT/app/postprocess/pipeline.py`: chuẩn lược đồ → làm sạch kỹ năng → bám nguồn → sửa mục kinh nghiệm → sửa ngày đảo ngược → dọn rác.

Hàm `find_span` tìm theo thứ tự: trùng nguyên từ → tên dưới 6 ký tự thì dừng → nằm trong từ → **khớp mờ ≥ 85**. Ví dụ đã chạy thử, CV có "FPT Software":

| Mô hình trả | Kết quả |
|---|---|
| `FPT Sofware` (thiếu chữ) | Sửa thành `FPT Software` |
| `Viettel Solutions` | Loại |
| `TMA` | Loại (tên ngắn phải trùng nguyên từ) |

Email, điện thoại và GitHub phải khớp chính xác, không khớp mờ. Chức danh phải nằm gần tên công ty, nếu không thì để trống.

**Hai điều dễ bị bắt bí**

- *Tỷ lệ bịa sau hậu kiểm = 0,000.* Bộ lọc và thước đo dùng cùng `find_span` nên số 0 gần như đương nhiên. Bằng chứng có giá trị là số **trước** hậu kiểm: 0,041 → 0,004.
- *Sao F1 giảm 0,852 → 0,848 sau hậu kiểm?* Chủ yếu ở kỹ năng (0,833 → 0,816). Mất 52 kỹ năng đúng: 42 do luật dọn rác bỏ mục **dài hơn 8 từ hoặc không có chữ cái** (`cleanup.py`, `is_junk_skill`), 10 do bước
  làm sạch. Quy ước gán nhãn lại giữ cả câu như "Có tinh thần trách nhiệm cao trong công việc". Vậy đây là **hai quy ước lệch nhau**, không phải bước bám nguồn xoá nhầm. Cách sửa: thống nhất quy ước.

*Đã có hậu kiểm, sao còn cần tinh chỉnh?* Hậu kiểm chỉ xoá cái sai, không thêm được cái bị sót. Riêng hậu kiểm nâng mô hình nền 0,558 → 0,572; tinh chỉnh nâng lên 0,852.

*Ngưỡng 85 ở đâu ra?* Giá trị chọn sẵn, chưa có thí nghiệm dò ngưỡng.

### 6.2. Chuẩn hoá kỹ năng

Mỗi người viết một kiểu: "ReactJS", "React.js". Muốn lọc và so khớp phải đưa về một tên. `EXT/app/kb/linker.py` thử lần lượt: trùng tên → trùng khoá chuẩn hoá → biến thể (bỏ số phiên bản) → tách cụm → khớp mờ ≥ 90.
Không khớp thì giữ nguyên chữ của ứng viên, không xoá.

Suy ra kỹ năng ngầm: đi theo cạnh `REQUIRES` và `PART_OF` (duyệt BFS). Ví dụ: Spring Boot → Java; React → JavaScript. Kỹ năng suy ra để ở trường **riêng** (`implied_skills`) kèm lý do, không trộn vào kỹ năng ứng viên khai.

*Quyển ghi 1.710 kỹ năng, sao module này chỉ 824?* Hai bộ khác nhau. 1.710 là cơ sở tri thức của module đối sánh (chương 4). Bộ của module trích xuất có 824 kỹ năng, 387 trường, nạp từ CSV trong `EXT/kb/seed`.

→ Luyện: **A4**, **A9**.

---

## 7. Phục vụ mô hình

| Khái niệm | Một câu | Trong đồ án |
|---|---|---|
| Lượng tử hoá | Lưu trọng số bằng ít bit hơn, đổi chút chính xác lấy bộ nhớ và tốc độ | Q4_K_M, ~1,1 GB. Chưa đo mức mất chất lượng |
| GGUF | Một tệp chứa trọng số, bộ tách token và thông tin mô hình | LoRA đã gộp vào, không cần nạp riêng |
| llama.cpp | Chạy mô hình bằng C/C++, được cả CPU lẫn GPU | Gọi qua thư viện Python |
| Cửa sổ ngữ cảnh | Tổng token vào + ra | 12.288, dành 4.096 cho đầu ra; đầu vào quá 8.192 thì 413 |
| Chống lặp | Dừng khi mô hình lặp mãi một giá trị | Chuỗi > 2.000 ký tự, hoặc lặp 3 lần trong một danh sách |
| Sinh tiếp | Đầu ra bị cắt thì giữ phần đúng, cho viết tiếp mục còn thiếu | Tối đa một lần |
| json-repair | Sửa JSON thiếu ngoặc, phẩy | Chỉ dùng khi đọc thẳng thất bại |

**Đồng thời.** Một mô hình, một khoá `threading.Lock`: mỗi lúc một CV, người sau chờ tối đa 30 giây rồi nhận 503. Giống `synchronized` có thời gian chờ. Cách mở rộng: chạy nhiều bản dịch vụ, gom lô, hoặc đưa vào hàng đợi.

→ Luyện: **A6**, **A8**. File: `EXT/app/services/generator.py`, `loop_guard.py`, `continuation.py`.

---

## 8. Backend của module

### 8.1. Ứng viên tải CV (đồng bộ)

`CvServiceImpl.store`: kiểm tra đuôi tệp → đọc chữ và gọi AI → tạo bản ghi CV → lưu tệp lên R2 → lưu JSON và các trường → ghi sự kiện vào outbox. Gọi AI **trước** khi ghi bất cứ gì, nên AI lỗi thì không có CV "nửa vời".

Điểm yếu: cả chuỗi nằm trong một `@Transactional`, nên có thể giữ kết nối DB suốt lúc chờ AI (tối đa 180 giây). Xem **A8**, **B5**.

### 8.2. Nhà tuyển dụng nhập hàng loạt (bất đồng bộ)

```
Tải lên ─► QUEUED ─► EXTRACTING ─► READY
              ▲           │
              └─ thử lại ─┴─► FAILED
```

- Tối đa 50 CV một đợt, 10 trang một CV; trùng tệp trong cùng công ty nhận ra bằng SHA-256.
- Worker quét mỗi 3 giây, nhận việc bằng `UPDATE … SET EXTRACTING WHERE id = ? AND status = QUEUED`. Chỉ một worker cập nhật được dòng đó, nên không làm trùng.
- Gọi AI **ngoài** giao dịch, rồi mở giao dịch ngắn để ghi. Đây là mẫu tốt để so với 8.1.
- Lỗi tạm thời (AI bận, kho tệp lỗi) thử tối đa 3 lần, giãn 30 rồi 60 giây. Lỗi cố định (PDF ảnh, quá dài) không thử lại.
- Worker chết giữa chừng: khoá quá 10 phút được trả về hàng đợi. CV của ứng viên đang chờ được ưu tiên, việc nền nhường tối đa 120 giây.
- Giữ dữ liệu 90 ngày rồi tự dọn.

*Sao không dùng RabbitMQ cho việc này?* Bảng trong DB vừa là hàng đợi vừa là trạng thái để hiển thị tiến độ, và mỗi lúc chỉ xử lý một CV. Khi cần nhiều worker và lưu lượng lớn thì nên xét hàng đợi thật.

### 8.3. Mẫu CV

Hai loại mẫu, cùng ra PDF:

| Loại | Cách làm |
|---|---|
| Mẫu cấu hình | Ghép dữ liệu vào XHTML, Flying Saucer tạo PDF, nhúng phông có tiếng Việt |
| Mẫu Word | Thẻ `{{full_name}}`… thay bằng poi-tl, Gotenberg (LibreOffice) đổi sang PDF |

An toàn khi quản trị viên tải mẫu Word: chỉ `.docx`, tối đa 2 MB, không macro, thẻ lạ bị từ chối. Tài liệu hướng dẫn có dặn không chèn tài nguyên ngoài, nhưng `DocxTemplateValidator` **chưa kiểm tra** điều này. *Xoá mẫu đang dùng?* Không cho; chỉ ẩn, CV cũ vẫn dùng được.

→ Luyện: **B2**, **B5**, **B6**, **B8**. Đọc thêm: [CV_TEMPLATE_DOCX.md](CV_TEMPLATE_DOCX.md), `REC/cvimport/CvImportExtractionWorker.java`.

---

## 9. Tài khoản và đăng nhập

Phân quyền xem nhóm **C** trong defense-notes. Phần này là các luồng còn lại, đều ở `IDN/service/impl/AuthServiceImpl.java`.

| Câu hỏi | Ý chính |
|---|---|
| Mật khẩu lưu thế nào? | Băm **BCrypt**: có muối riêng từng người, cố ý chậm để khó dò. Băm là một chiều, khác mã hoá |
| Chống dò mật khẩu? | Sai 5 lần trong 15 phút thì khoá tạm 15 phút, đếm bằng Redis. Redis lỗi thì bỏ qua bước đếm để vẫn đăng nhập được (fail-open) |
| Có lộ email nào đã đăng ký không? | Đăng nhập sai luôn báo chung một câu và vẫn chạy BCrypt giả để thời gian như nhau; quên mật khẩu cũng trả một câu. **Nhưng** màn đăng ký báo "Email đã được đăng ký", nên vẫn dò được ở đó |
| Link xác thực và đặt lại mật khẩu? | Token ngẫu nhiên dùng một lần; Redis chỉ lưu bản băm SHA-256; hạn 24 giờ và 30 phút; gửi lại cách nhau 60 giây |
| Đăng xuất, khoá tài khoản thì token cũ? | `jti` của token vào `auth:blacklist:{jti}` ở Redis, mọi dịch vụ trả 401. Đăng xuất thu hồi một token, khoá thu hồi tất cả và đẩy SSE để các tab tự đăng xuất |
| Đặt lại mật khẩu thì phiên cũ? | Bị vô hiệu: token phát hành trước mốc `sessionsValidAfter` bị từ chối |
| Đăng nhập Google? | Trình duyệt nhận **ID token** do Google ký; backend kiểm chữ ký (khoá công khai JWKS), `iss`, `aud` = Client ID, hạn, `email_verified`. Kiểm `aud` để token cấp cho ứng dụng khác không dùng được |
| Sao tìm theo `google_sub` trước email? | `sub` là mã cố định của tài khoản Google, email có thể đổi |

**Lỗ hổng cần biết: chiếm trước tài khoản** (account pre-hijacking). Kẻ xấu đăng ký bằng email của nạn nhân, đặt mật khẩu mình biết, chưa xác thực được. Sau đó nạn nhân đăng nhập bằng Google: `googleLogin` tìm thấy tài khoản cùng
email, tự liên kết và đánh dấu email đã xác thực, nhưng **giữ nguyên mật khẩu cũ**. Kẻ xấu từ đó đăng nhập được. Hướng sửa: khi liên kết vào tài khoản **chưa xác thực**, thay mật khẩu bằng giá trị ngẫu nhiên và
vô hiệu phiên cũ. Tìm ra bằng đọc code ngày 18/12, chưa tái hiện và chưa sửa.

→ Luyện: **C1**, **C3**, **C5**, **C6**. Đọc thêm: [GOOGLE_LOGIN.md](GOOGLE_LOGIN.md), [RBAC.md](RBAC.md).

---

## 10. Trước ngày bảo vệ

### 10.1. Điểm yếu nên tự nói ra

Tự nêu trước thì chủ động hơn để bị hỏi ra:

1. 60 CV đánh giá còn ít, thiên về CV sạch, một người đối chiếu.
2. Nhãn huấn luyện do LLM gán, chưa có người rà. Bảng 3.2 chưa ghi rõ điều này.
3. Đo trên Unsloth, chưa đo lại bản GGUF đang chạy.
4. Không OCR; chưa đo lỗi đọc bố cục PDF.
5. Chứng chỉ còn yếu: F1 0,588, bỏ sót 29/64 mục.
6. Grounding chứng minh "có trong CV", không chứng minh "CV nói thật" hay "đặt đúng trường".
7. Chưa dò r, ngưỡng 85, số epoch; mỗi cấu hình huấn luyện một lần.

Khi bí: nói điều đã đo, nơi có bằng chứng, rồi nói rõ phần chưa đo. Không đoán số.

### 10.2. Những điều chỉ bạn trả lời được

- 210 CV thu thập trước lấy từ đâu, có xin phép không, ai được xem?
- Phần nào bạn tự làm, phần nào AI làm, bạn kiểm tra thế nào? (`docs/ai-log.md`)
- Vì sao bạn chọn đề tài này và chọn hướng tinh chỉnh?

### 10.3. Lịch học

| Buổi | Học | Xong khi nói được, không nhìn tài liệu |
|---|---|---|
| 1 | Phần 1, 2 | Vẽ luồng và cách cắt trang hai cột trong 2 phút |
| 2 | Phần 3 | Giải thích LoRA và hai lần 4 bit cho người không học AI |
| 3 | Phần 4, 5.1–5.3 | Tính P, R, F1 trên giấy; nói mức tăng đến từ đâu |
| 4 | Phần 5.4, 5.5, 6 | Vì sao 0,000 không phải bằng chứng mạnh |
| 5 | Phần 7, 8 | So luồng tải đồng bộ với nhập hàng loạt |
| 6 | Phần 9, nhóm C | Một yêu cầu đi qua 4 cửa phân quyền |
| 7 | Phần 10, luyện toàn bộ | Trả lời A1–A9 mỗi câu dưới 90 giây |

Chỉ còn ít thời gian thì học: phần 1, 4, 5, 6.1 và 10.1.

### 10.4. Nguồn đọc thêm

- Transformer bằng hình: https://jalammar.github.io/illustrated-transformer/
- LoRA: https://arxiv.org/abs/2106.09685 · QLoRA: https://arxiv.org/abs/2305.14314 · Qwen3: https://arxiv.org/abs/2505.09388
- Ảo giác: https://arxiv.org/abs/2202.03629
- Precision, Recall, F1: https://scikit-learn.org/stable/modules/model_evaluation.html
- llama.cpp: https://github.com/ggml-org/llama.cpp · PDFBox: https://pdfbox.apache.org/
