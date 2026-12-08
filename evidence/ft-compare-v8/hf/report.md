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
| valid_rate | 0,880 | 1,000 |
| hallucination_rate | 0,041 | 0,006 |
| experience.company F1 | 0,488 | 0,914 |
| experience.job_title F1 | 0,897 | 0,967 |
| education.school F1 | 0,889 | 0,957 |
| personal_projects.name F1 | 0,646 | 0,955 |
| skills F1 | 0,627 | 0,923 |
| skills_canonical F1 | 0,689 | 0,935 |
| certificates F1 | 0,308 | 0,571 |
| honours F1 | 0,200 | 0,588 |
| languages F1 | 0,743 | 0,941 |
| F1 trung bình (macro) | 0,600 | 0,852 |
| full_name Acc | 0,879 | 0,970 |
| email Acc | 0,806 | 0,972 |
| phone Acc | 0,788 | 1,000 |
| github_url Acc | 0,826 | 0,957 |

| Chỉ số | v8-base |
|---|---:|
| valid_rate | **0,120 [0,040; 0,220]** |
| hallucination_rate | **-0,035 [-0,057; -0,017]** |
| experience.company F1 | **0,426 [0,272; 0,595]** |
| experience.job_title F1 | 0,070 [-0,057; 0,191] |
| education.school F1 | 0,068 [-0,023; 0,167] |
| personal_projects.name F1 | **0,308 [0,174; 0,447]** |
| skills F1 | **0,296 [0,225; 0,378]** |
| skills_canonical F1 | **0,246 [0,172; 0,328]** |
| certificates F1 | **0,264 [0,113; 0,485]** |
| honours F1 | **0,388 [0,052; 0,710]** |
| languages F1 | **0,198 [0,093; 0,323]** |
| F1 trung bình (macro) | **0,252 [0,199; 0,315]** |
| full_name Acc | 0,091 [0,000; 0,206] |
| email Acc | **0,167 [0,057; 0,297]** |
| phone Acc | **0,212 [0,086; 0,361]** |
| github_url Acc | 0,130 [0,000; 0,280] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | base | v8 |
|---|---:|---:|
| valid_rate | 0,880 | 1,000 |
| hallucination_rate | 0,003 | 0,006 |
| experience.company F1 | 0,674 | 0,928 |
| experience.job_title F1 | 0,923 | 0,967 |
| education.school F1 | 0,889 | 0,957 |
| personal_projects.name F1 | 0,680 | 0,950 |
| skills F1 | 0,680 | 0,926 |
| skills_canonical F1 | 0,716 | 0,939 |
| certificates F1 | 0,333 | 0,571 |
| honours F1 | 0,200 | 0,588 |
| languages F1 | 0,867 | 0,941 |
| F1 trung bình (macro) | 0,656 | 0,854 |
| full_name Acc | 0,879 | 0,970 |
| email Acc | 0,806 | 0,972 |
| phone Acc | 0,788 | 1,000 |
| github_url Acc | 0,826 | 0,957 |

| Chỉ số | v8-base |
|---|---:|
| valid_rate | **0,120 [0,040; 0,220]** |
| hallucination_rate | 0,003 [-0,001; 0,010] |
| experience.company F1 | **0,253 [0,107; 0,415]** |
| experience.job_title F1 | 0,044 [-0,092; 0,176] |
| education.school F1 | 0,068 [-0,023; 0,167] |
| personal_projects.name F1 | **0,270 [0,139; 0,407]** |
| skills F1 | **0,246 [0,178; 0,329]** |
| skills_canonical F1 | **0,222 [0,153; 0,304]** |
| certificates F1 | **0,238 [0,075; 0,460]** |
| honours F1 | **0,388 [0,052; 0,710]** |
| languages F1 | **0,075 [0,004; 0,165]** |
| F1 trung bình (macro) | **0,198 [0,140; 0,263]** |
| full_name Acc | 0,091 [0,000; 0,206] |
| email Acc | **0,167 [0,057; 0,297]** |
| phone Acc | **0,212 [0,086; 0,361]** |
| github_url Acc | 0,130 [0,000; 0,280] |

### Vận hành

| Vận hành | base | v8 |
|---|---:|---:|
| latency_mean_s | 10,08 | 8,86 |
| latency_p50_s | 8,48 | 6,29 |
| latency_p95_s | 19,34 | 21,68 |
| output_tokens_mean | 982,28 | 770,20 |
| truncated_or_looped | 0 | 0 |
| failed | 6 | 0 |
