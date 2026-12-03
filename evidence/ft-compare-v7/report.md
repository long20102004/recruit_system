# So sánh mô hình gốc, v4 và v7

- Môi trường: {'gpu': 'NVIDIA GeForce RTX 3090', 'driver': '610.43.02', 'llama_cpp_python': '0.3.38', 'mode': 'docker', 'date': '2026-12-04', 'cases_sha256': 'bef693653488e360e425923c535d3f1daa10dde70af75d299c43b2a66d136a5b', 'base_sha256': '9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234', 'v4_sha256': '03c6b0c3294ec1d32b00ef9ed975df2741763550cbba915c0f8f7db15aa6ed7c', 'v7real_sha256': '4e4b71643f3dfdb8fa3cc3563c718ab2440511b3988527acaf179f0ecf522cfb', 'v7aug_sha256': '18379057900f35c5f5f4f080919d23f7d4ff87711f3e89f635abde49bdc3b1a9'}
- CV chưa thấy, nhãn đã rà soát: 34 CV; đầu vào là bản đã ẩn danh.
- v7 dùng prompt v7; base/v4 dùng prompt của v4. Cùng llama.cpp Q4_K_M, giải mã tham lam.
- Nhãn v7 do gpt-6.1-terra gán và Claude rà soát; nhãn test là nhãn đã rà soát của bộ cũ. Quy ước có thể khác nhãn v7 ở giải thưởng/chứng chỉ/ngoại ngữ.
- Khoảng tin cậy 95%: bootstrap ghép cặp 2000 lần, seed 20261130. In đậm khi khoảng không chứa 0.
- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra; đọc cùng `valid_rate` và F1.

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | base | v7aug |
|---|---:|---:|
| valid_rate | 1,000 | 1,000 |
| hallucination_rate | 0,056 | 0,004 |
| experience.company F1 | 0,628 | 0,667 |
| experience.job_title F1 | 0,885 | 0,941 |
| education.school F1 | 0,971 | 0,928 |
| personal_projects.name F1 | 0,845 | 0,755 |
| skills F1 | 0,780 | 0,826 |
| skills_canonical F1 | 0,855 | 0,883 |
| certificates F1 | 0,457 | 0,258 |
| honours F1 | 0,000 | 0,667 |
| languages F1 | 0,575 | 0,787 |
| F1 trung bình (macro) | 0,642 | 0,729 |
| full_name Acc | 0,786 | 0,821 |
| email Acc | 0,897 | 0,897 |
| phone Acc | 1,000 | 1,000 |
| github_url Acc | 0,889 | 0,833 |

| Chỉ số | v7aug-base |
|---|---:|
| valid_rate | 0,000 [0,000; 0,000] |
| hallucination_rate | **-0,052 [-0,090; -0,018]** |
| experience.company F1 | 0,039 [-0,208; 0,287] |
| experience.job_title F1 | 0,057 [-0,023; 0,150] |
| education.school F1 | -0,043 [-0,128; 0,029] |
| personal_projects.name F1 | -0,089 [-0,228; 0,063] |
| skills F1 | **0,046 [0,014; 0,078]** |
| skills_canonical F1 | 0,028 [-0,013; 0,062] |
| certificates F1 | -0,199 [-0,632; 0,545] |
| honours F1 | **0,667 [0,167; 1,000]** |
| languages F1 | **0,212 [0,087; 0,336]** |
| F1 trung bình (macro) | 0,086 [-0,047; 0,231] |
| full_name Acc | 0,036 [-0,077; 0,161] |
| email Acc | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] |
| github_url Acc | -0,056 [-0,263; 0,133] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | base | v7aug |
|---|---:|---:|
| valid_rate | 1,000 | 1,000 |
| hallucination_rate | 0,000 | 0,000 |
| experience.company F1 | 0,852 | 0,667 |
| experience.job_title F1 | 0,958 | 0,970 |
| education.school F1 | 0,971 | 0,928 |
| personal_projects.name F1 | 0,845 | 0,755 |
| skills F1 | 0,800 | 0,838 |
| skills_canonical F1 | 0,854 | 0,884 |
| certificates F1 | 0,457 | 0,258 |
| honours F1 | 0,000 | 0,667 |
| languages F1 | 0,842 | 0,800 |
| F1 trung bình (macro) | 0,716 | 0,735 |
| full_name Acc | 0,821 | 0,821 |
| email Acc | 0,897 | 0,897 |
| phone Acc | 1,000 | 1,000 |
| github_url Acc | 0,889 | 0,833 |

| Chỉ số | v7aug-base |
|---|---:|
| valid_rate | 0,000 [0,000; 0,000] |
| hallucination_rate | 0,000 [0,000; 0,000] |
| experience.company F1 | -0,186 [-0,413; 0,040] |
| experience.job_title F1 | 0,011 [-0,081; 0,079] |
| education.school F1 | -0,043 [-0,128; 0,029] |
| personal_projects.name F1 | -0,089 [-0,228; 0,063] |
| skills F1 | **0,038 [0,005; 0,072]** |
| skills_canonical F1 | 0,030 [-0,010; 0,066] |
| certificates F1 | -0,199 [-0,632; 0,545] |
| honours F1 | **0,667 [0,167; 1,000]** |
| languages F1 | -0,042 [-0,203; 0,104] |
| F1 trung bình (macro) | 0,020 [-0,110; 0,169] |
| full_name Acc | 0,000 [-0,107; 0,103] |
| email Acc | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] |
| github_url Acc | -0,056 [-0,263; 0,133] |

### Vận hành

| Vận hành | base | v7aug |
|---|---:|---:|
| latency_mean_s | 4,85 | 3,61 |
| latency_p50_s | 4,29 | 2,84 |
| latency_p95_s | 12,72 | 9,21 |
| output_tokens_mean | 1038,21 | 794,47 |
| truncated_or_looped | 2 | 2 |
| failed | 0 | 0 |
