# So sánh mô hình gốc, v4 và v7

- Môi trường: chưa ghi
- CV chưa thấy, nhãn đã rà soát: 50 CV; đầu vào là bản đã ẩn danh.
- v7 dùng prompt v7; base/v4 dùng prompt của v4. Cùng llama.cpp Q4_K_M, giải mã tham lam.
- Nhãn v7 do gpt-6.1-terra gán và Claude rà soát; nhãn test là nhãn đã rà soát của bộ cũ. Quy ước có thể khác nhãn v7 ở giải thưởng/chứng chỉ/ngoại ngữ.
- Khoảng tin cậy 95%: bootstrap ghép cặp 2000 lần, seed 20261130. In đậm khi khoảng không chứa 0.
- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra; đọc cùng `valid_rate` và F1.

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | base | v8 |
|---|---:|---:|
| valid_rate | 1,000 | 1,000 |
| hallucination_rate | 0,076 | 0,003 |
| experience.company F1 | 0,560 | 0,845 |
| experience.job_title F1 | 0,912 | 0,963 |
| education.school F1 | 0,948 | 0,925 |
| personal_projects.name F1 | 0,771 | 0,861 |
| skills F1 | 0,780 | 0,927 |
| skills_canonical F1 | 0,836 | 0,948 |
| certificates F1 | 0,185 | 0,340 |
| honours F1 | 0,140 | 0,486 |
| languages F1 | 0,603 | 0,945 |
| F1 trung bình (macro) | 0,612 | 0,787 |
| full_name Acc | 0,970 | 0,970 |
| email Acc | 0,917 | 0,972 |
| phone Acc | 0,970 | 1,000 |
| github_url Acc | 0,957 | 0,957 |

| Chỉ số | v8-base |
|---|---:|
| valid_rate | 0,000 [0,000; 0,000] |
| hallucination_rate | **-0,073 [-0,109; -0,041]** |
| experience.company F1 | **0,285 [0,090; 0,472]** |
| experience.job_title F1 | 0,051 [-0,004; 0,114] |
| education.school F1 | -0,024 [-0,102; 0,042] |
| personal_projects.name F1 | 0,090 [-0,012; 0,198] |
| skills F1 | **0,147 [0,103; 0,197]** |
| skills_canonical F1 | **0,111 [0,071; 0,159]** |
| certificates F1 | 0,154 [-0,002; 0,412] |
| honours F1 | **0,347 [0,017; 0,625]** |
| languages F1 | **0,342 [0,231; 0,457]** |
| F1 trung bình (macro) | **0,174 [0,124; 0,233]** |
| full_name Acc | 0,000 [0,000; 0,000] |
| email Acc | 0,056 [0,000; 0,143] |
| phone Acc | 0,030 [0,000; 0,103] |
| github_url Acc | 0,000 [-0,125; 0,125] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | base | v8 |
|---|---:|---:|
| valid_rate | 1,000 | 1,000 |
| hallucination_rate | 0,003 | 0,000 |
| experience.company F1 | 0,725 | 0,866 |
| experience.job_title F1 | 0,931 | 0,962 |
| education.school F1 | 0,958 | 0,925 |
| personal_projects.name F1 | 0,779 | 0,861 |
| skills F1 | 0,811 | 0,941 |
| skills_canonical F1 | 0,839 | 0,949 |
| certificates F1 | 0,185 | 0,340 |
| honours F1 | 0,143 | 0,486 |
| languages F1 | 0,880 | 0,945 |
| F1 trung bình (macro) | 0,677 | 0,791 |
| full_name Acc | 0,970 | 0,970 |
| email Acc | 0,917 | 0,972 |
| phone Acc | 0,970 | 1,000 |
| github_url Acc | 0,957 | 0,957 |

| Chỉ số | v8-base |
|---|---:|
| valid_rate | 0,000 [0,000; 0,000] |
| hallucination_rate | -0,003 [-0,008; 0,000] |
| experience.company F1 | 0,140 [-0,003; 0,305] |
| experience.job_title F1 | 0,031 [-0,047; 0,101] |
| education.school F1 | -0,034 [-0,110; 0,031] |
| personal_projects.name F1 | 0,082 [-0,017; 0,185] |
| skills F1 | **0,131 [0,087; 0,179]** |
| skills_canonical F1 | **0,110 [0,070; 0,155]** |
| certificates F1 | 0,154 [-0,002; 0,412] |
| honours F1 | **0,344 [0,012; 0,618]** |
| languages F1 | **0,065 [0,005; 0,138]** |
| F1 trung bình (macro) | **0,114 [0,067; 0,170]** |
| full_name Acc | 0,000 [0,000; 0,000] |
| email Acc | 0,056 [0,000; 0,143] |
| phone Acc | 0,030 [0,000; 0,103] |
| github_url Acc | 0,000 [-0,125; 0,125] |

### Vận hành

| Vận hành | base | v8 |
|---|---:|---:|
| latency_mean_s | 4,93 | 4,62 |
| latency_p50_s | 4,43 | 3,40 |
| latency_p95_s | 10,16 | 7,53 |
| output_tokens_mean | 1079,02 | 945,36 |
| truncated_or_looped | 0 | 2 |
| failed | 0 | 0 |
