# So sánh mô hình gốc, v4 và v7

- Môi trường: {'gpu': 'NVIDIA GeForce RTX 3090', 'driver': '610.43.02', 'llama_cpp_python': '0.3.38', 'mode': 'docker', 'date': '2026-12-04', 'base_sha256': '9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234', 'v7aug_sha256': 'b729b58dab7810a15bc3a15fcc8f83077f4d3c0722b5bbee9ef1d8ba1ad91627', 'v7aug2_sha256': '3b1de06e868fd8a22f54d99ac6b70c46ef0a9f29341a07407ecf9c5233b19ca3', 'cases_sha256': 'bef693653488e360e425923c535d3f1daa10dde70af75d299c43b2a66d136a5b', 'max_new_tokens': 4096, 'n_ctx': 12288}
- CV chưa thấy, nhãn đã rà soát: 34 CV; đầu vào là bản đã ẩn danh.
- v7 dùng prompt v7; base/v4 dùng prompt của v4. Cùng llama.cpp Q4_K_M, giải mã tham lam.
- Nhãn v7 do gpt-6.1-terra gán và Claude rà soát; nhãn test là nhãn đã rà soát của bộ cũ. Quy ước có thể khác nhãn v7 ở giải thưởng/chứng chỉ/ngoại ngữ.
- Khoảng tin cậy 95%: bootstrap ghép cặp 2000 lần, seed 20261130. In đậm khi khoảng không chứa 0.
- `hallucination_rate` chỉ tính trên giá trị có trong đầu ra; đọc cùng `valid_rate` và F1.

### Đầu ra trực tiếp của mô hình (biến thể A)

| Chỉ số | base | v7aug | v7aug2 |
|---|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,055 | 0,000 | 0,004 |
| experience.company F1 | 0,612 | 0,692 | 0,708 |
| experience.job_title F1 | 0,902 | 0,971 | 0,970 |
| education.school F1 | 0,971 | 0,941 | 0,955 |
| personal_projects.name F1 | 0,841 | 0,886 | 0,926 |
| skills F1 | 0,782 | 0,855 | 0,872 |
| skills_canonical F1 | 0,833 | 0,882 | 0,905 |
| certificates F1 | 0,308 | 0,722 | 0,421 |
| honours F1 | 0,000 | 0,353 | 0,375 |
| languages F1 | 0,556 | 0,694 | 0,764 |
| F1 trung bình (macro) | 0,621 | 0,764 | 0,749 |
| full_name Acc | 0,885 | 0,962 | 0,962 |
| email Acc | 0,897 | 0,931 | 0,931 |
| phone Acc | 1,000 | 1,000 | 1,000 |
| github_url Acc | 0,895 | 0,842 | 0,842 |

| Chỉ số | v7aug-base | v7aug2-base | v7aug2-v7aug |
|---|---:|---:|---:|
| valid_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| hallucination_rate | **-0,055 [-0,094; -0,023]** | **-0,051 [-0,089; -0,017]** | 0,004 [0,000; 0,014] |
| experience.company F1 | 0,081 [-0,186; 0,346] | 0,097 [-0,195; 0,395] | 0,016 [-0,094; 0,127] |
| experience.job_title F1 | 0,069 [-0,010; 0,159] | 0,068 [-0,013; 0,159] | -0,002 [-0,010; 0,000] |
| education.school F1 | -0,029 [-0,102; 0,029] | -0,015 [-0,091; 0,059] | 0,014 [0,000; 0,046] |
| personal_projects.name F1 | 0,045 [-0,060; 0,167] | 0,085 [-0,025; 0,222] | 0,040 [-0,027; 0,121] |
| skills F1 | **0,072 [0,043; 0,101]** | **0,089 [0,059; 0,118]** | 0,017 [-0,003; 0,041] |
| skills_canonical F1 | **0,048 [0,018; 0,079]** | **0,071 [0,042; 0,102]** | **0,023 [0,003; 0,053]** |
| certificates F1 | 0,415 [-0,087; 0,889] | 0,113 [-0,167; 0,667] | -0,301 [-0,679; 0,143] |
| honours F1 | 0,353 [0,000; 0,750] | 0,375 [0,000; 0,783] | 0,022 [0,000; 0,050] |
| languages F1 | **0,139 [0,011; 0,276]** | **0,208 [0,003; 0,437]** | 0,069 [-0,098; 0,253] |
| F1 trung bình (macro) | **0,143 [0,037; 0,242]** | **0,128 [0,022; 0,249]** | -0,016 [-0,080; 0,057] |
| full_name Acc | 0,077 [-0,074; 0,238] | 0,077 [-0,074; 0,238] | 0,000 [0,000; 0,000] |
| email Acc | 0,034 [0,000; 0,107] | 0,034 [-0,074; 0,161] | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| github_url Acc | -0,053 [-0,250; 0,125] | -0,053 [-0,250; 0,125] | 0,000 [0,000; 0,000] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | base | v7aug | v7aug2 |
|---|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,000 | 0,000 | 0,000 |
| experience.company F1 | 0,897 | 0,809 | 0,766 |
| experience.job_title F1 | 0,958 | 0,973 | 1,000 |
| education.school F1 | 0,971 | 0,941 | 0,955 |
| personal_projects.name F1 | 0,843 | 0,901 | 0,926 |
| skills F1 | 0,801 | 0,862 | 0,879 |
| skills_canonical F1 | 0,830 | 0,881 | 0,904 |
| certificates F1 | 0,308 | 0,722 | 0,421 |
| honours F1 | 0,000 | 0,353 | 0,375 |
| languages F1 | 0,877 | 0,725 | 0,764 |
| F1 trung bình (macro) | 0,707 | 0,786 | 0,761 |
| full_name Acc | 0,923 | 0,962 | 0,962 |
| email Acc | 0,897 | 0,931 | 0,931 |
| phone Acc | 0,964 | 0,964 | 0,964 |
| github_url Acc | 0,895 | 0,842 | 0,842 |

| Chỉ số | v7aug-base | v7aug2-base | v7aug2-v7aug |
|---|---:|---:|---:|
| valid_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| hallucination_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| experience.company F1 | -0,088 [-0,278; 0,133] | -0,131 [-0,330; 0,103] | -0,043 [-0,149; 0,038] |
| experience.job_title F1 | 0,015 [-0,070; 0,079] | 0,042 [0,000; 0,094] | 0,027 [0,000; 0,097] |
| education.school F1 | -0,029 [-0,102; 0,029] | -0,015 [-0,091; 0,059] | 0,014 [0,000; 0,046] |
| personal_projects.name F1 | 0,058 [-0,031; 0,168] | 0,083 [-0,025; 0,212] | 0,026 [-0,040; 0,097] |
| skills F1 | **0,061 [0,033; 0,090]** | **0,079 [0,046; 0,111]** | 0,017 [-0,001; 0,044] |
| skills_canonical F1 | **0,050 [0,021; 0,079]** | **0,074 [0,045; 0,106]** | **0,024 [0,003; 0,056]** |
| certificates F1 | 0,415 [-0,087; 0,889] | 0,113 [-0,167; 0,667] | -0,301 [-0,679; 0,143] |
| honours F1 | 0,353 [0,000; 0,750] | 0,375 [0,000; 0,783] | 0,022 [0,000; 0,050] |
| languages F1 | -0,153 [-0,353; 0,047] | -0,114 [-0,336; 0,088] | 0,039 [-0,128; 0,215] |
| F1 trung bình (macro) | 0,079 [-0,032; 0,183] | 0,054 [-0,045; 0,173] | -0,025 [-0,086; 0,043] |
| full_name Acc | 0,038 [-0,087; 0,174] | 0,038 [-0,087; 0,174] | 0,000 [0,000; 0,000] |
| email Acc | 0,034 [0,000; 0,107] | 0,034 [-0,074; 0,161] | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| github_url Acc | -0,053 [-0,250; 0,125] | -0,053 [-0,250; 0,125] | 0,000 [0,000; 0,000] |

### Vận hành

| Vận hành | base | v7aug | v7aug2 |
|---|---:|---:|---:|
| latency_mean_s | 4,91 | 3,98 | 3,27 |
| latency_p50_s | 4,17 | 2,71 | 2,73 |
| latency_p95_s | 13,27 | 10,47 | 7,43 |
| output_tokens_mean | 1056,26 | 879,82 | 751,38 |
| truncated_or_looped | 0 | 1 | 1 |
| failed | 0 | 0 | 0 |
