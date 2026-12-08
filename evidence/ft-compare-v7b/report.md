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
| experience.company F1 | 0,628 | 0,717 | 0,735 |
| experience.job_title F1 | 0,885 | 0,944 | 0,970 |
| education.school F1 | 0,971 | 0,941 | 0,955 |
| personal_projects.name F1 | 0,859 | 0,852 | 0,916 |
| skills F1 | 0,779 | 0,840 | 0,842 |
| skills_canonical F1 | 0,854 | 0,894 | 0,902 |
| certificates F1 | 0,444 | 0,242 | 0,629 |
| honours F1 | 0,000 | 0,444 | 0,588 |
| languages F1 | 0,556 | 0,694 | 0,727 |
| F1 trung bình (macro) | 0,640 | 0,709 | 0,795 |
| full_name Acc | 0,786 | 0,821 | 0,821 |
| email Acc | 0,897 | 0,931 | 0,931 |
| phone Acc | 1,000 | 1,000 | 1,000 |
| github_url Acc | 0,889 | 0,833 | 0,833 |

| Chỉ số | v7aug-base | v7aug2-base | v7aug2-v7aug |
|---|---:|---:|---:|
| valid_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| hallucination_rate | **-0,055 [-0,094; -0,023]** | **-0,051 [-0,089; -0,017]** | 0,004 [0,000; 0,014] |
| experience.company F1 | 0,089 [-0,171; 0,351] | 0,107 [-0,184; 0,402] | 0,018 [-0,091; 0,130] |
| experience.job_title F1 | 0,060 [-0,017; 0,151] | 0,085 [-0,003; 0,182] | 0,025 [-0,007; 0,097] |
| education.school F1 | -0,029 [-0,102; 0,029] | -0,015 [-0,091; 0,059] | 0,014 [0,000; 0,046] |
| personal_projects.name F1 | -0,007 [-0,107; 0,106] | 0,057 [-0,041; 0,183] | 0,065 [-0,003; 0,145] |
| skills F1 | **0,061 [0,029; 0,092]** | **0,063 [0,026; 0,097]** | 0,002 [-0,023; 0,024] |
| skills_canonical F1 | **0,041 [0,010; 0,071]** | **0,049 [0,017; 0,082]** | 0,008 [-0,005; 0,023] |
| certificates F1 | -0,202 [-0,610; 0,471] | 0,184 [-0,018; 0,588] | 0,386 [-0,016; 0,721] |
| honours F1 | 0,444 [0,000; 0,889] | **0,588 [0,105; 0,900]** | 0,144 [0,000; 0,365] |
| languages F1 | **0,139 [0,011; 0,281]** | 0,172 [-0,031; 0,378] | 0,033 [-0,140; 0,213] |
| F1 trung bình (macro) | 0,069 [-0,041; 0,202] | **0,155 [0,056; 0,267]** | **0,086 [0,021; 0,141]** |
| full_name Acc | 0,036 [-0,077; 0,161] | 0,036 [-0,077; 0,161] | 0,000 [0,000; 0,000] |
| email Acc | 0,034 [0,000; 0,107] | 0,034 [-0,074; 0,161] | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| github_url Acc | -0,056 [-0,263; 0,133] | -0,056 [-0,263; 0,133] | 0,000 [0,000; 0,000] |

### Sau tầng hậu kiểm (biến thể B)

| Chỉ số | base | v7aug | v7aug2 |
|---|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,000 | 0,000 | 0,000 |
| experience.company F1 | 0,881 | 0,792 | 0,750 |
| experience.job_title F1 | 0,958 | 0,973 | 1,000 |
| education.school F1 | 0,971 | 0,941 | 0,955 |
| personal_projects.name F1 | 0,861 | 0,866 | 0,916 |
| skills F1 | 0,798 | 0,849 | 0,851 |
| skills_canonical F1 | 0,851 | 0,895 | 0,903 |
| certificates F1 | 0,444 | 0,242 | 0,629 |
| honours F1 | 0,000 | 0,444 | 0,588 |
| languages F1 | 0,842 | 0,725 | 0,727 |
| F1 trung bình (macro) | 0,719 | 0,729 | 0,802 |
| full_name Acc | 0,821 | 0,821 | 0,821 |
| email Acc | 0,897 | 0,931 | 0,931 |
| phone Acc | 1,000 | 1,000 | 1,000 |
| github_url Acc | 0,889 | 0,833 | 0,833 |

| Chỉ số | v7aug-base | v7aug2-base | v7aug2-v7aug |
|---|---:|---:|---:|
| valid_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| hallucination_rate | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| experience.company F1 | -0,090 [-0,277; 0,118] | -0,131 [-0,327; 0,096] | -0,042 [-0,147; 0,037] |
| experience.job_title F1 | 0,015 [-0,070; 0,079] | 0,042 [0,000; 0,094] | 0,027 [0,000; 0,097] |
| education.school F1 | -0,029 [-0,102; 0,029] | -0,015 [-0,091; 0,059] | 0,014 [0,000; 0,046] |
| personal_projects.name F1 | 0,006 [-0,085; 0,115] | 0,056 [-0,042; 0,177] | 0,050 [-0,013; 0,124] |
| skills F1 | **0,051 [0,021; 0,082]** | **0,053 [0,019; 0,089]** | 0,002 [-0,020; 0,023] |
| skills_canonical F1 | **0,044 [0,014; 0,073]** | **0,052 [0,022; 0,084]** | 0,008 [-0,004; 0,023] |
| certificates F1 | -0,202 [-0,610; 0,471] | 0,184 [-0,018; 0,588] | 0,386 [-0,016; 0,721] |
| honours F1 | 0,444 [0,000; 0,889] | **0,588 [0,105; 0,900]** | 0,144 [0,000; 0,365] |
| languages F1 | -0,117 [-0,319; 0,088] | -0,115 [-0,330; 0,083] | 0,003 [-0,170; 0,175] |
| F1 trung bình (macro) | 0,010 [-0,098; 0,139] | 0,083 [-0,011; 0,186] | **0,073 [0,009; 0,129]** |
| full_name Acc | 0,000 [-0,107; 0,103] | 0,000 [-0,107; 0,103] | 0,000 [0,000; 0,000] |
| email Acc | 0,034 [0,000; 0,107] | 0,034 [-0,074; 0,161] | 0,000 [-0,100; 0,100] |
| phone Acc | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] | 0,000 [0,000; 0,000] |
| github_url Acc | -0,056 [-0,263; 0,133] | -0,056 [-0,263; 0,133] | 0,000 [0,000; 0,000] |

### Vận hành

| Vận hành | base | v7aug | v7aug2 |
|---|---:|---:|---:|
| latency_mean_s | 4,91 | 3,98 | 3,27 |
| latency_p50_s | 4,17 | 2,71 | 2,73 |
| latency_p95_s | 13,27 | 10,47 | 7,43 |
| output_tokens_mean | 1056,26 | 879,82 | 751,38 |
| truncated_or_looped | 0 | 1 | 1 |
| failed | 0 | 0 | 0 |
