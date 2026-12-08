"""Thông tin bìa, lời cảm ơn, Mở đầu, Chương 1."""
from __future__ import annotations

from .model import Chapter, Section, P, UL, Table

# Thông tin còn trong ngoặc vuông: nhóm tự điền trước khi nộp.
META = {
    "school": "HỌC VIỆN CÔNG NGHỆ BƯU CHÍNH VIỄN THÔNG",
    "faculty": "KHOA CÔNG NGHỆ THÔNG TIN 1",
    "kind1": "ĐỒ ÁN",
    "kind2": "TỐT NGHIỆP ĐẠI HỌC",
    "title": "ĐỀ TÀI: HỆ THỐNG TUYỂN DỤNG THÔNG MINH DỰA TRÊN BERTSCORE ĐỂ PHÂN TÍCH VÀ ĐÁNH GIÁ CV "
             "CHO ỨNG VIÊN NGÀNH CÔNG NGHỆ THÔNG TIN",
    "short_title": "Hệ thống tuyển dụng thông minh dựa trên BERTScore",
    "advisor": "GVCC.TS. Trần Đình Quế",
    "students": [
        "Hoàng Hải Long – B22DCCN496",
        "Nguyễn Văn Học – B22DCCN352",
        "Nguyễn Hữu Lộc – B22DCCN508",
    ],
    "signers": ["Hoàng Hải Long", "Nguyễn Văn Học", "Nguyễn Hữu Lộc"],
    "course": "2022 – 2027",
    "system": "Đại học chính quy",
    "place_year": "Hà Nội, 2026",
    "month_year": "Hà Nội, tháng 12 năm 2026",
}

THANKS = [
    "Trước hết, chúng em xin gửi lời cảm ơn chân thành đến các thầy cô trong Học viện Công nghệ Bưu chính "
    "Viễn thông, đặc biệt là các thầy cô Khoa Công nghệ thông tin 1, những người đã truyền đạt cho chúng em "
    "kiến thức chuyên môn và kinh nghiệm thực tiễn trong suốt những năm học tập.",
    "Chúng em xin gửi lời cảm ơn đặc biệt đến giảng viên hướng dẫn GVCC.TS. Trần Đình Quế, người đã tận tình "
    "định hướng, góp ý và tạo điều kiện để chúng em hoàn thành đồ án này.",
    "Do thời gian và kiến thức còn hạn chế, đồ án chắc chắn không tránh khỏi thiếu sót. Chúng em rất mong "
    "nhận được góp ý của các thầy cô để đồ án được hoàn thiện hơn.",
]

INTRO = [
    Chapter("Mở đầu", numbered=False),
    Section("Bối cảnh xã hội", numbered=False),
    P("Thị trường lao động ngành công nghệ thông tin tại Việt Nam tăng trưởng nhanh, kéo theo số lượng tin "
      "tuyển dụng và hồ sơ ứng viên ngày càng lớn. Nhà tuyển dụng phải đọc thủ công hàng trăm CV cho một vị trí, "
      "trong khi ứng viên khó biết mình phù hợp với công việc nào và cần chuẩn bị gì cho buổi phỏng vấn."),
    P("Các nền tảng tuyển dụng trực tuyến đã số hoá khâu đăng tin và nộp hồ sơ, nhưng phần lớn vẫn dựa trên "
      "tìm kiếm theo từ khoá. Cách tiếp cận này bỏ sót ứng viên mô tả kỹ năng bằng từ ngữ khác, không phân biệt "
      "được kỹ năng chỉ được liệt kê với kỹ năng đã thực sự dùng trong dự án, và không hỗ trợ ứng viên luyện tập "
      "phỏng vấn."),
    Section("Lý do chọn đề tài", numbered=False),
    P("Các mô hình học sâu cho xử lý ngôn ngữ tự nhiên (mô hình ngôn ngữ lớn, mô hình nhúng văn bản đa ngôn ngữ) "
      "đã đủ tốt để đọc hiểu CV tiếng Việt lẫn tiếng Anh. Kết hợp chúng với một hệ thống tuyển dụng hoàn chỉnh cho "
      "phép tự động hoá ba khâu tốn công nhất: nhập thông tin CV, đánh giá mức phù hợp giữa CV và tin tuyển dụng (Job Description – JD), "
      "và chấm câu trả lời phỏng vấn. Vì vậy nhóm chọn đề tài xây dựng hệ thống tuyển dụng trực tuyến **HireLens** "
      "tích hợp ba mô-đun AI cho ba khâu này."),
    Section("Mục tiêu nghiên cứu", numbered=False),
    UL([
        "Xây dựng hệ thống tuyển dụng trực tuyến đầy đủ cho ba nhóm người dùng: ứng viên, nhà tuyển dụng và quản trị viên.",
        "Trích xuất thông tin có cấu trúc từ CV (PDF, DOCX) bằng mô hình ngôn ngữ nhỏ được tinh chỉnh, có tầng hậu kiểm chống bịa thông tin.",
        "Đối sánh CV với JD theo hai tầng (truy hồi và xếp hạng lại), có giải thích lý do cho nhà tuyển dụng.",
        "Chấm câu trả lời phỏng vấn kỹ thuật theo barem, trả về điểm và các ý còn thiếu.",
        "Triển khai theo kiến trúc microservice, có phân quyền, thông báo thời gian thực và lưu trữ tệp trên đám mây.",
    ]),
    Section("Phạm vi nghiên cứu", numbered=False),
    UL([
        "Đối tượng: tin tuyển dụng và CV ngành công nghệ thông tin, tiếng Việt và tiếng Anh.",
        "Chức năng: đăng ký, đăng nhập, quản lý nhiều CV, mẫu CV, đăng tin, ứng tuyển, xử lý đơn, đối sánh, phỏng vấn luyện tập, thông báo, quản trị và phân quyền.",
        "Ba mô-đun AI (trích xuất CV, đối sánh, chấm phỏng vấn) chạy trên máy chủ do nhóm quản lý (CPU hoặc GPU), không gọi API mô hình thương mại. Riêng tính năng trả lời phỏng vấn bằng giọng nói dùng dịch vụ chuyển giọng nói thành văn bản Deepgram.",
        "Ngoài phạm vi: thanh toán, ứng dụng di động gốc, nhận CV tự động từ hộp thư email.",
    ]),
    Section("Nội dung nghiên cứu", numbered=False),
    UL([
        "Khảo sát các nền tảng tuyển dụng và kỹ thuật học sâu liên quan.",
        "Phân tích, thiết kế hệ thống theo hướng đối tượng với UML.",
        "Xây dựng ba mô-đun AI: trích xuất CV, đối sánh CV – việc làm, chấm phỏng vấn.",
        "Cài đặt, kiểm thử và đánh giá hệ thống.",
    ]),
    Section("Cấu trúc báo cáo", numbered=False),
    P("Ngoài phần Mở đầu và Kết luận, báo cáo gồm bốn chương:"),
    UL([
        "**Chương 1** trình bày tổng quan về hệ thống tuyển dụng trực tuyến, kiến thức nền về học sâu, xử lý ngôn ngữ tự nhiên và công nghệ sử dụng.",
        "**Chương 2** phân tích và thiết kế hệ thống: yêu cầu, mô hình chức năng, cấu trúc, hành vi, kiến trúc, cơ sở dữ liệu và giao diện.",
        "**Chương 3** trình bày ba mô-đun AI: trích xuất CV, đối sánh CV – việc làm và chấm phỏng vấn, kèm kết quả đánh giá.",
        "**Chương 4** trình bày cài đặt, triển khai, giao diện và kiểm thử hệ thống.",
    ]),
]

CH1 = [
    Chapter("Tổng quan về hệ thống tuyển dụng trực tuyến, kỹ thuật và công nghệ"),
    Section("Tổng quan về hệ thống tuyển dụng trực tuyến"),
    P("Hệ thống tuyển dụng trực tuyến là nền tảng kết nối nhà tuyển dụng với người tìm việc qua Internet. "
      "Nhà tuyển dụng đăng tin, nhận và xử lý hồ sơ; ứng viên tạo hồ sơ, tìm việc và nộp đơn; quản trị viên kiểm "
      "duyệt doanh nghiệp, tin đăng và người dùng. Một hệ thống hiện đại còn cần gợi ý việc làm, hỗ trợ đánh giá ứng "
      "viên và thông báo kịp thời cho các bên."),
    Section("Khảo sát hệ thống tuyển dụng trực tuyến tại Việt Nam"),
    Section("Các nhóm chức năng phổ biến", level=2),
    P("Qua khảo sát các nền tảng tuyển dụng phổ biến trong nước (TopCV, ITviec, VietnamWorks) và quốc tế "
      "(LinkedIn), nhóm tổng hợp các nhóm chức năng thường gặp và đối chiếu với định hướng của HireLens ở "
      "Bảng 1.1. Bảng không so sánh chi tiết từng nền tảng vì tính năng thay đổi liên tục; mục đích là xác định "
      "khoảng trống mà đề tài hướng tới."),
    Table("Nhóm chức năng của nền tảng tuyển dụng phổ biến và định hướng của HireLens",
          ["Nhóm chức năng", "Nền tảng phổ biến", "HireLens"],
          [
              ["Đăng tin, tìm việc, nộp đơn", "Có, tìm theo từ khoá và bộ lọc", "Có, bộ lọc theo kỹ năng, địa điểm, mức lương"],
              ["Tạo CV", "Trình tạo CV theo mẫu", "Tải CV PDF/DOCX + AI điền form; tạo CV từ mẫu (cấu hình hoặc Word)"],
              ["Gợi ý việc làm", "Dựa trên từ khoá, lịch sử", "Đối sánh ngữ nghĩa hai tầng, có giải thích"],
              ["Hỗ trợ nhà tuyển dụng sàng lọc", "Lọc theo trường thông tin", "Xếp hạng CV theo JD, điểm và lý do"],
              ["Luyện phỏng vấn", "Ít nền tảng hỗ trợ", "Phiên luyện tập, chấm theo barem"],
              ["Thông báo", "Email, thông báo trong ứng dụng", "Trong ứng dụng thời gian thực + email theo cài đặt"],
          ], [0.28, 0.32, 0.40]),
    Section("Cơ hội phát triển", level=2),
    P("Khoảng trống chính là **hiểu nội dung** CV và JD thay vì chỉ so khớp từ khoá: nhận ra hai cách "
      "diễn đạt khác nhau của cùng một kỹ năng, phân biệt kỹ năng đã dùng thật với kỹ năng chỉ liệt kê, và chấm câu "
      "trả lời tự do của ứng viên. Đây là những bài toán xử lý ngôn ngữ tự nhiên mà học sâu giải quyết tốt."),
    Section("Kiến thức nền tảng về học sâu và xử lý ngôn ngữ tự nhiên"),
    Section("Kiến trúc Transformer và mô hình ngôn ngữ lớn", level=2),
    P("Transformer dùng cơ chế tự chú ý (self-attention) để mô hình hoá quan hệ giữa mọi cặp từ trong câu, cho phép "
      "huấn luyện song song và nắm bắt ngữ cảnh dài. Mô hình ngôn ngữ lớn (LLM) là Transformer chỉ có phần giải mã, "
      "được huấn luyện trước trên lượng văn bản rất lớn để dự đoán từ tiếp theo; nhờ đó có thể đọc một CV và sinh ra "
      "JSON có cấu trúc theo yêu cầu."),
    Section("Tinh chỉnh hiệu quả tham số với LoRA", level=2),
    P("Tinh chỉnh toàn bộ một LLM tốn nhiều bộ nhớ. LoRA (Low-Rank Adaptation) giữ nguyên trọng số gốc và chỉ học "
      "thêm hai ma trận hạng thấp cho mỗi lớp chiếu, giảm số tham số cần huấn luyện xuống vài phần trăm. HireLens "
      "dùng LoRA để tinh chỉnh mô hình Qwen3-1.7B cho bài toán trích xuất CV, sau đó gộp trọng số và lượng tử hoá "
      "4-bit (định dạng GGUF, Q4_K_M) để chạy nhanh bằng llama.cpp."),
    Section("Nhúng văn bản và mô hình BGE-M3", level=2),
    P("Mô hình nhúng (embedding) ánh xạ một câu hoặc đoạn văn thành vector số sao cho các văn bản gần nghĩa có vector "
      "gần nhau. BGE-M3 là mô hình nhúng đa ngôn ngữ, hỗ trợ tiếng Việt và văn bản dài tới 8192 token. HireLens dùng "
      "BGE-M3 cho cả truy hồi bằng vector (dense retrieval) và xếp hạng lại bằng BERTScore."),
    Section("BM25 và BERTScore", level=2),
    P("**BM25** là hàm xếp hạng dựa trên tần suất từ, mạnh khi truy vấn và tài liệu dùng chung thuật ngữ (tên công "
      "nghệ, chứng chỉ). **BERTScore** so khớp từng token của hai văn bản bằng độ tương đồng cosine giữa các vector "
      "ngữ cảnh rồi tổng hợp thành độ chính xác, độ bao phủ và F1. BERTScore nhạy với ngữ nghĩa hơn so khớp từ, phù hợp "
      "để đo mức một CV bao phủ các yêu cầu của JD, hoặc mức một câu trả lời bao phủ các ý của barem."),
    Section("Đồ thị tri thức kỹ năng", level=2),
    P("Đồ thị tri thức (knowledge base) kỹ năng lưu các kỹ năng chuẩn, tên gọi khác (alias) và quan hệ giữa chúng "
      "(ví dụ Spring Boot thuộc hệ sinh thái Java). Nhờ đó hệ thống chuẩn hoá cách viết kỹ năng trong CV, suy ra kỹ năng "
      "ngầm định và so khớp kỹ năng giữa CV với JD một cách nhất quán. HireLens dùng hai bộ tri thức: một bộ "
      "cho mô-đun trích xuất CV và một đồ thị tri thức kỹ năng riêng cho mô-đun đối sánh (mục 3.4.2)."),
    Section("Tổng quan về hệ thống gợi ý và đối sánh việc làm"),
    Section("Các phương pháp", level=2),
    UL([
        "**Lọc dựa trên nội dung**: so sánh nội dung CV với nội dung JD; không cần lịch sử tương tác, phù hợp hệ thống mới.",
        "**Lọc cộng tác**: dựa trên hành vi của người dùng tương tự; cần nhiều dữ liệu tương tác.",
        "**Truy hồi hai tầng**: tầng 1 lọc nhanh trên toàn kho bằng phương pháp rẻ (vector, BM25), tầng 2 xếp hạng lại tập nhỏ bằng mô hình chính xác hơn. HireLens dùng hướng này.",
    ]),
    Section("Các độ đo đánh giá", level=2),
    UL([
        "**nDCG@K, Recall@K, MRR**: chất lượng xếp hạng của đối sánh CV – việc làm.",
        "**F1 theo trường, độ chính xác, tỉ lệ bịa thông tin (hallucination)**: chất lượng trích xuất CV.",
        "**MAE, hệ số tương quan Pearson**: độ lệch giữa điểm phỏng vấn của mô hình và của người chấm.",
        "**Độ trễ trung bình, p95**: hiệu năng khi phục vụ thật.",
    ]),
    Section("Công nghệ và nền tảng triển khai"),
    P("Bảng 1.2 tổng hợp công nghệ sử dụng. Lý do chọn: Spring Boot và React là hệ sinh thái phổ biến, nhóm thành thạo; "
      "các dịch vụ AI viết bằng Python vì thư viện học sâu tập trung ở đây; mỗi service có cơ sở dữ liệu riêng để tách "
      "biệt dữ liệu; RabbitMQ đảm bảo sự kiện thông báo không bị mất; Cloudflare R2 lưu tệp với chi phí thấp, tương thích S3."),
    Table("Tổng hợp công nghệ sử dụng trong hệ thống",
          ["Thành phần", "Công nghệ"],
          [
              ["Giao diện", "React 19, TypeScript, Vite"],
              ["Backend", "Java 17, Spring Boot 4.1, Spring Security, Spring Data JPA, Flyway, Spring Cloud Gateway"],
              ["Dịch vụ AI", "Python, FastAPI, llama.cpp, PyTorch, Hugging Face Transformers"],
              ["Mô hình", "Qwen3-1.7B + LoRA (GGUF Q4_K_M), BGE-M3, BERT đa ngôn ngữ"],
              ["Cơ sở dữ liệu", "MySQL 8.4 (mỗi service một CSDL), PostgreSQL 16 + pgvector (đối sánh)"],
              ["Bộ nhớ đệm, hàng đợi", "Redis 7, RabbitMQ 4"],
              ["Lưu trữ tệp", "Cloudflare R2 (tương thích S3)"],
              ["Sinh PDF", "Thymeleaf + Flying Saucer (mẫu cấu hình), poi-tl + Gotenberg (mẫu Word)"],
              ["Triển khai", "Docker, Docker Compose; máy GPU thuê theo giờ cho dịch vụ AI"],
          ], [0.28, 0.72]),
    Section("Kết luận chương"),
    P("Chương 1 đã khảo sát các nền tảng tuyển dụng, xác định khoảng trống về hiểu nội dung CV và JD, "
      "trình bày kiến thức nền (Transformer, LoRA, nhúng văn bản, BM25, BERTScore, đồ thị tri thức) và công nghệ lựa chọn. "
      "Chương 2 sẽ phân tích và thiết kế hệ thống dựa trên các nội dung này."),
]
