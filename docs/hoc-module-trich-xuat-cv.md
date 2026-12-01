# Kế hoạch học module AI trích xuất thông tin CV (phần của Hocnv)

Mục tiêu: giải thích được mọi số liệu và mọi lựa chọn trong mục 3.3 và 3.6.3a của quyển, và chỉ ra được chỗ tương ứng trong mã khi hội đồng hỏi.

Mỗi phần gồm: kiến thức cần nắm (giải thích ngắn), cách nó áp dụng trong đồ án, file cần đọc, câu hay bị hỏi và nguồn để học sâu hơn. Thứ tự các phần theo mức hội đồng dễ hỏi. Tổng khoảng 10–12 buổi, mỗi buổi 2–3 giờ.

Lưu ý:

- Các file trong `ai-service/extraction/data/` không có trên Git (bị `.gitignore`), chỉ có trên máy của Hocnv.
- Các liên kết đã được kiểm tra mở được ngày 01/12/2026. Nguồn bài báo là bản arXiv; khi trích trong quyển, dùng thông tin hội nghị đã có trong danh mục tài liệu tham khảo.

---

## Phần 1. Toàn bộ luồng xử lý (1 buổi, học đầu tiên)

### Kiến thức

Hệ thống biến một tệp CV tự do thành hồ sơ có cấu trúc (JSON) qua sáu bước:

1. **Trích văn bản** (backend Java): đọc PDF hoặc DOCX thành chuỗi ký tự.
2. **Dựng lời nhắc** (prompt): ghép hướng dẫn, lược đồ JSON và văn bản CV theo định dạng hội thoại của Qwen3.
3. **Sinh JSON** bằng Qwen3-1.7B đã tinh chỉnh, chạy bằng llama.cpp với giải mã tham lam.
4. **Sửa và kiểm JSON**: sửa lỗi cú pháp, chặn vòng lặp, sinh tiếp khi bị cắt.
5. **Hậu kiểm** (post-processing): đối chiếu từng giá trị với văn bản gốc, loại giá trị bịa.
6. **Làm giàu tri thức**: chuẩn hoá kỹ năng về mã trong bộ tri thức, suy ra kỹ năng ngầm định.

Kết quả hiện lên form để ứng viên sửa và xác nhận. Người vẫn là bước kiểm cuối cùng, nên mô hình không cần đúng tuyệt đối.

### File cần đọc

- `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java`
- `backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/PdfTextExtractor.java`
- `ai-service/extraction/app/api/routes.py`
- `ai-service/extraction/app/services/generator.py`
- `ai-service/extraction/app/postprocess/pipeline.py`

### Tự kiểm

Vẽ lại luồng trên giấy; với mỗi bước, kể được đầu vào, đầu ra và mã lỗi trả về:

- 400: tệp hỏng hoặc sai định dạng.
- 422: không có lớp chữ.
- 502: dịch vụ AI trả dữ liệu sai.
- 503: dịch vụ AI không phản hồi.

---

## Phần 2. Trích văn bản từ PDF (1 buổi)

### Kiến thức

- **PDF không lưu "dòng chữ"** mà lưu từng đoạn ký tự kèm toạ độ trên trang. Muốn có văn bản thì phải ghép các đoạn theo vị trí. Với CV hai cột, ghép theo hàng ngang sẽ làm dòng của cột trái xen với cột phải.
- **Trích theo bố cục**: nhóm ký tự thành khối theo khoảng cách rồi đọc theo từng cột. Đồ án gọi kiểu văn bản này là `text_xy`; mô hình v4 được huấn luyện trên đúng kiểu này nên lúc phục vụ phải dùng cùng bộ trích.
- **PDF có lớp chữ và PDF ảnh (scan)**: PDF ảnh không có ký tự, phải nhận dạng quang học (OCR). Hệ thống **không có OCR**: dưới 50 ký tự thì trả 422 kèm thông báo cần OCR. Bộ dữ liệu `dataset/all_pdf` thì đã được OCR bằng tesseract từ trước khi đánh giá.
- Giới hạn khác: tối đa 10 trang.

### File cần đọc

- `backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/PdfTextExtractor.java` (các hằng `MAX_PAGES`, `MIN_TEXT_CHARS`)
- Thư mục `backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/` (`TextBlock.java`, `TextNormalizer.java`)

### Câu hay hỏi

- CV scan thì sao? (Báo lỗi 422; hướng phát triển là thêm OCR.)
- CV hai cột xử lý thế nào?
- Lỗi trích văn bản có tính vào điểm F1 không? (Không: phép đo bắt đầu từ văn bản đã trích, nên không đánh giá bước này.)

### Nguồn

- Apache PDFBox: https://pdfbox.apache.org/
- PyMuPDF, tài liệu có phần giải thích cấu trúc văn bản trong PDF (khối, dòng, span): https://pymupdf.readthedocs.io/en/latest/
- Tesseract OCR: https://github.com/tesseract-ocr/tesseract

---

## Phần 3. Mô hình ngôn ngữ và tinh chỉnh (2–3 buổi, quan trọng nhất)

### 3.1. Transformer và mô hình chỉ có bộ giải mã

- Văn bản được tách thành **token** (mảnh từ). Mỗi token thành một vector, đi qua nhiều lớp Transformer.
- **Tự chú ý (self-attention)**: mỗi token tính mức liên quan với các token khác rồi lấy tổng có trọng số:
  Attention(Q, K, V) = softmax(QKᵀ / √dₖ) · V.
- **Mô hình chỉ có bộ giải mã** (decoder-only, như Qwen3, GPT): mỗi token chỉ nhìn các token trước nó (chú ý nhân quả), và mô hình học dự đoán token tiếp theo. Sinh văn bản là lặp: dự đoán một token, nối vào, dự đoán tiếp.
- Qwen3-1.7B trong đồ án: 28 lớp, kích thước ẩn 2048, 16 đầu truy vấn và 8 đầu khoá/giá trị (chú ý nhóm truy vấn, GQA, giúp giảm bộ nhớ đệm KV), lớp truyền thẳng 6144. Số liệu lấy từ phần thông tin của tệp GGUF.

### 3.2. Giải mã tham lam

- Ở mỗi bước, mô hình cho xác suất của mọi token. **Tham lam** (temperature = 0) luôn chọn token có xác suất cao nhất, nên cùng đầu vào luôn ra cùng đầu ra.
- Đồ án chọn tham lam vì trích xuất cần ổn định: cùng một CV phải ra cùng hồ sơ. Lấy mẫu ngẫu nhiên hợp với viết sáng tạo hơn.

### 3.3. LoRA

- Tinh chỉnh toàn bộ 1,7 tỉ tham số cần nhiều bộ nhớ (trọng số, gradient, trạng thái bộ tối ưu).
- **LoRA** giữ nguyên ma trận gốc W₀ và chỉ học một số gia hạng thấp:
  W = W₀ + (α / r) · B · A, với B có kích thước d × r, A có kích thước r × k, r rất nhỏ.
- B khởi tạo bằng 0 nên lúc đầu mô hình y hệt mô hình gốc. Sau huấn luyện, BA được cộng thẳng vào W₀ nên khi chạy không chậm thêm.
- **Trong đồ án**: r = 16, α = 32 (tỉ lệ α/r = 2), dropout 0, áp cho cả 7 phép chiếu mỗi lớp (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`).
- **Tự tính số tham số học**, với mỗi phép chiếu d → k là r·(d + k):
  - q, o: 16·(2048 + 2048) = 65.536 mỗi cái
  - k, v: 16·(2048 + 1024) = 49.152 mỗi cái
  - gate, up, down: 16·(2048 + 6144) = 131.072 mỗi cái
  - Một lớp: 622.592; 28 lớp: **khoảng 17,4 triệu**, tức khoảng 1% của 1,7 tỉ.
  - Kiểm chéo: tệp `adapter_model.safetensors` nặng 69,8 MB ≈ 17,4 triệu × 4 byte (lưu 32 bit).

### 3.4. QLoRA

- **QLoRA** lượng tử hoá trọng số gốc xuống 4 bit (kiểu NF4) khi huấn luyện; chỉ các ma trận LoRA học ở độ chính xác cao. Nhờ đó tinh chỉnh được trên một GPU vài GB bộ nhớ.
- **Trong đồ án**: Unsloth nạp nền `unsloth/Qwen3-1.7B-unsloth-bnb-4bit` (`load_in_4bit=True`).

### 3.5. Huấn luyện có giám sát cho trích xuất

- Mỗi mẫu là một cặp (lời nhắc gồm hướng dẫn, lược đồ và văn bản CV; JSON đích).
- **Chỉ tính mất mát trên phần đáp án**: mô hình không bị phạt vì "đoán" lại lời nhắc, chỉ học sinh đúng JSON. Notebook dùng `train_on_responses_only` của Unsloth.
- Lời nhắc khi huấn luyện và khi phục vụ phải giống hệt nhau (`prompt_v3.py` là nguồn duy nhất). Đổi lời nhắc là phải huấn luyện lại.

### 3.6. Siêu tham số và quá khớp

- **Trong đồ án** (bản v4): 895 mẫu; lô 2, cộng dồn gradient 4, nên lô hiệu dụng 8; 2 epoch = 224 bước; tốc độ học 2·10⁻⁴, lịch cosine, khởi động 5%; AdamW 8 bit; độ dài tối đa 4.096 token (mẫu dài nhất 3.882 token nên không mẫu nào bị cắt).
- **Quá khớp**: mất mát huấn luyện tiếp tục giảm nhưng mất mát trên dữ liệu theo dõi tăng lên. Với v4, mất mát trên 60 mẫu theo dõi giảm đều từ 0,0195 (bước 25) xuống 0,0051 (bước 224), chưa thấy dấu hiệu quá khớp, và checkpoint tốt nhất là bước cuối.
- Không nhầm với bản v6.1: ghi chú "lần thử 3 epoch có mất mát thấp nhất ở bước 50 rồi tăng" là của v6.1, không phải v4.

### File cần đọc

- `ai-service/extraction/checkpoint-v4/adapter_config.json`
- `ai-service/extraction/app/services/prompt_v3.py`
- `ai-service/extraction/data/finetune_output_v4/train_log.json`
- `ai-service/extraction/training/retrain_qwen3_v2.ipynb` (bản dùng cho v4: `git show 8f067d0:ai-service/training/retrain_qwen3_v2.ipynb`)

### Câu hay hỏi

- Vì sao tinh chỉnh thay vì chỉ viết lời nhắc tốt cho mô hình gốc? (Kết quả so sánh ở Phần 7.)
- Vì sao chọn 1,7B mà không lớn hơn? (Chạy được trên GPU phổ thông, file lượng tử khoảng 1,1 GB; chưa đo mô hình lớn hơn.)
- Vì sao r = 16, α = 32? (Mức hay dùng; đồ án chưa thử các giá trị khác, nên nói thật là chưa khảo sát.)
- Chỉ 31 CV thật thì có đủ không?
- Dữ liệu sinh có làm mô hình học sai phân bố không?

### Nguồn

- Bài gốc Transformer: Vaswani và cộng sự, "Attention Is All You Need", https://arxiv.org/abs/1706.03762
- Giải thích bằng hình, dễ hiểu: Jay Alammar, "The Illustrated Transformer", https://jalammar.github.io/illustrated-transformer/
- Video tự dựng GPT từ đầu: Andrej Karpathy, "Let's build GPT: from scratch, in code, spelled out", https://www.youtube.com/watch?v=kCc8FmEb1nY
- Nền tảng mạng nơ-ron và Transformer bằng hình động: 3Blue1Brown, https://www.3blue1brown.com/topics/neural-networks
- Khoá học miễn phí về LLM của Hugging Face: https://huggingface.co/learn/llm-course
- Các cách giải mã (tham lam, beam, lấy mẫu): https://huggingface.co/blog/how-to-generate
- Định dạng hội thoại (chat template): https://huggingface.co/docs/transformers/main/en/chat_templating
- Báo cáo kỹ thuật Qwen3: https://arxiv.org/abs/2505.09388 ; thẻ mô hình: https://huggingface.co/Qwen/Qwen3-1.7B
- LoRA: Hu và cộng sự, https://arxiv.org/abs/2106.09685 ; giải thích trong thư viện PEFT: https://huggingface.co/docs/peft/main/en/conceptual_guides/lora
- QLoRA: Dettmers và cộng sự, https://arxiv.org/abs/2305.14314 ; bài blog giải thích 4 bit: https://huggingface.co/blog/4bit-transformers-bitsandbytes
- Huấn luyện có giám sát với TRL: https://huggingface.co/docs/trl/sft_trainer
- Unsloth: https://docs.unsloth.ai/

---

## Phần 4. Dữ liệu huấn luyện (1–2 buổi)

### Kiến thức

- **Thành phần 895 mẫu của v4**:
  - 552 CV sinh theo 14 bố cục: hồ sơ hư cấu được in ra PDF theo nhiều mẫu rồi trích lại bằng bộ trích theo bố cục, để mô hình quen với văn bản thật sẽ gặp khi phục vụ.
  - 250 CV tổng hợp.
  - 31 CV thật.
  - 62 bản hoán đổi thông tin cá nhân từ CV thật.
- **Nhãn silver**: nhãn do LLM sinh rồi làm sạch, không phải người gán từng trường. Chỉ số `gold_ungrounded_rate` đo tỉ lệ giá trị trong nhãn không tìm thấy trong văn bản CV, tức là độ nhiễu của chính nhãn.
- **Hoán đổi thực thể**: thay họ tên, email, số điện thoại… bằng giá trị giả ở cả văn bản lẫn nhãn. Mục đích là mô hình phải đọc từ văn bản chứ không học thuộc tên riêng, và giảm lộ dữ liệu thật.
- **Nguồn và quyền riêng tư**: CV thật lấy từ group Facebook và nguồn PTIT. Cần chuẩn bị trả lời: có xin phép không, đã ẩn danh những gì, ai được xem dữ liệu.

### File cần đọc

- `ai-service/extraction/training/build_dataset_v4.py`
- `ai-service/extraction/data/retrain_v4/summary.json`
- `dataset/MERGE_NOTES.md` (nguồn gốc bộ 210 CV)

### Câu hay hỏi

- Vì sao phải sinh dữ liệu thay vì chỉ dùng CV thật?
- Nhãn silver sai thì mô hình học sai, kiểm soát thế nào?
- Có xin phép chủ CV không?

### Nguồn

- Về ảo giác và nhãn không có căn cứ: Ji và cộng sự, "Survey of Hallucination in Natural Language Generation", https://arxiv.org/abs/2202.03629

---

## Phần 5. Phục vụ mô hình (1 buổi)

### Kiến thức

- **Lượng tử hoá**: lưu trọng số bằng ít bit hơn. Với lượng tử hoá theo khối, mỗi khối trọng số dùng chung một hệ số tỉ lệ, mỗi trọng số chỉ còn vài bit.
  - Q4_K_M của llama.cpp: phần lớn tensor 4 bit, một số tensor nhạy cảm 6 bit.
  - Với mô hình này, lệnh lượng tử hoá báo khoảng **5,12 bit mỗi trọng số**, tệp từ 3.282 MiB (16 bit) còn 1.050 MiB.
- **GGUF**: định dạng tệp của llama.cpp, chứa cả trọng số lẫn thông tin mô hình và bộ tách token.
- **llama.cpp**: thư viện chạy mô hình bằng C/C++, chạy được trên CPU hoặc đưa toàn bộ lớp lên GPU.
- **FlashAttention**: tính attention theo từng ô trong bộ nhớ nhanh của GPU, cho kết quả giống hệt nhưng nhanh và ít bộ nhớ hơn.
- **Prompt-lookup decoding** (một dạng giải mã suy đoán): đoán trước vài token bằng cách tìm chuỗi vừa sinh trong chính lời nhắc rồi chép phần theo sau; mô hình kiểm cả cụm trong một lượt. Vì giải mã tham lam, đầu ra không đổi, chỉ nhanh hơn. Rất hợp với trích xuất vì phần lớn đầu ra là chép từ CV.
- **Bộ chặn vòng lặp** (`loop_guard.py`): mô hình nhỏ đôi khi lặp mãi một giá trị. Bộ chặn dừng sinh khi một chuỗi quá dài (mặc định 2.000 ký tự) hoặc cùng một chuỗi xuất hiện quá số lần cho phép trong một danh sách.
- **Sinh tiếp** (`continuation.py`): khi bị cắt, giữ phần JSON đã hoàn chỉnh và cho mô hình viết tiếp phần còn lại.
- **json-repair**: sửa lỗi cú pháp JSON (thiếu dấu ngoặc, dấu phẩy…) trước khi đọc.

### File cần đọc

- `ai-service/extraction/app/services/model_loader.py`
- `ai-service/extraction/app/services/loop_guard.py`
- `ai-service/extraction/app/services/continuation.py`
- `ai-service/extraction/app/utils/json_parse.py`
- `ai-service/extraction/app/core/config.py` (các biến `LLAMA_FLASH_ATTN`, `PROMPT_LOOKUP_TOKENS`, `MAX_NEW_TOKENS`)

### Câu hay hỏi

- Lượng tử hoá có làm giảm chất lượng không, đã đo chưa? (Chưa so riêng bản 16 bit với bản Q4.)
- Vì sao v4 bị cắt hoặc lặp 16/174 CV, nhiều hơn mô hình gốc (5/174)?
- Chạy trên CPU thì mất bao lâu?

### Nguồn

- llama.cpp: https://github.com/ggml-org/llama.cpp
- Bảng các kiểu lượng tử hoá: https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md
- Đặc tả GGUF: https://github.com/ggml-org/ggml/blob/master/docs/gguf.md
- FlashAttention: Dao và cộng sự, https://arxiv.org/abs/2205.14135
- Giải mã suy đoán: Leviathan và cộng sự, https://arxiv.org/abs/2211.17192
- Prompt lookup decoding: https://github.com/apoorvumang/prompt-lookup-decoding
- json-repair: https://github.com/mangiucugna/json_repair

---

## Phần 6. Hậu kiểm và tri thức (1 buổi)

### Kiến thức

- **Ảo giác (hallucination)**: mô hình sinh thông tin trôi chảy nhưng không có trong đầu vào, ví dụ bịa tên công ty hay email.
- **Bám nguồn (grounding)**: với mỗi giá trị mô hình sinh, tìm nó trong văn bản CV.
  - Khớp gần đúng với điểm tương đồng ≥ 85 (thang 0–100, thư viện RapidFuzz) thì thay bằng nguyên văn trong CV.
  - Không tìm thấy căn cứ thì loại bỏ.
  - Email, số điện thoại không có trong CV thì bỏ.
  - Loại mục "kinh nghiệm" thực chất là học tập.
- **Độ tương đồng chuỗi**: dựa trên khoảng cách chỉnh sửa Levenshtein (số phép chèn, xoá, thay tối thiểu), quy về thang 100.
- **Bộ tri thức kỹ năng của mô-đun trích xuất**: 824 kỹ năng, 387 trường. Dùng để chuẩn hoá cách viết khác nhau ("ReactJS", "React.js" → cùng một mã) và suy ra kỹ năng ngầm định (biết Spring Boot thì biết Java). Bộ này khác đồ thị tri thức của mô-đun đối sánh.

### File cần đọc

- `ai-service/extraction/app/postprocess/grounding.py`
- `ai-service/extraction/app/postprocess/text_match.py`
- `ai-service/extraction/app/kb/linker.py`
- `ai-service/extraction/app/kg/enrich.py`
- `ai-service/extraction/kb/seed/SOURCES.md` (nguồn của bộ tri thức)

### Câu hay hỏi

- Hậu kiểm đã đưa tỉ lệ bịa về gần 0, vậy tinh chỉnh còn cần không? (Có: tinh chỉnh tăng F1, xem Phần 7; hậu kiểm chỉ loại giá trị sai, không thêm được giá trị bị bỏ sót.)
- Ngưỡng 85 lấy từ đâu? (Giá trị đặt sẵn; nói thật nếu chưa có thí nghiệm chọn ngưỡng.)
- Hậu kiểm có loại nhầm giá trị đúng không? (Có thể, khi văn bản trích bị lỗi chính tả hoặc OCR sai. Chưa đo riêng; so biến thể A với B của từng trường cho thấy hậu kiểm làm tăng hay giảm F1 ở đâu.)

### Nguồn

- RapidFuzz (các hàm `ratio`, `partial_ratio`, `token_set_ratio`): https://rapidfuzz.github.io/RapidFuzz/
- Khảo sát về ảo giác: https://arxiv.org/abs/2202.03629

---

## Phần 7. Đánh giá (2 buổi, nơi bị hỏi nhiều nhất)

### Kiến thức

- **Precision, Recall, F1** cho trường dạng danh sách (kỹ năng, chứng chỉ…):
  - P = số giá trị đúng / số giá trị mô hình đưa ra.
  - R = số giá trị đúng / số giá trị trong nhãn.
  - F1 = 2PR / (P + R).
- **F1 micro**: cộng dồn số đúng, sai, thiếu của mọi CV rồi mới tính F1 một lần. Khác với lấy trung bình F1 của từng CV (macro theo CV).
- **Ghép cặp giá trị**: hai giá trị coi là khớp khi `token_set_ratio` ≥ 90 sau chuẩn hoá, ghép tham lam một đối một.
- **"F1 trung bình" trong quyển**: trung bình cộng F1 của 8 trường danh sách.
- **Độ chính xác (accuracy)** cho trường đơn (họ tên, email, điện thoại, GitHub): tỉ lệ CV có giá trị đúng, chỉ tính trên CV mà nhãn có trường đó.
- **Tỉ lệ bịa**: số giá trị đầu ra không tìm thấy trong CV / tổng số giá trị đầu ra. Đầu ra rỗng hay hỏng thì không có giá trị nào để bịa, nên phải đọc cùng tỉ lệ JSON hợp lệ và F1.
- **Rò rỉ dữ liệu**: dữ liệu kiểm tra trùng dữ liệu huấn luyện làm điểm cao giả tạo. Đồ án loại 30 CV đã huấn luyện và 3 CV trùng người hoặc gần trùng văn bản. Bộ "50 CV thật" cũ không dùng được vì 14 CV nằm trong dữ liệu huấn luyện của v4.
- **Thiết kế so sánh công bằng**: chỉ đổi một yếu tố. Hai mô hình dùng cùng văn bản, cùng lời nhắc, cùng lượng tử hoá, cùng bộ đọc JSON. 114 tensor không thuộc LoRA giống nhau từng byte, nên khác biệt chỉ do tinh chỉnh.
- **Bootstrap ghép cặp**: rút ngẫu nhiên có hoàn lại 174 CV, tính chênh lệch giữa hai mô hình trên cùng tập vừa rút, lặp 2.000 lần, lấy phân vị 2,5% và 97,5% làm khoảng tin cậy 95%. "Ghép cặp" nghĩa là cùng một tập CV cho cả hai mô hình, để loại khác biệt do CV dễ hay khó. Khoảng tin cậy chứa 0 thì chưa kết luận được có khác biệt.
- **Biến thể A và B**: A là đầu ra trực tiếp của mô hình, đo tác dụng của tinh chỉnh; B là sau hậu kiểm, đo hệ thống như khi chạy thật.

### Kết quả phải thuộc

| Tập | Biến thể | F1 trung bình gốc → v4 | Khoảng tin cậy 95% của chênh lệch |
|---|---|---|---|
| 174 CV chưa thấy | A | 0,544 → 0,654 | [0,085; 0,135] |
| 174 CV chưa thấy | B | 0,624 → 0,668 | [0,016; 0,072] |
| 34 CV đối chứng | A | 0,642 → 0,767 | [0,047; 0,216] |
| 34 CV đối chứng | B | 0,716 → 0,782 | [−0,017; 0,160], chưa kết luận được |

Thêm:

- Tỉ lệ bịa trước hậu kiểm (174 CV): 15,9% → 8,0%.
- Thời gian trung bình mỗi CV trên RTX 3090: 4,61 s → 3,53 s; số token đầu ra trung bình 1.009 → 811.
- Số CV bị cắt hoặc lặp (174 CV): 5 → 16.

### Giới hạn phải tự nói ra

- 140 trong 174 nhãn do công cụ gán.
- Không đánh giá OCR và bước trích văn bản.
- F1 chứng chỉ thấp và chưa cải thiện.
- v4 bị cắt hoặc lặp nhiều hơn.
- Mỗi mô hình chỉ chạy một lần, trên một máy.
- Mô hình gốc chạy không có ví dụ mẫu.

### File cần đọc

- `ai-service/extraction/eval/metrics.py`
- `ai-service/extraction/eval/allpdf_dataset.py`
- `ai-service/extraction/eval/build_base_gguf.py`
- `ai-service/extraction/eval/compare_models.py`
- `evidence/ft-compare/report.md`

### Nguồn

- Precision, Recall, F1: https://scikit-learn.org/stable/modules/model_evaluation.html
- Bootstrap: https://en.wikipedia.org/wiki/Bootstrapping_(statistics)

---

## 15 câu phản biện để tự luyện

1. Vì sao chọn sinh JSON bằng LLM thay vì gán nhãn chuỗi (NER, CRF, BERT)?
2. Tinh chỉnh cải thiện bao nhiêu so với mô hình gốc, đo trên dữ liệu nào?
3. Làm sao chắc dữ liệu kiểm tra không trùng dữ liệu huấn luyện?
4. 140 nhãn do bot gán: bot nào, có thiên vị một mô hình không?
5. Sau hậu kiểm hai mô hình gần nhau, vậy tinh chỉnh có đáng công không?
6. Vì sao F1 chứng chỉ thấp? Lấy một CV làm ví dụ.
7. Mô hình gốc chạy không có ví dụ mẫu; so sánh như vậy có công bằng không?
8. Q4_K_M làm giảm chất lượng bao nhiêu?
9. Tỉ lệ bịa được tính thế nào? Đầu ra rỗng có được tính là "không bịa" không?
10. Hai cột, bảng, CV tiếng Anh: chỗ nào hệ thống làm sai?
11. Dữ liệu CV thật lấy từ đâu? Có xin phép không? Ẩn danh thế nào?
12. Chạy trên CPU thì mất bao lâu? Vì sao cần GPU?
13. Vì sao v4 bị cắt hoặc lặp nhiều hơn mô hình gốc?
14. Nếu có thêm một tháng, sửa gì trước, và vì sao?
15. Phần nào nhóm tự làm, phần nào dùng thư viện hoặc AI hỗ trợ?

Câu 4, 11 và 15 phụ thuộc thông tin chỉ nhóm biết; câu 4 còn là một chỗ `[MISSING]` trong quyển. Nên chốt câu trả lời thật sớm, trước khi luyện các câu khác.

Khi trả lời, nói điều bằng chứng hỗ trợ và chỉ ra nơi có bằng chứng (bảng, file, commit). Chỗ nào chưa đo thì nói là chưa đo, không đoán số.

---

## Lịch gợi ý

| Buổi | Nội dung |
|---|---|
| 1 | Phần 1 |
| 2 | Phần 2 |
| 3–5 | Phần 3 |
| 6–7 | Phần 4 |
| 8 | Phần 5 |
| 9 | Phần 6 |
| 10–11 | Phần 7 |
| 12 | Luyện 15 câu hỏi |

## Cách luyện

Mở một phiên Claude Code mới và gõ "luyện bảo vệ phần trích xuất CV, mục 3.3 và 3.6". Skill `bachelor-thesis-review` sẽ đóng vai hội đồng và đối chiếu câu trả lời với bằng chứng. Dùng phiên mới để nó không nhớ sẵn đáp án từ phiên đã soạn quyển.
