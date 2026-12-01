# So sánh mô hình gốc và mô hình đã tinh chỉnh (v4)

- Dữ liệu: `dataset/all_pdf`, 210 PDF; phân nhóm: {'reviewed_unseen': 34, 'bot_unseen': 140, 'overlap': 3, 'seen': 30, 'no_label': 3}
- Hai mô hình: Qwen3-1.7B gốc và v4, cùng Q4_K_M, cùng văn bản, cùng lời nhắc, giải mã tham lam
- Khoảng tin cậy 95%: bootstrap ghép cặp 2000 lần, seed 20261130. In đậm khi khoảng không chứa 0
- Môi trường: {'gpu': 'NVIDIA GeForce RTX 3090', 'driver': '610.43.02', 'llama_cpp_python': '0.3.38', 'mode': 'docker', 'date': '2026-11-30', 'base_sha256': '9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234', 'v4_sha256': '03c6b0c3294ec1d32b00ef9ed975df2741763550cbba915c0f8f7db15aa6ed7c', 'cases_sha256': '9d38202e76e39409294da92b84b5d2e4df78257f8199a1fbeceabdab49320bc7'}

## CV chưa thấy, nhãn đã rà soát (kết quả chính) (n = 34)

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,056 | 0,032 | **-0,024** | [-0,048; -0,001] |
| experience.company F1 | 0,628 | 0,772 | 0,144 | [-0,108; 0,368] |
| experience.job_title F1 | 0,885 | 0,952 | 0,068 | [0,000; 0,154] |
| education.school F1 | 0,971 | 0,985 | 0,014 | [0,000; 0,042] |
| personal_projects.name F1 | 0,845 | 0,920 | 0,076 | [-0,007; 0,179] |
| skills F1 | 0,780 | 0,827 | **0,046** | [0,005; 0,086] |
| skills_canonical F1 | 0,855 | 0,876 | 0,021 | [-0,024; 0,059] |
| certificates F1 | 0,457 | 0,426 | -0,032 | [-0,300; 0,394] |
| honours F1 | 0,000 | 0,476 | **0,476** | [0,087; 0,788] |
| languages F1 | 0,575 | 0,780 | **0,205** | [0,096; 0,314] |
| F1 trung bình (macro) | 0,642 | 0,767 | **0,125** | [0,047; 0,216] |
| full_name Acc | 0,786 | 0,821 | 0,036 | [-0,077; 0,161] |
| email Acc | 0,897 | 0,897 | 0,000 | [-0,100; 0,100] |
| phone Acc | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| github_url Acc | 0,889 | 0,944 | 0,056 | [-0,125; 0,250] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,000 | 0,000 | 0,000 | [0,000; 0,000] |
| experience.company F1 | 0,852 | 0,824 | -0,029 | [-0,282; 0,191] |
| experience.job_title F1 | 0,958 | 0,974 | 0,016 | [0,000; 0,048] |
| education.school F1 | 0,971 | 0,985 | 0,014 | [0,000; 0,042] |
| personal_projects.name F1 | 0,845 | 0,920 | 0,076 | [-0,007; 0,179] |
| skills F1 | 0,800 | 0,832 | 0,032 | [-0,006; 0,068] |
| skills_canonical F1 | 0,854 | 0,877 | 0,023 | [-0,020; 0,059] |
| certificates F1 | 0,457 | 0,426 | -0,032 | [-0,300; 0,394] |
| honours F1 | 0,000 | 0,500 | **0,500** | [0,095; 0,800] |
| languages F1 | 0,842 | 0,793 | -0,049 | [-0,173; 0,075] |
| F1 trung bình (macro) | 0,716 | 0,782 | 0,066 | [-0,017; 0,160] |
| full_name Acc | 0,821 | 0,821 | 0,000 | [-0,107; 0,103] |
| email Acc | 0,897 | 0,897 | 0,000 | [-0,100; 0,100] |
| phone Acc | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| github_url Acc | 0,889 | 0,889 | 0,000 | [-0,158; 0,158] |

| Vận hành | Gốc | v4 |
|---|---:|---:|
| latency_mean_s | 4,80 | 3,39 |
| latency_p50_s | 4,22 | 2,68 |
| latency_p95_s | 12,76 | 12,97 |
| output_tokens_mean | 1038,21 | 771,41 |
| truncated_or_looped | 2 | 2 |
| failed | 0 | 0 |

## Toàn bộ CV chưa thấy, gồm nhãn do công cụ gán (n = 174)

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,159 | 0,080 | **-0,079** | [-0,109; -0,050] |
| experience.company F1 | 0,511 | 0,656 | **0,145** | [0,057; 0,224] |
| experience.job_title F1 | 0,905 | 0,913 | 0,008 | [-0,038; 0,052] |
| education.school F1 | 0,797 | 0,838 | **0,041** | [0,016; 0,068] |
| personal_projects.name F1 | 0,706 | 0,758 | 0,051 | [-0,007; 0,110] |
| skills F1 | 0,652 | 0,706 | **0,054** | [0,027; 0,083] |
| skills_canonical F1 | 0,730 | 0,774 | **0,043** | [0,019; 0,069] |
| certificates F1 | 0,237 | 0,296 | 0,059 | [-0,055; 0,184] |
| honours F1 | 0,163 | 0,351 | **0,188** | [0,085; 0,302] |
| languages F1 | 0,383 | 0,717 | **0,334** | [0,267; 0,393] |
| F1 trung bình (macro) | 0,544 | 0,654 | **0,110** | [0,085; 0,135] |
| full_name Acc | 0,853 | 0,882 | 0,029 | [-0,027; 0,092] |
| email Acc | 0,879 | 0,862 | -0,017 | [-0,097; 0,054] |
| phone Acc | 0,955 | 0,955 | 0,000 | [-0,044; 0,043] |
| github_url Acc | 0,822 | 0,867 | 0,044 | [-0,060; 0,148] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,004 | 0,000 | **-0,004** | [-0,008; -0,001] |
| experience.company F1 | 0,624 | 0,703 | 0,079 | [-0,011; 0,164] |
| experience.job_title F1 | 0,926 | 0,936 | 0,010 | [-0,031; 0,048] |
| education.school F1 | 0,827 | 0,836 | 0,009 | [-0,022; 0,041] |
| personal_projects.name F1 | 0,715 | 0,755 | 0,039 | [-0,023; 0,098] |
| skills F1 | 0,711 | 0,714 | 0,003 | [-0,021; 0,025] |
| skills_canonical F1 | 0,768 | 0,779 | 0,011 | [-0,012; 0,033] |
| certificates F1 | 0,274 | 0,296 | 0,022 | [-0,096; 0,151] |
| honours F1 | 0,181 | 0,357 | **0,176** | [0,069; 0,294] |
| languages F1 | 0,738 | 0,744 | 0,006 | [-0,064; 0,076] |
| F1 trung bình (macro) | 0,624 | 0,668 | **0,043** | [0,016; 0,072] |
| full_name Acc | 0,868 | 0,882 | 0,015 | [-0,032; 0,068] |
| email Acc | 0,879 | 0,862 | -0,017 | [-0,097; 0,054] |
| phone Acc | 0,955 | 0,955 | 0,000 | [-0,044; 0,043] |
| github_url Acc | 0,822 | 0,844 | 0,022 | [-0,070; 0,125] |

| Vận hành | Gốc | v4 |
|---|---:|---:|
| latency_mean_s | 4,61 | 3,53 |
| latency_p50_s | 4,19 | 2,68 |
| latency_p95_s | 7,65 | 11,30 |
| output_tokens_mean | 1009,08 | 810,63 |
| truncated_or_looped | 5 | 16 |
| failed | 0 | 0 |

## CV đã dùng để huấn luyện v4 (chỉ tham khảo, không dùng để kết luận) (n = 30)

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,033 | 0,000 | **-0,033** | [-0,057; -0,013] |
| experience.company F1 | 0,587 | 0,769 | **0,182** | [0,034; 0,361] |
| experience.job_title F1 | 0,962 | 0,958 | -0,003 | [-0,014; 0,000] |
| education.school F1 | 0,937 | 0,968 | 0,030 | [-0,032; 0,113] |
| personal_projects.name F1 | 0,759 | 0,966 | **0,207** | [0,057; 0,369] |
| skills F1 | 0,735 | 0,836 | **0,101** | [0,034; 0,176] |
| skills_canonical F1 | 0,805 | 0,904 | **0,098** | [0,040; 0,160] |
| certificates F1 | 0,250 | 0,421 | **0,171** | [0,038; 0,433] |
| honours F1 | 0,121 | 0,485 | 0,364 | [-0,036; 0,764] |
| languages F1 | 0,384 | 0,565 | **0,182** | [0,043; 0,311] |
| F1 trung bình (macro) | 0,592 | 0,746 | **0,154** | [0,075; 0,229] |
| full_name Acc | 0,967 | 1,000 | 0,033 | [0,000; 0,100] |
| email Acc | 0,966 | 0,966 | 0,000 | [0,000; 0,000] |
| phone Acc | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| github_url Acc | 0,944 | 0,889 | -0,056 | [-0,188; 0,000] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | Gốc | v4 | Chênh | KTC 95% |
|---|---:|---:|---:|---|
| valid_rate | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| hallucination_rate | 0,004 | 0,000 | -0,004 | [-0,012; 0,000] |
| experience.company F1 | 0,725 | 0,868 | 0,143 | [-0,035; 0,314] |
| experience.job_title F1 | 0,930 | 0,952 | 0,022 | [-0,060; 0,125] |
| education.school F1 | 0,937 | 0,968 | 0,030 | [-0,032; 0,113] |
| personal_projects.name F1 | 0,759 | 0,966 | **0,207** | [0,057; 0,369] |
| skills F1 | 0,762 | 0,844 | **0,082** | [0,023; 0,147] |
| skills_canonical F1 | 0,822 | 0,912 | **0,090** | [0,041; 0,147] |
| certificates F1 | 0,267 | 0,421 | **0,154** | [0,029; 0,406] |
| honours F1 | 0,129 | 0,485 | 0,356 | [-0,078; 0,764] |
| languages F1 | 0,622 | 0,591 | -0,031 | [-0,167; 0,085] |
| F1 trung bình (macro) | 0,641 | 0,762 | **0,120** | [0,024; 0,212] |
| full_name Acc | 0,967 | 1,000 | 0,033 | [0,000; 0,100] |
| email Acc | 0,966 | 0,966 | 0,000 | [0,000; 0,000] |
| phone Acc | 1,000 | 1,000 | 0,000 | [0,000; 0,000] |
| github_url Acc | 0,944 | 0,889 | -0,056 | [-0,188; 0,000] |

| Vận hành | Gốc | v4 |
|---|---:|---:|
| latency_mean_s | 5,81 | 4,07 |
| latency_p50_s | 4,60 | 3,14 |
| latency_p95_s | 14,18 | 8,48 |
| output_tokens_mean | 1206,23 | 918,57 |
| truncated_or_looped | 2 | 3 |
| failed | 0 | 0 |

## Lưu ý khi dùng trong quyển

- Chỉ kết luận từ CV chưa thấy. Nhóm `bot_unseen` dùng nhãn do công cụ gán, không phải nhãn người rà soát.
- Văn bản là bản đã trích của từng PDF; phần lớn CV 057–210 là ảnh đã OCR. Phép đo không đánh giá bước OCR.
- Một phần CV nhóm bot đã được ẩn danh (thay tên, email, số điện thoại) cả trong văn bản lẫn nhãn.
- Mô hình gốc dùng lời nhắc vốn dùng để huấn luyện v4, không có ví dụ mẫu (zero-shot).
- JSON được sửa lỗi cú pháp bằng json-repair trước khi chấm, như khi phục vụ thật.
- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra: đầu ra rỗng hoặc hỏng không bị tính, nên đọc cùng `valid_rate` và F1.
