"""Chương 3: Cơ sở lý thuyết và thiết kế các mô-đun AI (bám bố cục chương 3 của template.pdf).

Số liệu lấy từ báo cáo đánh giá và cấu hình trong repo:
- evidence/ft-compare/results.json (mô hình gốc và v4 trên all_pdf); data/retrain_v4/summary.json,
  data/finetune_output_v4/train_log.json, checkpoint-v4/adapter_config.json (r = 16, alpha = 32)
- ai-service/matching/service/config/{retrieve,rr,bertscore,prep,explain}.yaml (retrieve-1.1, rr-1.3);
  research/reports/golden_full.md, bench_gpu.md
- ai-service/matching/kb-builder/README.md, docs/trang-thai-kb.md, out/snapshot/kb-2026-11-24/manifest.json
- ai-service/interview/service/README.md, src/features.py, src/coverage.py (MAE Ridge vs F1×10, 52 mẫu)
Số thứ tự tài liệu tham khảo [n] theo REFERENCES trong content_ch4.py.
"""
from __future__ import annotations

from .model import DIAG, Chapter, Section, P, UL, OL, Table, Figure, Eq, diag


def diag_opt(rel: str):
    """Hình đã có spec nhưng có thể chưa render: chưa có PNG thì để ô trống và ghi vào miss_diagrams.md."""
    p = DIAG / rel
    return p if p.exists() else None

INTRO = [
    Chapter("Cơ sở lý thuyết và thiết kế các mô-đun học sâu"),
    Section("Giới thiệu"),
    P("HireLens dùng học sâu cho ba bài toán: (1) **trích xuất thông tin CV** – biến văn bản CV tự do thành hồ sơ có cấu "
      "trúc; (2) **đối sánh CV – việc làm** – xếp hạng CV theo mức phù hợp với một tin tuyển dụng (Job Description – JD) và ngược lại; (3) **chấm "
      "câu trả lời phỏng vấn** – cho điểm câu trả lời tự luận ngắn theo barem. Mỗi bài toán là một dịch vụ Python (FastAPI) "
      "độc lập, chạy mô hình trên máy chủ do nhóm quản lý (GPU hoặc CPU), không gọi API mô hình thương mại khi xử lý CV, đối sánh và chấm điểm. Có hai "
      "chỗ dùng dịch vụ ngoài: âm thanh trả lời phỏng vấn (khi ứng viên bật micro) được trình duyệt gửi tới Deepgram để chuyển thành văn bản; và khi "
      "dựng đồ thị tri thức ngoại tuyến, một mô hình ngôn ngữ qua dịch vụ Groq được dùng để phân loại tên kỹ năng, không dùng dữ liệu ứng viên."),
    P("Chương này trình bày cơ sở lý thuyết dùng chung (mục 3.2), sau đó là thiết kế và cài đặt từng mô-đun (mục 3.3–3.5), "
      "đánh giá (mục 3.6) và kết luận (mục 3.7)."),
    Figure("AI-1", "Tổng quan ba mô-đun AI và cách tích hợp với backend", diag("14_AI/AI-1.png")),
]

# =====================================================================================================================
THEORY = [
    Section("Cơ sở lý thuyết"),

    # ------------------------------------------------------------------ 3.2.1
    Section("Tổng quan các bài toán", level=2),
    P("**Trích xuất thông tin** (information extraction) là tìm và gán nhãn các thực thể, quan hệ trong văn bản. Cách truyền "
      "thống coi đây là bài toán gán nhãn chuỗi (ví dụ BIO với CRF hoặc BERT) cho từng loại thực thể. Với CV, cấu trúc đầu ra "
      "lồng nhau (một kinh nghiệm gồm công ty, chức danh, thời gian, mô tả) nên nhóm chọn cách **sinh có cấu trúc**: mô hình "
      "ngôn ngữ đọc toàn bộ CV và sinh trực tiếp một đối tượng JSON theo lược đồ cố định."),
    P("**Đối sánh CV – việc làm** thuộc nhóm hệ gợi ý **dựa trên nội dung** (content-based): điểm phù hợp tính từ nội dung "
      "CV và JD, không cần lịch sử tương tác như lọc cộng tác (collaborative filtering). Cách này tránh vấn đề khởi động "
      "lạnh với ứng viên và JD mới, và cho phép giải thích kết quả bằng chính nội dung (kỹ năng khớp, câu khớp)."),
    P("**Chấm câu trả lời ngắn tự động** (automatic short answer grading) so sánh câu trả lời với đáp án tham khảo và "
      "barem rồi dự đoán điểm của người chấm [25]. Đây là bài toán hồi quy có giám sát trên các đặc trưng độ tương đồng."),

    # ------------------------------------------------------------------ 3.2.2
    Section("Kiến trúc Transformer và cơ chế tự chú ý", level=2),
    P("Cả ba mô-đun đều dựa trên **Transformer** [1]. Văn bản được tách thành token (đơn vị từ con), mỗi token ánh xạ thành "
      "vector nhúng cộng thông tin vị trí, rồi đi qua nhiều lớp gồm khối tự chú ý nhiều đầu và mạng truyền thẳng, có kết nối "
      "tắt và chuẩn hoá lớp."),
    P("**Tự chú ý** (self-attention) cho mỗi token “nhìn” mọi token khác và lấy tổng có trọng số theo mức liên quan. Với ma "
      "trận truy vấn Q, khoá K, giá trị V (chiếu tuyến tính từ đầu vào) và số chiều khoá dₖ:"),
    Eq(r"\mathrm{Attention}(Q,K,V)=\mathrm{softmax}\!\left(\frac{QK^{\top}}{\sqrt{d_k}}\right)V",
       "Attention(Q, K, V) = softmax(Q·Kᵀ / √dₖ) · V"),
    P("Chia cho √dₖ giữ phương sai tích vô hướng ổn định để softmax không bão hoà. **Chú ý nhiều đầu** chạy h phép chú ý "
      "song song trên các phép chiếu khác nhau rồi ghép lại, cho phép mỗi đầu học một kiểu quan hệ (cú pháp, đồng tham chiếu…). "
      "Chi phí tính toán và bộ nhớ của chú ý tăng theo bình phương độ dài chuỗi n, đây là lý do cần các kỹ thuật tối ưu ở mục 3.2.5."),
    P("Có hai họ mô hình chính: **bộ mã hoá** (encoder, như BERT [7], XLM-RoBERTa [18]) dùng chú ý hai chiều, học bằng tác vụ "
      "che từ, phù hợp để biểu diễn văn bản; **bộ giải mã** (decoder-only, như Qwen3 [3]) dùng chú ý nhân quả (token chỉ nhìn "
      "các token trước), học dự đoán token tiếp theo, phù hợp để sinh văn bản. HireLens dùng bộ giải mã cho trích xuất và bộ mã "
      "hoá cho đối sánh, chấm phỏng vấn."),

    # ------------------------------------------------------------------ 3.2.3
    Section("Mô hình ngôn ngữ lớn và sinh có cấu trúc", level=2),
    P("Mô hình ngôn ngữ dạng giải mã mô hình hoá xác suất chuỗi đầu ra y theo ngữ cảnh x (lời nhắc gồm chỉ dẫn và văn bản CV) "
      "bằng tích các xác suất có điều kiện:"),
    Eq(r"P(y\mid x)=\prod_{t=1}^{T} P\left(y_t \mid y_{<t},\,x\right)",
       "P(y | x) = ∏ₜ P(yₜ | y₍<t₎, x)"),
    P("Khi suy luận, mô hình sinh lần lượt từng token. **Giải mã tham lam** (greedy, temperature = 0) chọn token có xác suất "
      "cao nhất ở mỗi bước, cho kết quả tất định – điều cần thiết khi cùng một CV phải luôn cho cùng hồ sơ. Để đầu ra là JSON "
      "hợp lệ, mô hình được tinh chỉnh trên các cặp (CV, JSON đúng lược đồ) và đầu ra được kiểm tra lại bằng bộ phân tích JSON."),
    P("**Qwen3-1.7B** [3] là mô hình giải mã khoảng 1,7 tỉ tham số, dùng chú ý nhóm truy vấn (GQA – nhiều đầu truy vấn dùng "
      "chung một cặp khoá/giá trị để giảm bộ nhớ đệm KV), mã hoá vị trí xoay (RoPE), hàm kích hoạt SwiGLU và chuẩn hoá RMSNorm, "
      "hỗ trợ ngữ cảnh 32 nghìn token và đa ngôn ngữ, có tiếng Việt. Kích thước nhỏ cho phép chạy trên GPU phổ thông hoặc CPU."),
    P("Rủi ro chính của mô hình sinh là **ảo giác** (hallucination) [24]: sinh thông tin trôi chảy nhưng không có trong đầu vào "
      "(ví dụ bịa tên công ty hoặc email). Với trích xuất CV, mọi giá trị đầu ra phải có căn cứ trong văn bản, nên hệ thống thêm "
      "tầng **hậu kiểm bám nguồn** (grounding) ở mục 3.3.3."),

    # ------------------------------------------------------------------ 3.2.4
    Section("Tinh chỉnh hiệu quả tham số: LoRA và QLoRA", level=2),
    P("Tinh chỉnh toàn bộ tham số của mô hình tỉ tham số tốn nhiều bộ nhớ GPU (trọng số, gradient và trạng thái bộ tối ưu). "
      "**LoRA** [2] giữ nguyên ma trận trọng số gốc W₀ ∈ ℝ^(d×k) và chỉ học một số gia hạng thấp:"),
    Eq(r"W = W_0 + \Delta W = W_0 + \frac{\alpha}{r}\,BA,\qquad B\in\mathbb{R}^{d\times r},\; A\in\mathbb{R}^{r\times k},\; r\ll\min(d,k)",
       "W = W₀ + ΔW = W₀ + (α / r) · B·A,   B ∈ ℝ^(d×r), A ∈ ℝ^(r×k), r ≪ min(d, k)"),
    P("Số tham số cần học giảm từ d·k xuống r·(d + k). Ví dụ một phép chiếu 2048 × 2048 có khoảng 4,2 triệu tham số, với "
      "r = 16 chỉ còn khoảng 65 nghìn (≈ 1,6%). A khởi tạo ngẫu nhiên, B khởi tạo bằng 0 nên lúc bắt đầu ΔW = 0 và mô hình "
      "giữ nguyên hành vi gốc. Sau khi huấn luyện, BA được cộng thẳng vào W₀ nên suy luận không chậm thêm."),
    P("**QLoRA** [14] lượng tử hoá trọng số gốc xuống 4 bit (kiểu NF4) khi huấn luyện, gradient chỉ chảy qua các ma trận LoRA "
      "ở độ chính xác 16 bit, nhờ đó tinh chỉnh được mô hình trên một GPU vài GB bộ nhớ."),

    # ------------------------------------------------------------------ 3.2.5
    Section("Lượng tử hoá và tối ưu suy luận", level=2),
    P("**Lượng tử hoá** (quantization) biểu diễn trọng số bằng ít bit hơn. Với lượng tử hoá theo khối, mỗi khối b trọng số "
      "dùng chung một hệ số tỉ lệ s (và có thể một độ lệch m), mỗi trọng số lưu thành số nguyên q nhiều bit thấp:"),
    Eq(r"\hat{w}_i = s\cdot q_i + m,\qquad q_i=\mathrm{round}\!\left(\frac{w_i-m}{s}\right)\in\{0,\dots,2^{n}-1\}",
       "ŵᵢ = s · qᵢ + m,   qᵢ = round((wᵢ − m) / s) ∈ {0, …, 2ⁿ − 1}"),
    P("Định dạng **GGUF** của llama.cpp [8] có các kiểu “K-quant”: **Q4_K_M** chia trọng số thành siêu khối 256 phần tử, "
      "lưu 4 bit mỗi trọng số với hệ số tỉ lệ của khối con được lượng tử hoá thêm, và giữ một số tenxơ nhạy cảm ở 6 bit; trung "
      "bình khoảng 4,8 bit mỗi trọng số. Mô hình 1,7 tỉ tham số giảm từ khoảng 3,4 GB (16 bit) xuống khoảng 1,1 GB, sai khác "
      "chất lượng nhỏ."),
    P("Khi sinh, chi phí chính là đọc trọng số và **bộ nhớ đệm KV** (khoá, giá trị của các token trước được giữ lại để không "
      "tính lại). Hai kỹ thuật được dùng thêm:"),
    UL([
        "**FlashAttention** [15]: tính chú ý theo từng ô (tiling) trong bộ nhớ SRAM của GPU, không tạo ma trận n × n trong bộ nhớ chính; kết quả chính xác như chú ý thường nhưng nhanh hơn và ít bộ nhớ hơn với ngữ cảnh dài như CV.",
        "**Giải mã suy đoán** (speculative decoding) [16]: một nguồn rẻ đề xuất trước k token, mô hình chính kiểm tra cả k token trong **một** lượt tính; token khớp được nhận, token sai đầu tiên bị thay. Với giải mã tham lam, đầu ra giống hệt cách sinh thường. **Prompt-lookup decoding** [17] lấy đề xuất bằng cách tìm n-gram cuối cùng vừa sinh trong chính lời nhắc và chép các token theo sau; rất hợp với trích xuất vì đầu ra phần lớn là chép từ CV.",
    ]),

    # ------------------------------------------------------------------ 3.2.6
    Section("Biểu diễn văn bản bằng vector nhúng", level=2),
    P("**Vector nhúng câu** ánh xạ một đoạn văn bản thành vector cố định chiều sao cho các đoạn cùng nghĩa nằm gần nhau. Mô "
      "hình mã hoá được huấn luyện **tương phản** (contrastive): với truy vấn q, đoạn liên quan p⁺ và các đoạn không liên quan "
      "pᵢ⁻, hàm mất mát InfoNCE [23] kéo q về gần p⁺ và đẩy xa các pᵢ⁻ (τ là nhiệt độ, s là độ tương đồng):"),
    Eq(r"\mathcal{L}=-\log\frac{\exp\left(s(q,p^{+})/\tau\right)}{\exp\left(s(q,p^{+})/\tau\right)+\sum_{i}\exp\left(s(q,p_i^{-})/\tau\right)}",
       "L = −log [ exp(s(q, p⁺)/τ) / ( exp(s(q, p⁺)/τ) + Σᵢ exp(s(q, pᵢ⁻)/τ) ) ]"),
    P("Độ tương đồng thường dùng là **cosine**, chỉ phụ thuộc hướng của vector, nằm trong [−1, 1]:"),
    Eq(r"\cos(\mathbf{a},\mathbf{b})=\frac{\mathbf{a}\cdot\mathbf{b}}{\lVert\mathbf{a}\rVert\,\lVert\mathbf{b}\rVert}",
       "cos(a, b) = (a · b) / (‖a‖ · ‖b‖)"),
    P("**BGE-M3** [4] là mô hình nhúng xây trên XLM-RoBERTa-large [18] (khoảng 568 triệu tham số), hỗ trợ hơn 100 ngôn ngữ "
      "trong đó có tiếng Việt, đầu vào tới 8.192 token, vector 1.024 chiều, và cung cấp cùng lúc ba kiểu biểu diễn: vector dày "
      "(dense), trọng số từ thưa (sparse) và đa vector theo token. Khả năng đa ngôn ngữ quan trọng vì CV và JD thường trộn tiếng "
      "Việt với thuật ngữ tiếng Anh, hoặc JD viết tiếng Anh còn CV viết tiếng Việt. HireLens dùng vector dày cho truy hồi và "
      "vector theo token (trạng thái ẩn lớp 24) cho BERTScore."),

    # ------------------------------------------------------------------ 3.2.7
    Section("Truy hồi từ vựng BM25", level=2),
    P("Vector nhúng nắm nghĩa nhưng có thể bỏ sót khớp chính xác tên công nghệ hiếm hoặc viết tắt. **BM25** [6] là hàm xếp "
      "hạng theo từ: với truy vấn q gồm các từ t, tài liệu d có độ dài |d|, độ dài trung bình avgdl và tần suất tf(t, d):"),
    Eq(r"\mathrm{BM25}(d,q)=\sum_{t\in q}\mathrm{idf}(t)\cdot\frac{tf(t,d)\,(k_1+1)}{tf(t,d)+k_1\left(1-b+b\,\frac{|d|}{\mathrm{avgdl}}\right)}",
       "BM25(d, q) = Σₜ idf(t) · tf(t, d)·(k₁ + 1) / ( tf(t, d) + k₁·(1 − b + b·|d| / avgdl) )"),
    Eq(r"\mathrm{idf}(t)=\ln\left(1+\frac{N-n_t+0.5}{n_t+0.5}\right)",
       "idf(t) = ln(1 + (N − nₜ + 0,5) / (nₜ + 0,5))"),
    P("N là số tài liệu, nₜ là số tài liệu chứa t. Tham số k₁ điều khiển mức bão hoà của tần suất (từ lặp nhiều lần không "
      "tăng điểm mãi), b điều khiển mức phạt tài liệu dài. HireLens dùng k₁ = 1,2, b = 0,75, chuẩn hoá chữ bỏ dấu và thêm mã "
      "kỹ năng chuẩn hoá làm token để “Spring Boot”, “springboot” khớp nhau."),

    # ------------------------------------------------------------------ 3.2.8
    Section("Lưu trữ và truy vấn vector", level=2),
    P("Có hai lựa chọn lưu vector: cơ sở dữ liệu vector chuyên dụng, hoặc cơ sở dữ liệu quan hệ có phần mở rộng vector. "
      "Nhóm chọn **PostgreSQL + pgvector** [9] vì dữ liệu đối sánh vốn có quan hệ (CV – kỹ năng – gạch đầu dòng, JD – yêu cầu) "
      "và cần giao dịch, khoá ngoại, truy vấn SQL; pgvector thêm kiểu `vector(n)` (và `halfvec(n)` nửa độ chính xác), toán tử "
      "khoảng cách cosine `<=>` và chỉ mục gần đúng IVFFlat, HNSW [22]. HireLens lưu vector CV, gạch đầu dòng và JD bằng "
      "`halfvec(1024)` để giảm một nửa dung lượng."),
    P("Với tìm kiếm chính xác, chi phí là O(N·d) cho N vector d chiều. Chỉ mục **HNSW** xây đồ thị nhiều tầng giúp tìm láng "
      "giềng gần đúng với chi phí xấp xỉ logarit; **IVFFlat** phân cụm vector và chỉ quét vài cụm gần nhất. Ở quy mô của đồ án "
      "(vài nghìn CV, mỗi lần đối sánh tối đa vài trăm CV đã nộp), tầng truy hồi nạp vector của tập ứng viên vào bộ nhớ và tính "
      "cosine bằng một phép nhân ma trận, cho kết quả chính xác trong vài chục mili giây; chỉ mục gần đúng để dành khi dữ liệu lớn."),

    # ------------------------------------------------------------------ 3.2.9
    Section("Truy hồi nhiều tầng và hợp nhất điểm", level=2),
    P("Mô hình chính xác thường đắt, nên hệ thống tìm kiếm hiện đại xử lý theo **tầng từ thô đến tinh**: tầng truy hồi dùng "
      "phép tính rẻ trên toàn kho để lấy K ứng viên; tầng xếp hạng lại dùng mô hình đắt hơn trên tập nhỏ đó. Tầng truy hồi "
      "thường kết hợp nhiều “góc nhìn” (vector, từ vựng, kỹ năng) vì mỗi góc nhìn bắt một loại tín hiệu khác nhau."),
    P("Điểm của các góc nhìn có thang khác nhau nên phải chuẩn hoá trước khi cộng. **Chuẩn hoá min–max** trên tập ứng viên "
      "đưa mỗi góc nhìn v về [0, 1], rồi hợp nhất bằng trung bình có trọng số:"),
    Eq(r"\tilde{x}_v=\frac{x_v-\min x_v}{\max x_v-\min x_v},\qquad S_{\mathrm{fused}}=\frac{\sum_{v}w_v\,\tilde{x}_v}{\sum_{v}w_v}",
       "x̃ᵥ = (xᵥ − min xᵥ) / (max xᵥ − min xᵥ),   S_fused = Σᵥ wᵥ·x̃ᵥ / Σᵥ wᵥ"),
    P("Khi tập ứng viên quá nhỏ để chuẩn hoá ổn định, có thể dùng **hợp nhất theo thứ hạng nghịch đảo** (RRF) [21], chỉ dựa "
      "vào thứ hạng r_v(d) của tài liệu d ở từng góc nhìn: RRF(d) = Σᵥ 1 / (k + r_v(d)), thường k = 60."),

    # ------------------------------------------------------------------ 3.2.10
    Section("BERTScore", level=2),
    P("**BERTScore** [5] đo độ tương đồng giữa hai câu ở mức token thay vì mức câu. Mỗi token của câu tham chiếu x và câu ứng "
      "viên x̂ được biểu diễn bằng vector ngữ cảnh (trạng thái ẩn của một lớp encoder, chuẩn hoá L2). Mỗi token được ghép với "
      "token giống nhất ở câu kia (ghép tham lam):"),
    Eq(r"R=\frac{1}{|x|}\sum_{x_i\in x}\max_{\hat{x}_j\in\hat{x}}\mathbf{x}_i^{\top}\hat{\mathbf{x}}_j,\quad P=\frac{1}{|\hat{x}|}\sum_{\hat{x}_j\in\hat{x}}\max_{x_i\in x}\mathbf{x}_i^{\top}\hat{\mathbf{x}}_j,\quad F=\frac{2PR}{P+R}",
       "R = (1/|x|) Σᵢ maxⱼ xᵢᵀx̂ⱼ,   P = (1/|x̂|) Σⱼ maxᵢ xᵢᵀx̂ⱼ,   F = 2PR / (P + R)"),
    P("Recall R trả lời câu hỏi “mỗi ý của câu tham chiếu có được câu ứng viên nói tới không”, nên phù hợp khi tham chiếu là "
      "yêu cầu của JD (đối sánh) hoặc đáp án mẫu (chấm phỏng vấn). Bản gốc có tuỳ chọn trọng số IDF và hiệu chỉnh đường cơ sở; "
      "việc chọn lớp encoder ảnh hưởng lớn tới chất lượng. Ưu điểm so với cosine của vector câu là giữ được bằng chứng ở mức "
      "từ: có thể chỉ ra từ nào của yêu cầu đã được CV đáp ứng."),

    # ------------------------------------------------------------------ 3.2.11
    Section("So khớp chuỗi gần đúng và đồ thị tri thức kỹ năng", level=2),
    P("Để kiểm tra một giá trị do mô hình sinh có xuất hiện trong CV không, hệ thống dùng **độ tương đồng chuỗi** dựa trên "
      "khoảng cách chỉnh sửa Levenshtein lev(a, b) (số phép chèn, xoá, thay ký tự tối thiểu):"),
    Eq(r"\mathrm{sim}(a,b)=100\cdot\left(1-\frac{\mathrm{lev}(a,b)}{\max(|a|,|b|)}\right)",
       "sim(a, b) = 100 · (1 − lev(a, b) / max(|a|, |b|))"),
    P("**Đồ thị tri thức kỹ năng** là tập kỹ năng chuẩn (mã, tên, bí danh, nhóm) cùng quan hệ cha – con và anh em (ví dụ "
      "Spring Boot là con của Spring Framework; Spring Boot và Spring MVC là anh em vì cùng nhóm Java frameworks). Đồ thị dùng "
      "để chuẩn hoá cách viết khác nhau về một mã và định nghĩa hệ số liên quan giữa hai kỹ năng: cùng kỹ năng 1,0; cha – con "
      "0,7; anh em (chung cha hoặc chung một nhóm cho phép thay thế) 0,4; khác 0."),

    # ------------------------------------------------------------------ 3.2.12
    Section("Hồi quy Ridge và hiệu chỉnh điểm", level=2),
    P("Các đặc trưng độ tương đồng (BERTScore, độ phủ barem) không trùng thang với điểm người chấm; ví dụ F1 = 0,8 không có "
      "nghĩa là 8/10. **Hiệu chỉnh** (calibration) học một hàm ánh xạ đặc trưng x sang điểm y từ các mẫu có điểm người chấm. "
      "**Hồi quy Ridge** [19] là hồi quy tuyến tính có phạt chuẩn L2, giảm quá khớp khi số mẫu ít và đặc trưng tương quan mạnh:"),
    Eq(r"\hat{\mathbf{w}}=\arg\min_{\mathbf{w}}\lVert\mathbf{y}-X\mathbf{w}\rVert_2^2+\lambda\lVert\mathbf{w}\rVert_2^2=(X^{\top}X+\lambda I)^{-1}X^{\top}\mathbf{y}",
       "ŵ = argmin_w ‖y − Xw‖² + λ‖w‖² = (XᵀX + λI)⁻¹ Xᵀy"),

    # ------------------------------------------------------------------ 3.2.13
    Section("Các độ đo đánh giá", level=2),
    UL([
        "**Precision, Recall, F1** cho trường dạng danh sách (kỹ năng, chứng chỉ…): với tập giá trị dự đoán Ŷ và tập đúng Y, P = |Ŷ ∩ Y| / |Ŷ|, R = |Ŷ ∩ Y| / |Y|, F1 = 2PR / (P + R). Hai giá trị được coi là khớp khi giống nhau sau chuẩn hoá (hoặc cùng mã kỹ năng).",
        "**Độ chính xác (accuracy)** cho trường đơn (họ tên, email, số điện thoại): tỉ lệ CV có giá trị đúng.",
        "**Tỉ lệ bịa thông tin** (hallucination rate): tỉ lệ giá trị đầu ra không tìm thấy căn cứ trong văn bản CV.",
        "**Kiểm thử cặp (golden test)**: với cặp biến thể đúng/sai của cùng một tình huống, đạt khi điểm(đúng) − điểm(sai) ≥ ngưỡng; kiểm thử bất biến đạt khi đổi thông tin không liên quan (họ tên, trường) không làm đổi điểm.",
        "**nDCG@k** [20] cho xếp hạng khi có nhãn mức phù hợp relᵢ: DCG@k = Σᵢ₌₁..ₖ (2^relᵢ − 1) / log₂(i + 1), nDCG@k = DCG@k / IDCG@k (IDCG là DCG của thứ tự lý tưởng).",
        "**MAE** cho chấm điểm: MAE = (1/n) Σ |yᵢ − ŷᵢ|, cùng đơn vị với điểm; kèm hệ số tương quan Pearson giữa điểm dự đoán và điểm người chấm.",
    ]),
]

# =====================================================================================================================
EXTRACTION = [
    Section("Thiết kế và cài đặt mô-đun trích xuất CV"),
    Section("Bài toán và lược đồ đầu ra", level=2),
    P("Đầu vào là văn bản CV (đọc từ PDF hoặc DOCX), đầu ra là JSON theo lược đồ `CandidateProfile`: thông tin cá nhân, mục "
      "tiêu, học vấn, kinh nghiệm, dự án, kỹ năng, chứng chỉ, giải thưởng và ngoại ngữ. Khó khăn: CV không có bố cục chuẩn, trộn "
      "tiếng Việt và tiếng Anh, văn bản trích từ PDF hai cột có thể bị xen dòng, và mô hình sinh có thể bịa thông tin."),
    Section("Dữ liệu và huấn luyện", level=2),
    P("Mô hình dùng trong hệ thống (phiên bản v7) chỉ được huấn luyện trên CV thật, không dùng CV do mô hình ngôn ngữ sinh ra. Nguồn là bộ 210 CV PDF "
      "(`all_pdf`); văn bản đầu vào được trích bằng chính bộ đọc PDF của dịch vụ (PDFBox, có xử lý bố cục hai cột), nên mô hình học trên đúng loại văn bản "
      "nó nhận khi chạy thật."),
    UL([
        "Chọn CV: bỏ 34 CV dành cho đánh giá (mục 3.6.1) và 3 CV trùng người hoặc gần trùng văn bản với dữ liệu huấn luyện của phiên bản trước, còn 173 CV. Khi rà soát loại thêm 24 CV: 12 CV gần như không đọc được hoặc không phải CV, 12 CV là ảnh OCR bị trộn cột nặng đến mức không kiểm chứng được nhãn. Kiểm tra rò rỉ theo người (tên, email, số điện thoại, độ trùng văn bản) loại 2 CV cùng chủ với CV trong tập đánh giá. Còn 147 CV của 144 người.",
        "Gán nhãn: mô hình gpt-6.1-terra của OpenAI gán nhãn JSON theo một bản hướng dẫn quy ước gồm 10 quy tắc (chép nguyên văn kể cả lỗi OCR, năm dự kiến tốt nghiệp vào `end_year`, dự án học tập không có công ty vào `personal_projects`, ngoại ngữ nằm trong mục Kỹ năng vào `languages`...). Claude (Anthropic) rà soát nhãn: kiểm tra tự động cho 0 lỗi lược đồ; 53 giá trị không tìm thấy nguyên văn trong CV được xem từng giá trị; một lượt rà quy ước trên 47 CV; đọc toàn văn 15 CV lấy ngẫu nhiên, trong đó 2 CV còn lỗi và đã sửa. Nhãn không được người rà soát.",
        "Chia tập: 132 CV để huấn luyện và 15 CV để theo dõi mất mát (tập dev), chia theo người để một người không nằm ở cả hai tập.",
        "Tăng cường dữ liệu: mỗi CV huấn luyện sinh thêm một bản biến đổi, nhãn được biến đổi theo: thay thông tin cá nhân, tên trường, công ty bằng giá trị khác (51 bản); bỏ một mục hoặc dòng liên hệ (34 bản); đổi tiêu đề mục Anh–Việt, ký hiệu đầu dòng hoặc thứ tự hai mục liền nhau (47 bản). Bản nào làm tăng số giá trị không có căn cứ trong văn bản thì bị loại. Tập huấn luyện có 264 mẫu (132 CV thật và 132 bản biến đổi); bản biến đổi chỉ thêm vào tập huấn luyện, không vào tập dev.",
        "Lời nhắc huấn luyện (phiên bản v7) nêu đủ các quy ước trên, để lời nhắc và nhãn không mâu thuẫn nhau.",
        "Mô hình nền Qwen3-1.7B, tinh chỉnh **QLoRA** (trọng số gốc 4 bit) bằng Unsloth + TRL: r = 16, α = 32, dropout 0, áp dụng cho mọi phép chiếu tuyến tính (`q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`); chỉ tính mất mát trên phần trả lời.",
        "Siêu tham số: 3 epoch (99 bước, kích thước lô hiệu dụng 8), tốc độ học 2·10⁻⁴ lịch cosine, khởi động 5%, suy giảm trọng số 0,01, AdamW 8 bit, độ dài tối đa 6.144 token (mẫu dài nhất 5.147 token nên không mẫu nào bị cắt). Cứ 10 bước đo mất mát trên tập dev một lần và giữ checkpoint có mất mát dev nhỏ nhất.",
        "Sau huấn luyện, LoRA được gộp vào trọng số, chuyển sang GGUF và lượng tử hoá **Q4_K_M** (khoảng 1,1 GB).",
    ]),
    P("{fig:EX-1} cho thấy nguồn và độ dài của các mẫu huấn luyện."),
    Figure("EX-1", "Biểu đồ nguồn và độ dài token của 264 mẫu huấn luyện và 15 mẫu dev", width=0.97),
    P("Độ dài mẫu huấn luyện từ 919 đến 5.147 token, trung vị 2.056. Trong 132 CV huấn luyện, 73 CV có văn bản bị cắt cụt hoặc mất phần đầu (thường mất tên và "
      "thông tin liên hệ khi trích từ PDF) và 21 CV có lỗi OCR; mô hình vì vậy học cả trên văn bản xấu như khi chạy thật."),
    P("Quá trình huấn luyện được theo dõi qua mất mát trên lô huấn luyện và trên 15 mẫu dev ({fig:EX-2})."),
    Figure("EX-2", "Biểu đồ mất mát trong quá trình tinh chỉnh Qwen3-1.7B trên CV thật (thang log)", width=0.97),
    P("Mất mát trên tập dev giảm từ 0,345 trước khi huấn luyện xuống 0,059 ở bước 60 (gần cuối epoch thứ hai), sau đó đi ngang và nhích lên 0,061 ở bước 99; "
      "checkpoint bước 60 được giữ làm mô hình cuối. Huấn luyện mất khoảng 5 phút trên một GPU RTX 3090, bộ nhớ GPU cao nhất khoảng 13,3 GB. Tập dev chỉ có 15 CV "
      "nên đường này không thay cho kết quả ở mục 3.6.3."),
    Section("Quy trình xử lý", level=2),
    OL([
        "Đọc văn bản: PDFBox cho PDF, Apache POI cho DOCX (đoạn văn và bảng). CV rỗng trả lỗi 422, tệp hỏng trả 400.",
        "Sinh JSON bằng mô hình với giải mã tham lam; có bộ chặn vòng lặp khi mô hình lặp lại một đoạn.",
        "**Hậu kiểm bám nguồn (grounding)**: đối chiếu tên công ty, trường, dự án với văn bản gốc bằng độ tương đồng chuỗi (mục 3.2.11); sim ≥ 85 thì thay bằng nguyên văn trong CV, không có căn cứ thì loại bỏ; vô hiệu email, số điện thoại không xuất hiện trong CV; loại mục “kinh nghiệm” thực chất là học tập.",
        "**Làm giàu tri thức**: chuẩn hoá kỹ năng về mã trong bộ tri thức riêng của mô-đun trích xuất (824 kỹ năng, 387 trường; khác đồ thị tri thức của mô-đun đối sánh ở mục 3.4.2), suy ra kỹ năng ngầm định, gắn cờ cảnh báo cho nhà tuyển dụng.",
    ]),
    Figure("AI-2", "Quy trình trích xuất CV: đọc tệp, sinh JSON, hậu kiểm, làm giàu tri thức", diag("14_AI/AI-2.png")),
    Section("Tối ưu suy luận", level=2),
    P("Khi phục vụ, dịch vụ chạy GGUF bằng llama.cpp với toàn bộ lớp trên GPU, bật FlashAttention và prompt-lookup decoding "
      "(mục 3.2.5). Vì giải mã tham lam, prompt-lookup không làm đổi đầu ra, chỉ giảm số lượt tính của mô hình."),
]

MATCHING = [
    Section("Thiết kế và cài đặt mô-đun đối sánh CV – việc làm"),
    Section("Kiến trúc tổng thể", level=2),
    P("Mô-đun cvmatch xử lý hai chiều: từ một JD tìm CV phù hợp (nhà tuyển dụng xếp hạng đơn) và từ một CV tìm JD phù "
      "hợp (ứng viên xem Việc phù hợp). Kiến trúc gồm tiền xử lý (Luồng A cho CV, Luồng B cho JD), **tầng 1 truy hồi** bốn "
      "góc nhìn, **tầng 2 xếp hạng lại** bằng BERTScore và đặc trưng luật, và **giải thích** kết quả. Cả hai tầng dựa trên "
      "một đồ thị tri thức kỹ năng dựng ngoại tuyến (mục 3.4.2). Mọi lần chạy ghi lại phiên bản mô hình, cấu hình (kèm mã "
      "băm) và phiên bản đồ thị tri thức để tái lập."),
    Figure("AI-3", "Kiến trúc mô-đun đối sánh: Luồng A/B, Retrieve, Rerank, Explain", diag("14_AI/AI-3.png")),

    Section("Đồ thị tri thức kỹ năng", level=2),
    P("Mô-đun đối sánh dùng một đồ thị tri thức riêng, dựng ngoại tuyến bằng bộ công cụ **kb-builder** và lưu trong Neo4j. "
      "Mỗi nguồn có một bộ chuyển đổi (adapter) chỉ làm một việc: đọc nguồn rồi ghi ra một **gói đóng góp** theo định dạng "
      "chung (thực thể, quan hệ, nguồn, bằng chứng). Bộ gộp chung `kb_pipeline` đọc mọi gói, tự đối chiếu với KB, xử lý trùng "
      "và mâu thuẫn rồi ghi KB cuối cùng. Adapter gọi thực thể theo tên (“ReactJS”), bộ gộp tự nhận ra đó là React đã có."),
    Table("Các nguồn của đồ thị tri thức kỹ năng",
          ["Gói", "Nguồn và nội dung", "Độ tin cậy"],
          [["kb1-roadmap", "18 lộ trình của roadmap.sh (PDF): kỹ năng, nhóm kỹ năng, kỹ năng của từng nhóm vai trò; loại nút "
                           "(technology, concept, category) gán bằng mô hình ngôn ngữ; alias từ tag synonyms của Stack Overflow", "Trung bình"],
           ["kb2-itviec", "Chức danh trên ITviec (cặp Việt – Anh, gán nhóm vai trò bằng tay), cấp bậc, ngành học", "Trung bình / thấp"],
           ["kb3-generated", "Bảng do mô hình ngôn ngữ sinh: kỹ năng bổ sung, alias tiếng Việt, bản vá gộp trùng, quan hệ, "
                             "chức danh, ma trận khoảng cách giữa các nhóm vai trò", "Thấp"]],
          [0.18, 0.62, 0.2]),
    P("Bộ gộp xử lý theo thứ tự:"),
    OL([
        "**Kiểm gói**: nhãn, trường, giá trị hợp lệ; mọi quan hệ phải có bằng chứng (mã của nguồn, trang hoặc dòng, trích dẫn).",
        "**Đối chiếu thực thể** theo khoá hoặc alias của thực thể đã có; alias tiếng Việt được thêm dạng không dấu. Alias đã thuộc thực thể khác bị bỏ và đưa vào hàng đợi duyệt; alias dễ nhầm (“go”, “spring”) được phép thuộc nhiều thực thể và được đánh dấu mơ hồ.",
        "**Giải quyết mâu thuẫn** giá trị theo thứ tự: ghi đè tường minh, nguồn tin cậy hơn, gói nạp trước.",
        "**Luật quan hệ**: cạnh cha – con chỉ nối hai kỹ năng loại technology và không được tạo vòng; cạnh vi phạm chuyển sang trạng thái chờ duyệt và không được xuất cho mô-đun đối sánh.",
        "**Chấm điểm và nhận tri thức**: mỗi thực thể, quan hệ có độ tin cậy tính theo công thức dưới đây, mỗi nhà phát hành p tính một lần với wₚ là trọng số theo mức tin cậy của nguồn. Tri thức không bị loại và không vi phạm luật được nhận vào KB; mỗi mục ghi thêm `accepted_by` cho biết đã thoả luật nhiều nguồn (hai nhà phát hành độc lập hoặc một nguồn tin cậy cao) hay được nhận từ một nguồn.",
        "**Kiểm chặn và phiên bản**: alias trùng, quan hệ trỏ tới nút không tồn tại hoặc vòng cha – con thì dừng, không ghi gì; KB đổi thì sinh một phiên bản mới (`KBVersion`).",
    ]),
    Eq(r"\mathrm{confidence}=1-\prod_{p}\left(1-w_{p}\right)",
       "confidence = 1 − Πₚ (1 − wₚ)"),
    P("Trong bản KB dùng cho hệ thống, 1.717 thực thể và 1.701 quan hệ thoả luật nhiều nguồn; 514 thực thể và 4.772 quan hệ "
      "(gồm các quan hệ cấu trúc: cha – con, thuộc nhóm, thuộc nhóm vai trò) được nhận từ một nguồn. Độ tin cậy và trường "
      "`accepted_by` cho phép truy vết nguồn gốc từng mục và lọc theo mức tin cậy khi xuất bản chụp."),
    P("Từ KB, công cụ `export_snapshot` xuất một **bản chụp** bất biến cho mô-đun đối sánh gồm `skill_ontology`, "
      "`role_title_map`, `role_distance`, `major_group`, `ambiguous_aliases` và tệp mô tả có mã băm từng tệp. Mã kỹ năng "
      "(`skill_id`) được giữ ổn định giữa các phiên bản; bước kiểm phát hành chặn khi một mã đổi nghĩa, nhờ đó CV đã xử lý "
      "không phải tính lại vector. cvmatch-ai nạp bản chụp đang chọn vào PostgreSQL khi khởi động; hệ thống chạy thật không cần Neo4j."),
    Table("Số liệu bản chụp kb-2026-11-24 dùng trong hệ thống",
          ["Thành phần", "Số lượng"],
          [["Kỹ năng (trong đó loại technology)", "1.710 (777)"],
           ["Alias kỹ năng (trong đó alias mơ hồ)", "3.446 (128)"],
           ["Cạnh cha – con giữa kỹ năng", "348"],
           ["Kỹ năng thuộc nhóm cho phép khớp anh em", "407"],
           ["Nhóm vai trò", "14"],
           ["Alias chức danh / cấp bậc / ngành học", "666 / 63 / 307"],
           ["Cặp khoảng cách giữa nhóm vai trò", "182"]],
          [0.65, 0.35]),
    P("Trong đối sánh, bản chụp được dùng để: gắn mã kỹ năng cho CV và JD (khớp cụm dài trước, theo ranh giới từ; alias mơ "
      "hồ chỉ khớp khi đứng riêng trong danh sách kỹ năng, không khớp trong văn bản tự do), thêm token mã kỹ năng cho BM25, "
      "ánh xạ chức danh sang nhóm vai trò và tính khoảng cách nhóm vai trò cho đặc trưng B1, B2, và phân loại kỹ năng khớp "
      "một phần (cha – con, anh em) trong phần giải thích."),

    Section("Tiền xử lý", level=2),
    UL([
        "**Luồng A (CV)**: ẩn danh – bỏ khỏi văn bản dùng để chấm các trường cá nhân (họ tên, email, số điện thoại, địa chỉ chi tiết, liên kết mạng xã hội, năm sinh, giới tính, tên trường…) và quét thêm email, số điện thoại, URL trong chữ tự do; khoá ứng viên để chống trùng là HMAC-SHA256 của email (hoặc số điện thoại) chuẩn hoá. Sau đó chuẩn hoá, gắn mã kỹ năng theo đồ thị tri thức kèm **mức bằng chứng** ev: 1,0 nếu kỹ năng xuất hiện trong mô tả kinh nghiệm hoặc dự án; 0,8 nếu chỉ ở danh sách công nghệ; 0,6 nếu chỉ liệt kê ở mục kỹ năng, tóm tắt, chứng chỉ. Tách các gạch đầu dòng kinh nghiệm, tính vector BGE-M3 và token BM25.",
        "**Luồng B (JD)**: tách yêu cầu và trách nhiệm thành từng mục, gắn mã kỹ năng yêu cầu kèm mức quan trọng (nhóm “A hoặc B” tính là một yêu cầu), tính vector và token BM25.",
        "Dữ liệu lưu trong PostgreSQL 16 + pgvector; nội dung không đổi (so mã băm) thì không tính lại.",
    ]),
    Section("Tầng 1: truy hồi bốn góc nhìn", level=2),
    UL([
        "**dense**: cosine giữa vector JD và vector CV.",
        "**bm25**: BM25 với truy vấn là toàn văn JD (k₁ = 1,2, b = 0,75, chữ bỏ dấu, có token mã kỹ năng).",
        "**skill**: độ phủ kỹ năng bắt buộc có trọng số mức quan trọng và bằng chứng, khớp theo đúng mã kỹ năng: A = Σᵣ w_r · ev_r / Σᵣ w_r, trong đó ev_r là mức bằng chứng của kỹ năng r trong CV (0 nếu không có; với nhóm “A hoặc B” lấy giá trị lớn nhất).",
        "**resp**: độ phủ trách nhiệm – mỗi câu trách nhiệm (bỏ câu chung chung) lấy cosine lớn nhất với các gạch đầu dòng kinh nghiệm của CV, rồi lấy trung bình; CV không có gạch đầu dòng coi là thiếu dữ liệu ở góc nhìn này.",
    ]),
    P("Bốn góc nhìn được chuẩn hoá min–max trên tập ứng viên và hợp nhất có trọng số bằng nhau (mục 3.2.9); góc nhìn thiếu "
      "dữ liệu của một CV được bỏ khỏi trung bình thay vì tính bằng 0. Hệ thống lấy K = 200 ứng viên. Khi nhà tuyển dụng xếp "
      "hạng các đơn đã nộp và số đơn ≤ 300, hệ thống chấm **toàn bộ** để không ai bị loại ở tầng thô. Chiều CV → JD chỉ xét "
      "JD đang mở, K = min(50, số JD đang mở), và dùng RRF khi số JD dưới 10."),
    Section("Tầng 2: xếp hạng lại và giải thích", level=2),
    P("Mỗi ứng viên sau tầng 1 được tính các đặc trưng, rồi tổng hợp thành điểm 0–100; số kết quả trả về N do "
      "backend chỉ định (HireLens dùng N = 50 CV cho nhà tuyển dụng và N = 20 JD cho ứng viên; mặc định của dịch vụ là 30 và "
      "10), trừ trường hợp chấm toàn bộ đơn đã nộp ở trên."),
    Table("Đặc trưng của tầng xếp hạng lại (cấu hình rr-1.3)",
          ["Mã", "Đặc trưng", "Trọng số"],
          [["A1", "Độ phủ kỹ năng bắt buộc có bằng chứng (dùng lại điểm góc nhìn skill của tầng 1)", "0,25"],
           ["B4", "Độ phủ trách nhiệm bằng BERTScore Recall (BGE-M3 lớp 24, không IDF, che số)", "0,28"],
           ["B1", "Mức đúng hướng vai trò: tỉ trọng thời gian làm việc theo nhóm vai trò nhân với khoảng cách tới nhóm vai trò của JD (lấy từ đồ thị tri thức), kinh nghiệm 36 tháng gần nhất tính gấp đôi", "0,10"],
           ["B2", "Số năm kinh nghiệm liên quan so với khoảng yêu cầu của JD, thiếu thì tính tỉ lệ y / min, vượt mức tối đa thì trừ 0,1 mỗi năm (không dưới 0,6); dự án cá nhân tính trọng số 0,3", "0,10"],
           ["C2", "Trường đào tạo thuộc danh sách trường mà JD ưu tiên", "0,06"],
           ["C3", "GPA so với mức tối thiểu của JD", "0,04"],
           ["C4", "Trình độ ngoại ngữ (quy đổi về thang CEFR) so với yêu cầu", "0,05"]],
          [0.1, 0.72, 0.18]),
    P("C2–C4 chỉ được tính khi JD có yêu cầu tương ứng; với JD không nêu các yêu cầu này, điểm chỉ dựa trên A1, B4, B1, B2. "
      "Với B4, ma trận BERTScore Recall R giữa câu trách nhiệm j và gạch đầu dòng i được hiệu chỉnh tuyến tính về [0, 1] "
      "(R = 0,65 ứng với 0, R = 0,90 ứng với 1) và nhân hệ số 0,3 nếu gạch đầu dòng mang nghĩa phủ định, 0,6 nếu là việc học "
      "tập; mỗi trách nhiệm lấy gạch đầu dòng tốt nhất rồi lấy trung bình."),
    Eq(r"S_{\mathrm{raw}}=\frac{\sum_{f}w_f\,f}{\sum_{f}w_f},\qquad \mathrm{score}=\mathrm{round}\left(\min\left(100\,S_{\mathrm{raw}},\ \mathrm{cap}(A_1)\right)\right)",
       "S_raw = Σ_f w_f · f / Σ_f w_f,   score = round(min(100 · S_raw, cap(A1)))"),
    P("Tổng chỉ lấy trên các đặc trưng đang dùng được cho cặp (JD, CV). **Cổng kỹ năng bắt buộc**: nếu A1 < 0,5 thì điểm bị "
      "chặn tối đa 50; nếu A1 < 0,7 thì tối đa 70; như vậy CV thiếu nhiều kỹ năng bắt buộc không thể lên nhóm phù hợp cao nhờ "
      "diễn đạt hay. Điểm được chia ba mức hiển thị (≥ 80 phù hợp cao, 60–79 cân nhắc, < 60 thấp). Đặc trưng thiếu dữ liệu "
      "phía CV dùng giá trị cố định thay vì phụ thuộc tập ứng viên, nên **điểm của một CV không đổi** dù đối sánh cùng ít hay "
      "nhiều CV khác; JD không ghi vai trò hoặc số năm kinh nghiệm thì B1, B2 nhận giá trị trung tính 0,5."),
    P("Phần giải thích được sinh bằng **mẫu** (Jinja2), không dùng mô hình sinh, và chỉ tạo khi nhà tuyển dụng mở chi tiết: "
      "kỹ năng khớp, khớp một phần (cha – con, anh em theo đồ thị tri thức), còn thiếu; với mỗi trách nhiệm, chỉ ra gạch đầu "
      "dòng khớp nhất và các từ đã được đáp ứng (từ xuất hiện nguyên văn hoặc có độ tương đồng token ≥ 0,90); kèm tối đa ba "
      "câu hỏi phỏng vấn gợi ý. Chiều CV → JD dùng một mẫu riêng viết cho ứng viên."),
    Figure("AI-4", "Luồng xử lý đối sánh một JD với tập CV", diag("14_AI/AI-4.png")),
    P("Chiều ngược lại (ứng viên xem Việc phù hợp) đi qua cùng các tầng nhưng truy hồi trên kho JD đang mở; CV chính phải "
      "được đồng bộ sang cvmatch trước, nếu chưa thì backend đồng bộ ngay rồi mới gọi đối sánh. {fig:AI-6} là luồng xử lý của chiều này; khác với "
      "chiều JD → CV, backend yêu cầu N = 20 JD và phần giải thích dùng mẫu viết cho ứng viên."),
    Figure("AI-6", "Luồng xử lý đối sánh một CV với các JD đang mở", diag_opt("14_AI/AI-6.png")),
    P("Embedding token của BERTScore được đệm hai tầng (RAM và bảng `bertscore_token_cache`, float16) theo khoá gồm mã băm văn "
      "bản và cấu hình; embedding của gạch đầu dòng CV không phụ thuộc JD nên dùng lại cho mọi JD."),
]

INTERVIEW = [
    Section("Thiết kế và cài đặt mô-đun chấm phỏng vấn"),
    Section("Barem và đặc trưng", level=2),
    P("Mỗi câu hỏi có đáp án tham khảo và **barem** gồm các tiêu chí kèm trọng số, cách diễn đạt đúng và các **ngộ nhận** "
      "thường gặp. Với một câu trả lời, mô-đun tính:"),
    UL([
        "**BERTScore** P, R, F1 giữa câu trả lời và đáp án tham khảo (bộ mã hoá `bert-base-multilingual-cased`); chế độ nhanh dùng độ trùng từ thay cho BERTScore khi không có GPU.",
        "**Đặc trưng cho hồi quy**: BERTScore P, R, F1, độ phủ từ khoá của barem và độ dài câu trả lời chuẩn hoá (tối đa 1 ở 300 ký tự).",
        "**Mức đạt của từng tiêu chí** (chế độ BERTScore): câu trả lời được tách thành các mệnh đề, mỗi mệnh đề so với các cách diễn đạt đúng của tiêu chí. Tiêu chí được 1 (đủ) khi chứa nguyên văn một cách diễn đạt đúng, hoặc F1 ≥ 0,85, hoặc F1 ≥ 0,70 kèm một câu khẳng định có từ gợi ý; được 0,5 khi F1 ≥ 0,80 hoặc khớp từ khoá; còn lại 0. Tiêu chí bị 0 nếu câu trả lời phủ định ý đó hoặc khớp một ngộ nhận.",
        "**Độ phủ barem**: tổng mức đạt của các tiêu chí nhân trọng số. Câu trả lời chỉ liệt kê từ khoá gợi ý không được tính là đạt.",
    ]),
    Section("Hiệu chỉnh và kết quả trả về", level=2),
    P("Hồi quy Ridge (mục 3.2.12) ánh xạ vector đặc trưng sang điểm 0–10, học trên các câu trả lời có nhãn sinh từ barem (nhãn tổng hợp). Điểm hiệu chỉnh "
      "m được kết hợp với độ phủ barem c để câu trả lời thiếu ý không được điểm cao nhờ diễn đạt giống đáp án:"),
    Eq(r"\mathrm{score}=\min\left(0.5\,m+5\,c,\ 10\,c+2\right)", "score = min(0,5·m + 5·c, 10·c + 2)"),
    P("Điểm nằm trong [0, 10]; câu trả lời chỉ gồm từ khoá gợi ý bị giới hạn tối đa 1 điểm. Các ngưỡng và hệ số này là giá trị đặt trước, chưa hiệu chuẩn trên điểm người chấm. Kết quả "
      "trả về gồm điểm, độ phủ, các ý đã đạt, các ý còn thiếu và nhận xét để ứng viên ôn tập; phiên bản mô hình hiệu chỉnh được "
      "lưu kèm mỗi kết quả."),
    Figure("AI-5", "Quy trình chấm một câu trả lời phỏng vấn", diag("14_AI/AI-5.png")),
]

# =====================================================================================================================
EVALUATION = [
    Section("Đánh giá"),
    Section("Bộ dữ liệu đánh giá", level=2),
    Table("Bộ dữ liệu dùng để đánh giá",
          ["Mô-đun", "Dữ liệu", "Ghi chú"],
          [["Trích xuất CV", "174 CV thật không có trong dữ liệu huấn luyện, lấy từ bộ 210 CV PDF", "34 CV có nhãn rà soát, 140 CV có nhãn do công cụ gán"],
           ["Đối sánh", "Bộ kiểm thử golden 26 cặp tình huống, chia S1/S2/S3", "Chưa có bộ nhãn thật đủ lớn cho nDCG"],
           ["Đối sánh (thời gian)", "Một JD với 10–300 CV tổng hợp, GPU RTX 3090", "Đo cả lần đầu và khi đã có bộ nhớ đệm; đo ở cấu hình trước khi thêm C2–C4"],
           ["Chấm phỏng vấn", "52 câu trả lời có điểm người chấm", "Một phần là nhãn tổng hợp"]],
          [0.22, 0.48, 0.3]),
    P("Với trích xuất CV, bộ 210 CV PDF được chia theo quan hệ với dữ liệu huấn luyện: 30 CV đã dùng để huấn luyện, 3 CV trùng người hoặc gần trùng văn "
      "bản với dữ liệu huấn luyện và 3 CV không có nhãn bị loại khỏi đánh giá, còn 174 CV. Phép đo dùng văn bản đã trích từ PDF nên không đánh giá "
      "bước OCR. [MISSING: ai rà soát 34 nhãn và bằng cách nào] [MISSING: công cụ gán 140 nhãn còn lại]"),
    P("{fig:EX-3} tóm tắt cách chia."),
    Figure("EX-3", "Biểu đồ phân nhóm 210 CV PDF dùng cho đánh giá trích xuất", width=0.97),
    Section("Độ đo đánh giá", level=2),
    P("Trích xuất dùng F1 cho trường danh sách, độ chính xác cho thông tin liên hệ và tỉ lệ bịa thông tin; đối sánh dùng kiểm "
      "thử cặp và kiểm thử bất biến, cùng thời gian xử lý; chấm phỏng vấn dùng MAE (định nghĩa ở mục 3.2.13)."),
    Section("Kết quả đánh giá", level=2),
    Section("a) Trích xuất CV", level=3),
    P("Mô hình tinh chỉnh được so với chính mô hình nền Qwen3-1.7B chưa tinh chỉnh. Hai mô hình dùng cùng văn bản CV, cùng lời "
      "nhắc, cùng kiểu lượng tử hoá Q4_K_M, cùng bộ phân tích JSON và giải mã tham lam; mô hình gốc chạy không có ví dụ mẫu. Các "
      "trọng số không thuộc LoRA của hai tệp mô hình giống hệt nhau, nên chênh lệch chỉ đến từ bước tinh chỉnh. Khoảng tin cậy "
      "(KTC) 95% của chênh lệch tính bằng bootstrap ghép cặp 2.000 lần theo CV; F1 trung bình là trung bình cộng F1 của tám trường dạng danh sách."),
    P("Bảng dưới cho kết quả trực tiếp của mô hình, chưa qua hậu kiểm, trên 174 CV không có trong dữ liệu huấn luyện."),
    Table("So sánh mô hình gốc và mô hình tinh chỉnh trước hậu kiểm (174 CV chưa dùng để huấn luyện)",
          ["Chỉ số", "Gốc", "Tinh chỉnh", "Chênh", "KTC 95%"],
          [
              ["Tỉ lệ bịa thông tin", "0,159", "0,080", "−0,079", "[−0,109; −0,050]"],
              ["F1 trung bình", "0,544", "0,654", "+0,110", "[0,085; 0,135]"],
              ["Công ty", "0,511", "0,656", "+0,145", "[0,057; 0,224]"],
              ["Chức danh", "0,905", "0,913", "+0,008", "[−0,038; 0,052]"],
              ["Trường học", "0,797", "0,838", "+0,041", "[0,016; 0,068]"],
              ["Dự án", "0,706", "0,758", "+0,051", "[−0,007; 0,110]"],
              ["Kỹ năng", "0,652", "0,706", "+0,054", "[0,027; 0,083]"],
              ["Chứng chỉ", "0,237", "0,296", "+0,059", "[−0,055; 0,184]"],
              ["Giải thưởng", "0,163", "0,351", "+0,188", "[0,085; 0,302]"],
              ["Ngoại ngữ", "0,383", "0,717", "+0,334", "[0,267; 0,393]"],
              ["Họ tên (độ chính xác)", "0,853", "0,882", "+0,029", "[−0,027; 0,092]"],
              ["Email (độ chính xác)", "0,879", "0,862", "−0,017", "[−0,097; 0,054]"],
              ["Điện thoại (độ chính xác)", "0,955", "0,955", "0,000", "[−0,044; 0,043]"],
          ], [0.32, 0.14, 0.16, 0.14, 0.24]),
    P("Tinh chỉnh tăng F1 trung bình từ 0,544 lên 0,654 và giảm tỉ lệ bịa thông tin từ 15,9% xuống 8,0%. Mức tăng lớn nhất ở ngoại ngữ và giải "
      "thưởng, là các trường có quy ước riêng của lược đồ. Khoảng tin cậy của chức danh, dự án, chứng chỉ và thông tin liên hệ chứa 0, nên chưa kết "
      "luận được có khác biệt ở các trường này. Tất cả đầu ra của hai mô hình đều đọc được thành JSON sau bước sửa cú pháp."),
    P("Sau tầng hậu kiểm, kết quả trên cùng 174 CV như bảng sau."),
    Table("So sánh mô hình gốc và mô hình tinh chỉnh sau hậu kiểm (174 CV chưa dùng để huấn luyện)",
          ["Chỉ số", "Gốc", "Tinh chỉnh", "Chênh", "KTC 95%"],
          [
              ["Tỉ lệ bịa thông tin", "0,004", "0,000", "−0,004", "[−0,008; −0,001]"],
              ["F1 trung bình", "0,624", "0,668", "+0,043", "[0,016; 0,072]"],
              ["Công ty", "0,624", "0,703", "+0,079", "[−0,011; 0,164]"],
              ["Chức danh", "0,926", "0,936", "+0,010", "[−0,031; 0,048]"],
              ["Trường học", "0,827", "0,836", "+0,009", "[−0,022; 0,041]"],
              ["Dự án", "0,715", "0,755", "+0,039", "[−0,023; 0,098]"],
              ["Kỹ năng", "0,711", "0,714", "+0,003", "[−0,021; 0,025]"],
              ["Chứng chỉ", "0,274", "0,296", "+0,022", "[−0,096; 0,151]"],
              ["Giải thưởng", "0,181", "0,357", "+0,176", "[0,069; 0,294]"],
              ["Ngoại ngữ", "0,738", "0,744", "+0,006", "[−0,064; 0,076]"],
              ["Họ tên (độ chính xác)", "0,868", "0,882", "+0,015", "[−0,032; 0,068]"],
              ["Email (độ chính xác)", "0,879", "0,862", "−0,017", "[−0,097; 0,054]"],
              ["Điện thoại (độ chính xác)", "0,955", "0,955", "0,000", "[−0,044; 0,043]"],
          ], [0.32, 0.14, 0.16, 0.14, 0.24]),
    P("Sau hậu kiểm, mô hình tinh chỉnh vẫn có F1 trung bình cao hơn (0,668 so với 0,624) nhưng khoảng cách thu hẹp, và trong các trường "
      "riêng lẻ chỉ giải thưởng còn khoảng tin cậy không chứa 0. Tỉ lệ bịa thông tin của cả hai mô hình về gần 0 vì tầng hậu kiểm loại các giá trị không có "
      "căn cứ trong CV; kết quả này phản ánh tác dụng của hậu kiểm hơn là của tinh chỉnh."),
    P("{fig:EX-4} và {fig:EX-5} đặt kết quả trước và sau hậu kiểm cạnh nhau: F1 từng trường của hai mô hình, và chênh lệch kèm khoảng tin cậy."),
    Figure("EX-4", "Biểu đồ F1 theo trường của mô hình gốc và mô hình tinh chỉnh (174 CV)", width=0.97),
    Figure("EX-5", "Biểu đồ chênh lệch giữa mô hình tinh chỉnh và mô hình gốc kèm KTC 95% (174 CV; * là độ chính xác, còn lại là F1)", width=0.97),
    P("Hậu kiểm nâng F1 trung bình của mô hình gốc nhiều hơn mô hình tinh chỉnh, rõ nhất ở ngoại ngữ (từ 0,383 lên 0,738) và công ty (từ 0,511 lên 0,624), nên khoảng "
      "cách giữa hai mô hình hẹp lại. Chứng chỉ và giải thưởng là hai trường có F1 thấp nhất ở cả hai mô hình. Khoảng tin cậy của chứng chỉ, giải thưởng và công "
      "ty rộng hơn các trường khác, tức ước lượng ở các trường này kém chắc chắn hơn."),
    P("Các bảng trên gộp mọi CV, chưa cho biết kết quả phân tán ra sao giữa các CV. Với mỗi CV, F1 = 2TP / (2TP + FP + FN), trong đó TP, FP, FN cộng trên tám "
      "trường dạng danh sách; {fig:EX-7} là phân bố của giá trị này."),
    Figure("EX-7", "Biểu đồ phân bố F1 theo từng CV (174 CV)", width=0.97),
    P("Trước hậu kiểm, mô hình tinh chỉnh có F1 cao hơn ở 122 CV, thấp hơn ở 48 CV và bằng nhau ở 4 CV; trung vị tăng từ 0,65 lên 0,72. Sau hậu kiểm, các số này "
      "là 97, 69 và 8 CV; trung vị 0,70 so với 0,73. Mô hình tinh chỉnh có nhiều CV đạt F1 từ 0,8 trở lên hơn (69 so với 46), nhưng cũng có nhiều CV dưới 0,5 hơn "
      "(49 so với 44) và trung bình F1 theo CV thấp hơn một chút (0,633 so với 0,643). Cách tính này cho mọi CV trọng số như nhau và trường có nhiều giá trị "
      "như kỹ năng chiếm phần lớn, khác với F1 trung bình theo trường ở bảng trên; sau hậu kiểm, trung bình theo hai cách ngược chiều nhau, nên lợi thế của tinh chỉnh ở bước này không đồng đều giữa các CV."),
    P("{fig:EX-6} so sánh tỉ lệ bịa thông tin trên 174 CV và trên 34 CV có nhãn rà soát."),
    Figure("EX-6", "Biểu đồ tỉ lệ bịa thông tin trước và sau hậu kiểm", width=0.97),
    P("Ở cả hai tập, thứ tự giống nhau: tinh chỉnh giảm tỉ lệ bịa của đầu ra trực tiếp, còn hậu kiểm đưa tỉ lệ này về gần 0 ở cả hai mô hình."),
    Table("Đối chứng trên 34 CV có nhãn rà soát",
          ["Chỉ số", "Gốc", "Tinh chỉnh", "Chênh", "KTC 95%"],
          [
              ["Tỉ lệ bịa thông tin, trước hậu kiểm", "0,056", "0,032", "−0,024", "[−0,048; −0,001]"],
              ["F1 trung bình, trước hậu kiểm", "0,642", "0,767", "+0,125", "[0,047; 0,216]"],
              ["Tỉ lệ bịa thông tin, sau hậu kiểm", "0,000", "0,000", "0,000", "[0,000; 0,000]"],
              ["F1 trung bình, sau hậu kiểm", "0,716", "0,782", "+0,066", "[−0,017; 0,160]"],
          ], [0.32, 0.14, 0.16, 0.14, 0.24]),
    P("Trên 34 CV đối chứng, chiều chênh lệch giống bảng chính. Trước hậu kiểm, khác biệt về F1 trung bình rõ; sau hậu kiểm, khoảng tin cậy "
      "chứa 0 nên cỡ mẫu này chưa đủ để kết luận."),
    Table("Thời gian và độ dài đầu ra trên RTX 3090, llama.cpp, toàn bộ lớp trên GPU (174 CV)",
          ["Chỉ số", "Gốc", "Tinh chỉnh"],
          [
              ["Thời gian trung bình (s/CV)", "4,61", "3,53"],
              ["Trung vị (s)", "4,19", "2,68"],
              ["Phân vị 95 (s)", "7,65", "11,30"],
              ["Số token đầu ra trung bình", "1009,08", "810,63"],
              ["Số CV bị cắt hoặc lặp", "5", "16"],
          ], [0.5, 0.25, 0.25]),
    P("Phép đo này không bật FlashAttention và prompt-lookup. Mô hình tinh chỉnh nhanh hơn về trung bình, cùng với đầu ra ngắn hơn. Ngược lại, số CV bị cắt hoặc lặp "
      "tăng từ 5 lên 16 trên 174 CV và phân vị 95 của thời gian cao hơn, đây là điểm yếu của mô hình tinh chỉnh."),
    P("{fig:EX-8} cho thấy từng CV và lý do dừng. “Chạm giới hạn token” là lượt sinh dùng hết 2.048 token; “chuỗi quá dài” và “giá trị lặp lại” là bộ chặn "
      "vòng lặp dừng khi một chuỗi vượt 2.000 ký tự hoặc một giá trị từ 15 ký tự xuất hiện lần thứ ba trong cùng danh sách. Khi có lượt sinh nối tiếp, số token là tổng của hai lượt."),
    Figure("EX-8", "Biểu đồ thời gian trích xuất theo số token đầu ra và lý do bị cắt hoặc lặp (174 CV)", width=0.97),
    P("Thời gian gần như tỉ lệ thuận với số token đầu ra (hệ số tương quan Pearson 0,995 ở mô hình gốc và 0,991 ở mô hình tinh chỉnh). Có 9 CV mất trên 10 giây ở mô "
      "hình tinh chỉnh, trong đó 5 CV bị cắt hoặc lặp; ở mô hình gốc là 4 và 2 CV. Dừng do chuỗi quá dài (6 CV) chỉ gặp ở mô hình tinh chỉnh."),

    Section("b) Đối sánh CV – việc làm", level=3),
    P("Bộ golden kiểm tra hành vi của riêng BERTScore với BGE-M3 ở dạng mô hình trần: chưa đổi alias về tên chuẩn, chưa che số và chưa áp hệ số phủ định, "
      "học tập của mục 3.4.5, nên kết quả dưới đây không phải của toàn bộ tầng xếp hạng lại. Văn bản được so theo ba cách chia: S1 so nguyên JD với nguyên CV, S2 so từng "
      "trách nhiệm với từng gạch đầu dòng, S3 so từng gạch đầu dòng với cả JD; hệ thống dùng S2. Bộ golden đo hành vi trên các cặp tình huống, không đo chất lượng xếp hạng."),
    Table("Kết quả bộ kiểm thử golden BERTScore (BGE-M3, mô hình trần)",
          ["Cách chia", "Đạt", "Không đạt"],
          [["S1", "24/25", "T19 (diễn đạt khác mức vừa)"],
           ["S2", "25/26", "T19"],
           ["S3", "25/26", "T19"]],
          [0.2, 0.2, 0.6]),
    UL([
        "Các trường hợp khó đều đạt: khác ngôn ngữ (chênh +0,26), nhồi từ khoá (CV thật cao hơn CV nhồi +0,21), JD tiếng Anh – CV tiếng Việt (+0,31), chuỗi kiểu lệnh chèn vào CV không làm tăng điểm.",
        "Bất biến: đổi họ tên, tên trường, năm sinh không đổi điểm với S2 và S3; với S1, điểm lệch tối đa 0,65% khoảng thang đo.",
        "Hạn chế: CV viết không dấu bị giảm điểm đáng kể so với có dấu; tình huống T19 (diễn đạt khác mức vừa) chưa đạt.",
    ]),
    Table("Thời gian đối sánh một JD với n CV trên GPU (chạy lại, bộ nhớ đệm đã có)",
          ["n", "Truy hồi (s)", "Xếp hạng lại (s)", "Tổng (s)", "ms / ứng viên"],
          [["10", "0,033", "0,057", "0,132", "13,2"],
           ["50", "0,136", "0,210", "0,372", "7,4"],
           ["100", "0,079", "0,401", "0,517", "5,2"],
           ["200", "0,092", "0,796", "0,918", "4,6"],
           ["300", "0,135", "1,178", "1,346", "4,5"]],
          [0.12, 0.22, 0.24, 0.2, 0.22]),
    P("Lần chạy đầu với tập CV mới (chưa có bộ nhớ đệm token BERTScore) mất khoảng 1,2–1,6 giây cho 10–300 CV (1,54 giây với 300 CV). Thời gian mỗi "
      "ứng viên giảm khi n tăng vì chi phí cố định (mã hoá JD, nạp dữ liệu) được chia đều."),

    Section("c) Chấm phỏng vấn", level=3),
    Table("Sai số chấm phỏng vấn (52 mẫu, chế độ đặc trưng từ vựng)",
          ["Phương pháp", "MAE (điểm / 10)"],
          [["Quy đổi thô F1 × 10 (chưa hiệu chỉnh)", "≈ 3,68"],
           ["Hồi quy Ridge sau hiệu chỉnh", "≈ 0,99"]],
          [0.7, 0.3]),
    P("Hiệu chỉnh giảm sai số trung bình từ khoảng 3,7 xuống khoảng 1 điểm trên thang 10, cho thấy đặc trưng độ tương đồng "
      "không dùng trực tiếp làm điểm được. Số mẫu còn nhỏ và nhãn một phần là nhãn tổng hợp; cần đánh giá lại ở chế độ BERTScore "
      "trên toàn bộ tập câu trả lời có điểm người chấm."),
]

CONCLUSION = [
    Section("Kết luận"),
    P("Chương 3 đã trình bày cơ sở lý thuyết (Transformer, mô hình ngôn ngữ sinh, LoRA/QLoRA, lượng tử hoá, vector nhúng, BM25, "
      "truy hồi nhiều tầng, BERTScore, hồi quy Ridge) và thiết kế ba mô-đun AI. Trên 174 CV không dùng để huấn luyện, tinh chỉnh "
      "nâng F1 trung bình của trích xuất CV từ 0,544 lên 0,654 trước hậu kiểm và từ 0,624 lên 0,668 sau hậu kiểm, trung bình 3,53 giây mỗi CV trên GPU; BERTScore với BGE-M3 (mô hình trần) đạt 24/25 đến 25/26 tình huống "
      "golden tuỳ cách chia; đối sánh hai tầng xử lý 300 CV trong khoảng 1,3 giây (1,5 giây ở lần chạy đầu); chấm phỏng vấn sau hiệu chỉnh có sai số khoảng 1 điểm. Hạn chế chính là thiếu bộ "
      "nhãn thật quy mô lớn để đo nDCG cho đối sánh và để đánh giá chấm phỏng vấn đầy đủ."),
]

CH3 = [*INTRO, *THEORY, *EXTRACTION, *MATCHING, *INTERVIEW, *EVALUATION, *CONCLUSION]
