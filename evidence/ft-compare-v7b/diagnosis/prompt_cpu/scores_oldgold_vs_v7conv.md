# Chấm nhãn cũ và v7conv

- Bootstrap ghép cặp theo CV, 2000 vòng, seed 20261130; CI95 cho **chênh lệch**.
- Cùng predictions/text cho hai nhãn; A/B dùng nguyên VARIANTS và score_sample/get_kb.
- Đối chiếu report cũ: `{'status': 'unavailable', 'path': '/tmp/claude-1000/s/924694417445/scratchpad/report.md'}`.

## old, A (n=34)

| Chỉ số | base_gpu | base_v4p_cpu | base_v7p_cpu | v7aug2 |
|---|---:|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,055 | 0,061 | 0,066 | 0,004 |
| experience.company F1 | 0,628 | 0,628 | 0,587 | 0,735 |
| experience.job_title F1 | 0,885 | 0,885 | 0,923 | 0,970 |
| education.school F1 | 0,971 | 0,971 | 0,901 | 0,955 |
| personal_projects.name F1 | 0,859 | 0,800 | 0,863 | 0,916 |
| skills F1 | 0,779 | 0,763 | 0,768 | 0,842 |
| skills_canonical F1 | 0,854 | 0,847 | 0,855 | 0,902 |
| certificates F1 | 0,444 | 0,381 | 0,195 | 0,629 |
| honours F1 | 0,000 | 0,071 | 0,118 | 0,588 |
| languages F1 | 0,556 | 0,505 | 0,610 | 0,727 |
| F1 trung bình (macro) | 0,640 | 0,625 | 0,621 | 0,795 |
| full_name Acc | 0,786 | 0,786 | 0,786 | 0,821 |
| email Acc | 0,897 | 0,931 | 0,931 | 0,931 |
| phone Acc | 1,000 | 0,963 | 0,963 | 1,000 |
| github_url Acc | 0,889 | 0,833 | 0,889 | 0,833 |

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| base_v4p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | hallucination_rate | 0,005 | [-0,007; 0,018] |
| base_v4p_cpu-base_gpu | experience.company F1 | 0,000 | [-0,021; 0,021] |
| base_v4p_cpu-base_gpu | experience.job_title F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | education.school F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | personal_projects.name F1 | -0,059 | [-0,185; 0,011] |
| base_v4p_cpu-base_gpu | skills F1 | -0,016 | [-0,042; 0,005] |
| base_v4p_cpu-base_gpu | skills_canonical F1 | -0,007 | [-0,024; 0,009] |
| base_v4p_cpu-base_gpu | certificates F1 | -0,063 | [-0,148; 0,000] |
| base_v4p_cpu-base_gpu | honours F1 | 0,071 | [0,000; 0,240] |
| base_v4p_cpu-base_gpu | languages F1 | -0,051 | [-0,120; 0,025] |
| base_v4p_cpu-base_gpu | F1 trung bình (macro) | -0,015 | [-0,037; 0,014] |
| base_v4p_cpu-base_gpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v4p_cpu-base_gpu | phone Acc | -0,037 | [-0,120; 0,000] |
| base_v4p_cpu-base_gpu | github_url Acc | -0,056 | [-0,188; 0,000] |
| base_v7p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | hallucination_rate | 0,010 | [-0,029; 0,057] |
| base_v7p_cpu-base_gpu | experience.company F1 | -0,041 | [-0,087; -0,006] |
| base_v7p_cpu-base_gpu | experience.job_title F1 | 0,038 | [0,000; 0,094] |
| base_v7p_cpu-base_gpu | education.school F1 | -0,069 | [-0,147; 0,000] |
| base_v7p_cpu-base_gpu | personal_projects.name F1 | 0,004 | [-0,037; 0,043] |
| base_v7p_cpu-base_gpu | skills F1 | -0,012 | [-0,039; 0,016] |
| base_v7p_cpu-base_gpu | skills_canonical F1 | 0,001 | [-0,023; 0,026] |
| base_v7p_cpu-base_gpu | certificates F1 | -0,249 | [-0,438; 0,033] |
| base_v7p_cpu-base_gpu | honours F1 | 0,118 | [0,000; 0,400] |
| base_v7p_cpu-base_gpu | languages F1 | 0,054 | [-0,055; 0,167] |
| base_v7p_cpu-base_gpu | F1 trung bình (macro) | -0,020 | [-0,056; 0,037] |
| base_v7p_cpu-base_gpu | full_name Acc | 0,000 | [-0,103; 0,107] |
| base_v7p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v7p_cpu-base_gpu | phone Acc | -0,037 | [-0,120; 0,000] |
| base_v7p_cpu-base_gpu | github_url Acc | 0,000 | [-0,158; 0,167] |
| v7aug2-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | hallucination_rate | -0,051 | [-0,089; -0,017] |
| v7aug2-base_gpu | experience.company F1 | 0,107 | [-0,184; 0,402] |
| v7aug2-base_gpu | experience.job_title F1 | 0,085 | [-0,003; 0,182] |
| v7aug2-base_gpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_gpu | personal_projects.name F1 | 0,057 | [-0,041; 0,183] |
| v7aug2-base_gpu | skills F1 | 0,063 | [0,026; 0,097] |
| v7aug2-base_gpu | skills_canonical F1 | 0,049 | [0,017; 0,082] |
| v7aug2-base_gpu | certificates F1 | 0,184 | [-0,018; 0,588] |
| v7aug2-base_gpu | honours F1 | 0,588 | [0,105; 0,900] |
| v7aug2-base_gpu | languages F1 | 0,172 | [-0,031; 0,378] |
| v7aug2-base_gpu | F1 trung bình (macro) | 0,155 | [0,056; 0,267] |
| v7aug2-base_gpu | full_name Acc | 0,036 | [-0,077; 0,161] |
| v7aug2-base_gpu | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base_gpu | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | github_url Acc | -0,056 | [-0,263; 0,133] |
| base_v7p_cpu-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | hallucination_rate | 0,005 | [-0,032; 0,051] |
| base_v7p_cpu-base_v4p_cpu | experience.company F1 | -0,041 | [-0,087; -0,006] |
| base_v7p_cpu-base_v4p_cpu | experience.job_title F1 | 0,038 | [0,000; 0,094] |
| base_v7p_cpu-base_v4p_cpu | education.school F1 | -0,069 | [-0,147; 0,000] |
| base_v7p_cpu-base_v4p_cpu | personal_projects.name F1 | 0,062 | [-0,009; 0,185] |
| base_v7p_cpu-base_v4p_cpu | skills F1 | 0,005 | [-0,031; 0,040] |
| base_v7p_cpu-base_v4p_cpu | skills_canonical F1 | 0,008 | [-0,017; 0,033] |
| base_v7p_cpu-base_v4p_cpu | certificates F1 | -0,186 | [-0,356; 0,036] |
| base_v7p_cpu-base_v4p_cpu | honours F1 | 0,046 | [0,000; 0,175] |
| base_v7p_cpu-base_v4p_cpu | languages F1 | 0,105 | [0,017; 0,196] |
| base_v7p_cpu-base_v4p_cpu | F1 trung bình (macro) | -0,005 | [-0,034; 0,037] |
| base_v7p_cpu-base_v4p_cpu | full_name Acc | 0,000 | [-0,103; 0,107] |
| base_v7p_cpu-base_v4p_cpu | email Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | phone Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | github_url Acc | 0,056 | [-0,133; 0,250] |
| v7aug2-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | hallucination_rate | -0,056 | [-0,099; -0,020] |
| v7aug2-base_v4p_cpu | experience.company F1 | 0,107 | [-0,183; 0,402] |
| v7aug2-base_v4p_cpu | experience.job_title F1 | 0,085 | [-0,003; 0,182] |
| v7aug2-base_v4p_cpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_v4p_cpu | personal_projects.name F1 | 0,116 | [-0,008; 0,266] |
| v7aug2-base_v4p_cpu | skills F1 | 0,079 | [0,034; 0,118] |
| v7aug2-base_v4p_cpu | skills_canonical F1 | 0,056 | [0,017; 0,094] |
| v7aug2-base_v4p_cpu | certificates F1 | 0,248 | [0,029; 0,602] |
| v7aug2-base_v4p_cpu | honours F1 | 0,517 | [0,061; 0,833] |
| v7aug2-base_v4p_cpu | languages F1 | 0,222 | [0,065; 0,396] |
| v7aug2-base_v4p_cpu | F1 trung bình (macro) | 0,170 | [0,073; 0,272] |
| v7aug2-base_v4p_cpu | full_name Acc | 0,036 | [-0,077; 0,161] |
| v7aug2-base_v4p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v4p_cpu | phone Acc | 0,037 | [0,000; 0,120] |
| v7aug2-base_v4p_cpu | github_url Acc | 0,000 | [-0,231; 0,222] |
| v7aug2-base_v7p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | hallucination_rate | -0,061 | [-0,106; -0,022] |
| v7aug2-base_v7p_cpu | experience.company F1 | 0,148 | [-0,147; 0,447] |
| v7aug2-base_v7p_cpu | experience.job_title F1 | 0,047 | [-0,030; 0,154] |
| v7aug2-base_v7p_cpu | education.school F1 | 0,054 | [0,013; 0,108] |
| v7aug2-base_v7p_cpu | personal_projects.name F1 | 0,054 | [-0,042; 0,176] |
| v7aug2-base_v7p_cpu | skills F1 | 0,074 | [0,030; 0,114] |
| v7aug2-base_v7p_cpu | skills_canonical F1 | 0,048 | [0,012; 0,080] |
| v7aug2-base_v7p_cpu | certificates F1 | 0,433 | [0,186; 0,669] |
| v7aug2-base_v7p_cpu | honours F1 | 0,471 | [0,000; 0,824] |
| v7aug2-base_v7p_cpu | languages F1 | 0,118 | [-0,054; 0,298] |
| v7aug2-base_v7p_cpu | F1 trung bình (macro) | 0,175 | [0,079; 0,264] |
| v7aug2-base_v7p_cpu | full_name Acc | 0,036 | [-0,080; 0,161] |
| v7aug2-base_v7p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v7p_cpu | phone Acc | 0,037 | [0,000; 0,120] |
| v7aug2-base_v7p_cpu | github_url Acc | -0,056 | [-0,188; 0,000] |

## old, B (n=34)

| Chỉ số | base_gpu | base_v4p_cpu | base_v7p_cpu | v7aug2 |
|---|---:|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,000 | 0,000 | 0,000 | 0,000 |
| experience.company F1 | 0,881 | 0,852 | 0,881 | 0,750 |
| experience.job_title F1 | 0,958 | 0,939 | 0,939 | 1,000 |
| education.school F1 | 0,971 | 0,971 | 0,914 | 0,955 |
| personal_projects.name F1 | 0,861 | 0,807 | 0,859 | 0,916 |
| skills F1 | 0,798 | 0,795 | 0,809 | 0,851 |
| skills_canonical F1 | 0,851 | 0,845 | 0,857 | 0,903 |
| certificates F1 | 0,444 | 0,390 | 0,208 | 0,629 |
| honours F1 | 0,000 | 0,083 | 0,133 | 0,588 |
| languages F1 | 0,842 | 0,716 | 0,727 | 0,727 |
| F1 trung bình (macro) | 0,719 | 0,694 | 0,684 | 0,802 |
| full_name Acc | 0,821 | 0,821 | 0,821 | 0,821 |
| email Acc | 0,897 | 0,931 | 0,931 | 0,931 |
| phone Acc | 1,000 | 0,963 | 0,963 | 1,000 |
| github_url Acc | 0,889 | 0,833 | 0,889 | 0,833 |

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| base_v4p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | experience.company F1 | -0,029 | [-0,114; 0,033] |
| base_v4p_cpu-base_gpu | experience.job_title F1 | -0,020 | [-0,073; 0,000] |
| base_v4p_cpu-base_gpu | education.school F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | personal_projects.name F1 | -0,053 | [-0,168; 0,011] |
| base_v4p_cpu-base_gpu | skills F1 | -0,003 | [-0,018; 0,014] |
| base_v4p_cpu-base_gpu | skills_canonical F1 | -0,006 | [-0,020; 0,009] |
| base_v4p_cpu-base_gpu | certificates F1 | -0,054 | [-0,143; 0,014] |
| base_v4p_cpu-base_gpu | honours F1 | 0,083 | [0,000; 0,308] |
| base_v4p_cpu-base_gpu | languages F1 | -0,126 | [-0,271; -0,013] |
| base_v4p_cpu-base_gpu | F1 trung bình (macro) | -0,025 | [-0,058; 0,017] |
| base_v4p_cpu-base_gpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v4p_cpu-base_gpu | phone Acc | -0,037 | [-0,120; 0,000] |
| base_v4p_cpu-base_gpu | github_url Acc | -0,056 | [-0,188; 0,000] |
| base_v7p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | experience.company F1 | 0,000 | [-0,129; 0,106] |
| base_v7p_cpu-base_gpu | experience.job_title F1 | -0,020 | [-0,073; 0,000] |
| base_v7p_cpu-base_gpu | education.school F1 | -0,056 | [-0,133; 0,014] |
| base_v7p_cpu-base_gpu | personal_projects.name F1 | -0,002 | [-0,041; 0,038] |
| base_v7p_cpu-base_gpu | skills F1 | 0,012 | [-0,008; 0,034] |
| base_v7p_cpu-base_gpu | skills_canonical F1 | 0,006 | [-0,014; 0,028] |
| base_v7p_cpu-base_gpu | certificates F1 | -0,237 | [-0,426; 0,038] |
| base_v7p_cpu-base_gpu | honours F1 | 0,133 | [0,000; 0,444] |
| base_v7p_cpu-base_gpu | languages F1 | -0,115 | [-0,323; 0,075] |
| base_v7p_cpu-base_gpu | F1 trung bình (macro) | -0,036 | [-0,081; 0,035] |
| base_v7p_cpu-base_gpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v7p_cpu-base_gpu | phone Acc | -0,037 | [-0,120; 0,000] |
| base_v7p_cpu-base_gpu | github_url Acc | 0,000 | [-0,158; 0,167] |
| v7aug2-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | experience.company F1 | -0,131 | [-0,327; 0,096] |
| v7aug2-base_gpu | experience.job_title F1 | 0,042 | [0,000; 0,094] |
| v7aug2-base_gpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_gpu | personal_projects.name F1 | 0,056 | [-0,042; 0,177] |
| v7aug2-base_gpu | skills F1 | 0,053 | [0,019; 0,089] |
| v7aug2-base_gpu | skills_canonical F1 | 0,052 | [0,022; 0,084] |
| v7aug2-base_gpu | certificates F1 | 0,184 | [-0,018; 0,588] |
| v7aug2-base_gpu | honours F1 | 0,588 | [0,105; 0,900] |
| v7aug2-base_gpu | languages F1 | -0,115 | [-0,330; 0,083] |
| v7aug2-base_gpu | F1 trung bình (macro) | 0,083 | [-0,011; 0,186] |
| v7aug2-base_gpu | full_name Acc | 0,000 | [-0,107; 0,103] |
| v7aug2-base_gpu | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base_gpu | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | github_url Acc | -0,056 | [-0,263; 0,133] |
| base_v7p_cpu-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | experience.company F1 | 0,029 | [-0,080; 0,148] |
| base_v7p_cpu-base_v4p_cpu | experience.job_title F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | education.school F1 | -0,056 | [-0,133; 0,014] |
| base_v7p_cpu-base_v4p_cpu | personal_projects.name F1 | 0,051 | [-0,016; 0,161] |
| base_v7p_cpu-base_v4p_cpu | skills F1 | 0,014 | [-0,006; 0,037] |
| base_v7p_cpu-base_v4p_cpu | skills_canonical F1 | 0,012 | [-0,008; 0,034] |
| base_v7p_cpu-base_v4p_cpu | certificates F1 | -0,182 | [-0,357; 0,040] |
| base_v7p_cpu-base_v4p_cpu | honours F1 | 0,050 | [0,000; 0,178] |
| base_v7p_cpu-base_v4p_cpu | languages F1 | 0,011 | [-0,102; 0,129] |
| base_v7p_cpu-base_v4p_cpu | F1 trung bình (macro) | -0,010 | [-0,044; 0,038] |
| base_v7p_cpu-base_v4p_cpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | email Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | phone Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | github_url Acc | 0,056 | [-0,133; 0,250] |
| v7aug2-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | experience.company F1 | -0,102 | [-0,307; 0,147] |
| v7aug2-base_v4p_cpu | experience.job_title F1 | 0,061 | [0,000; 0,127] |
| v7aug2-base_v4p_cpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_v4p_cpu | personal_projects.name F1 | 0,109 | [-0,013; 0,262] |
| v7aug2-base_v4p_cpu | skills F1 | 0,056 | [0,013; 0,097] |
| v7aug2-base_v4p_cpu | skills_canonical F1 | 0,058 | [0,022; 0,095] |
| v7aug2-base_v4p_cpu | certificates F1 | 0,238 | [0,020; 0,602] |
| v7aug2-base_v4p_cpu | honours F1 | 0,505 | [0,048; 0,824] |
| v7aug2-base_v4p_cpu | languages F1 | 0,011 | [-0,125; 0,156] |
| v7aug2-base_v4p_cpu | F1 trung bình (macro) | 0,108 | [0,022; 0,203] |
| v7aug2-base_v4p_cpu | full_name Acc | 0,000 | [-0,107; 0,103] |
| v7aug2-base_v4p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v4p_cpu | phone Acc | 0,037 | [0,000; 0,120] |
| v7aug2-base_v4p_cpu | github_url Acc | 0,000 | [-0,231; 0,222] |
| v7aug2-base_v7p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | experience.company F1 | -0,131 | [-0,330; 0,105] |
| v7aug2-base_v7p_cpu | experience.job_title F1 | 0,061 | [0,000; 0,127] |
| v7aug2-base_v7p_cpu | education.school F1 | 0,041 | [0,000; 0,089] |
| v7aug2-base_v7p_cpu | personal_projects.name F1 | 0,057 | [-0,035; 0,175] |
| v7aug2-base_v7p_cpu | skills F1 | 0,042 | [0,005; 0,075] |
| v7aug2-base_v7p_cpu | skills_canonical F1 | 0,046 | [0,013; 0,078] |
| v7aug2-base_v7p_cpu | certificates F1 | 0,421 | [0,176; 0,665] |
| v7aug2-base_v7p_cpu | honours F1 | 0,455 | [0,000; 0,817] |
| v7aug2-base_v7p_cpu | languages F1 | 0,000 | [-0,144; 0,139] |
| v7aug2-base_v7p_cpu | F1 trung bình (macro) | 0,118 | [0,040; 0,191] |
| v7aug2-base_v7p_cpu | full_name Acc | 0,000 | [-0,107; 0,103] |
| v7aug2-base_v7p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v7p_cpu | phone Acc | 0,037 | [0,000; 0,120] |
| v7aug2-base_v7p_cpu | github_url Acc | -0,056 | [-0,188; 0,000] |

## v7conv, A (n=34)

| Chỉ số | base_gpu | base_v4p_cpu | base_v7p_cpu | v7aug2 |
|---|---:|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,055 | 0,061 | 0,066 | 0,004 |
| experience.company F1 | 0,612 | 0,612 | 0,571 | 0,708 |
| experience.job_title F1 | 0,902 | 0,902 | 0,941 | 0,970 |
| education.school F1 | 0,971 | 0,971 | 0,901 | 0,955 |
| personal_projects.name F1 | 0,841 | 0,818 | 0,883 | 0,926 |
| skills F1 | 0,782 | 0,759 | 0,766 | 0,872 |
| skills_canonical F1 | 0,833 | 0,826 | 0,834 | 0,905 |
| certificates F1 | 0,308 | 0,267 | 0,141 | 0,421 |
| honours F1 | 0,000 | 0,000 | 0,000 | 0,375 |
| languages F1 | 0,556 | 0,505 | 0,610 | 0,764 |
| F1 trung bình (macro) | 0,621 | 0,604 | 0,602 | 0,749 |
| full_name Acc | 0,885 | 0,885 | 0,923 | 0,962 |
| email Acc | 0,897 | 0,931 | 0,931 | 0,931 |
| phone Acc | 1,000 | 0,964 | 0,964 | 1,000 |
| github_url Acc | 0,895 | 0,842 | 0,895 | 0,842 |

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| base_v4p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | hallucination_rate | 0,005 | [-0,007; 0,018] |
| base_v4p_cpu-base_gpu | experience.company F1 | 0,000 | [-0,021; 0,021] |
| base_v4p_cpu-base_gpu | experience.job_title F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | education.school F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | personal_projects.name F1 | -0,023 | [-0,152; 0,081] |
| base_v4p_cpu-base_gpu | skills F1 | -0,023 | [-0,043; -0,007] |
| base_v4p_cpu-base_gpu | skills_canonical F1 | -0,007 | [-0,025; 0,011] |
| base_v4p_cpu-base_gpu | certificates F1 | -0,041 | [-0,126; 0,000] |
| base_v4p_cpu-base_gpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | languages F1 | -0,051 | [-0,122; 0,025] |
| base_v4p_cpu-base_gpu | F1 trung bình (macro) | -0,017 | [-0,037; 0,003] |
| base_v4p_cpu-base_gpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v4p_cpu-base_gpu | phone Acc | -0,036 | [-0,115; 0,000] |
| base_v4p_cpu-base_gpu | github_url Acc | -0,053 | [-0,176; 0,000] |
| base_v7p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | hallucination_rate | 0,010 | [-0,029; 0,057] |
| base_v7p_cpu-base_gpu | experience.company F1 | -0,040 | [-0,087; -0,006] |
| base_v7p_cpu-base_gpu | experience.job_title F1 | 0,039 | [0,000; 0,095] |
| base_v7p_cpu-base_gpu | education.school F1 | -0,069 | [-0,147; 0,000] |
| base_v7p_cpu-base_gpu | personal_projects.name F1 | 0,042 | [-0,006; 0,111] |
| base_v7p_cpu-base_gpu | skills F1 | -0,016 | [-0,043; 0,011] |
| base_v7p_cpu-base_gpu | skills_canonical F1 | 0,001 | [-0,023; 0,025] |
| base_v7p_cpu-base_gpu | certificates F1 | -0,167 | [-0,435; 0,074] |
| base_v7p_cpu-base_gpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | languages F1 | 0,054 | [-0,056; 0,168] |
| base_v7p_cpu-base_gpu | F1 trung bình (macro) | -0,020 | [-0,066; 0,027] |
| base_v7p_cpu-base_gpu | full_name Acc | 0,038 | [-0,083; 0,174] |
| base_v7p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v7p_cpu-base_gpu | phone Acc | -0,036 | [-0,115; 0,000] |
| base_v7p_cpu-base_gpu | github_url Acc | 0,000 | [-0,150; 0,154] |
| v7aug2-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | hallucination_rate | -0,051 | [-0,089; -0,017] |
| v7aug2-base_gpu | experience.company F1 | 0,097 | [-0,195; 0,395] |
| v7aug2-base_gpu | experience.job_title F1 | 0,068 | [-0,013; 0,159] |
| v7aug2-base_gpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_gpu | personal_projects.name F1 | 0,085 | [-0,025; 0,222] |
| v7aug2-base_gpu | skills F1 | 0,089 | [0,059; 0,118] |
| v7aug2-base_gpu | skills_canonical F1 | 0,071 | [0,042; 0,102] |
| v7aug2-base_gpu | certificates F1 | 0,113 | [-0,167; 0,667] |
| v7aug2-base_gpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_gpu | languages F1 | 0,208 | [0,003; 0,437] |
| v7aug2-base_gpu | F1 trung bình (macro) | 0,128 | [0,022; 0,249] |
| v7aug2-base_gpu | full_name Acc | 0,077 | [-0,074; 0,238] |
| v7aug2-base_gpu | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base_gpu | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | github_url Acc | -0,053 | [-0,250; 0,125] |
| base_v7p_cpu-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | hallucination_rate | 0,005 | [-0,032; 0,051] |
| base_v7p_cpu-base_v4p_cpu | experience.company F1 | -0,040 | [-0,086; -0,006] |
| base_v7p_cpu-base_v4p_cpu | experience.job_title F1 | 0,039 | [0,000; 0,095] |
| base_v7p_cpu-base_v4p_cpu | education.school F1 | -0,069 | [-0,147; 0,000] |
| base_v7p_cpu-base_v4p_cpu | personal_projects.name F1 | 0,065 | [-0,009; 0,194] |
| base_v7p_cpu-base_v4p_cpu | skills F1 | 0,007 | [-0,023; 0,038] |
| base_v7p_cpu-base_v4p_cpu | skills_canonical F1 | 0,008 | [-0,016; 0,033] |
| base_v7p_cpu-base_v4p_cpu | certificates F1 | -0,125 | [-0,338; 0,074] |
| base_v7p_cpu-base_v4p_cpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | languages F1 | 0,105 | [0,018; 0,194] |
| base_v7p_cpu-base_v4p_cpu | F1 trung bình (macro) | -0,002 | [-0,043; 0,041] |
| base_v7p_cpu-base_v4p_cpu | full_name Acc | 0,038 | [-0,083; 0,174] |
| base_v7p_cpu-base_v4p_cpu | email Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | phone Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | github_url Acc | 0,053 | [-0,125; 0,238] |
| v7aug2-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | hallucination_rate | -0,056 | [-0,099; -0,020] |
| v7aug2-base_v4p_cpu | experience.company F1 | 0,097 | [-0,197; 0,391] |
| v7aug2-base_v4p_cpu | experience.job_title F1 | 0,068 | [-0,013; 0,159] |
| v7aug2-base_v4p_cpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_v4p_cpu | personal_projects.name F1 | 0,108 | [-0,020; 0,266] |
| v7aug2-base_v4p_cpu | skills F1 | 0,113 | [0,077; 0,148] |
| v7aug2-base_v4p_cpu | skills_canonical F1 | 0,079 | [0,045; 0,115] |
| v7aug2-base_v4p_cpu | certificates F1 | 0,154 | [-0,109; 0,667] |
| v7aug2-base_v4p_cpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_v4p_cpu | languages F1 | 0,259 | [0,096; 0,452] |
| v7aug2-base_v4p_cpu | F1 trung bình (macro) | 0,145 | [0,042; 0,261] |
| v7aug2-base_v4p_cpu | full_name Acc | 0,077 | [-0,074; 0,238] |
| v7aug2-base_v4p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v4p_cpu | phone Acc | 0,036 | [0,000; 0,115] |
| v7aug2-base_v4p_cpu | github_url Acc | 0,000 | [-0,211; 0,211] |
| v7aug2-base_v7p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | hallucination_rate | -0,061 | [-0,106; -0,022] |
| v7aug2-base_v7p_cpu | experience.company F1 | 0,137 | [-0,161; 0,432] |
| v7aug2-base_v7p_cpu | experience.job_title F1 | 0,029 | [-0,041; 0,126] |
| v7aug2-base_v7p_cpu | education.school F1 | 0,054 | [0,013; 0,108] |
| v7aug2-base_v7p_cpu | personal_projects.name F1 | 0,043 | [-0,056; 0,164] |
| v7aug2-base_v7p_cpu | skills F1 | 0,105 | [0,068; 0,142] |
| v7aug2-base_v7p_cpu | skills_canonical F1 | 0,070 | [0,042; 0,102] |
| v7aug2-base_v7p_cpu | certificates F1 | 0,280 | [0,066; 0,638] |
| v7aug2-base_v7p_cpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_v7p_cpu | languages F1 | 0,154 | [-0,023; 0,346] |
| v7aug2-base_v7p_cpu | F1 trung bình (macro) | 0,147 | [0,047; 0,250] |
| v7aug2-base_v7p_cpu | full_name Acc | 0,038 | [-0,083; 0,174] |
| v7aug2-base_v7p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v7p_cpu | phone Acc | 0,036 | [0,000; 0,115] |
| v7aug2-base_v7p_cpu | github_url Acc | -0,053 | [-0,176; 0,000] |

## v7conv, B (n=34)

| Chỉ số | base_gpu | base_v4p_cpu | base_v7p_cpu | v7aug2 |
|---|---:|---:|---:|---:|
| valid_rate | 1,000 | 1,000 | 1,000 | 1,000 |
| hallucination_rate | 0,000 | 0,000 | 0,000 | 0,000 |
| experience.company F1 | 0,897 | 0,867 | 0,897 | 0,766 |
| experience.job_title F1 | 0,958 | 0,939 | 0,939 | 1,000 |
| education.school F1 | 0,971 | 0,971 | 0,914 | 0,955 |
| personal_projects.name F1 | 0,843 | 0,826 | 0,879 | 0,926 |
| skills F1 | 0,801 | 0,793 | 0,810 | 0,879 |
| skills_canonical F1 | 0,830 | 0,823 | 0,836 | 0,904 |
| certificates F1 | 0,308 | 0,273 | 0,150 | 0,421 |
| honours F1 | 0,000 | 0,000 | 0,000 | 0,375 |
| languages F1 | 0,877 | 0,746 | 0,758 | 0,764 |
| F1 trung bình (macro) | 0,707 | 0,677 | 0,668 | 0,761 |
| full_name Acc | 0,923 | 0,923 | 0,962 | 0,962 |
| email Acc | 0,897 | 0,931 | 0,931 | 0,931 |
| phone Acc | 0,964 | 0,929 | 0,929 | 0,964 |
| github_url Acc | 0,895 | 0,842 | 0,895 | 0,842 |

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| base_v4p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | experience.company F1 | -0,030 | [-0,119; 0,034] |
| base_v4p_cpu-base_gpu | experience.job_title F1 | -0,020 | [-0,073; 0,000] |
| base_v4p_cpu-base_gpu | education.school F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | personal_projects.name F1 | -0,017 | [-0,134; 0,081] |
| base_v4p_cpu-base_gpu | skills F1 | -0,008 | [-0,024; 0,007] |
| base_v4p_cpu-base_gpu | skills_canonical F1 | -0,008 | [-0,024; 0,008] |
| base_v4p_cpu-base_gpu | certificates F1 | -0,035 | [-0,119; 0,006] |
| base_v4p_cpu-base_gpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | languages F1 | -0,131 | [-0,282; -0,014] |
| base_v4p_cpu-base_gpu | F1 trung bình (macro) | -0,030 | [-0,057; -0,005] |
| base_v4p_cpu-base_gpu | full_name Acc | 0,000 | [0,000; 0,000] |
| base_v4p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v4p_cpu-base_gpu | phone Acc | -0,036 | [-0,115; 0,000] |
| base_v4p_cpu-base_gpu | github_url Acc | -0,053 | [-0,176; 0,000] |
| base_v7p_cpu-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | experience.company F1 | 0,000 | [-0,130; 0,110] |
| base_v7p_cpu-base_gpu | experience.job_title F1 | -0,020 | [-0,073; 0,000] |
| base_v7p_cpu-base_gpu | education.school F1 | -0,056 | [-0,133; 0,014] |
| base_v7p_cpu-base_gpu | personal_projects.name F1 | 0,036 | [-0,013; 0,104] |
| base_v7p_cpu-base_gpu | skills F1 | 0,009 | [-0,012; 0,030] |
| base_v7p_cpu-base_gpu | skills_canonical F1 | 0,006 | [-0,015; 0,027] |
| base_v7p_cpu-base_gpu | certificates F1 | -0,158 | [-0,419; 0,080] |
| base_v7p_cpu-base_gpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_gpu | languages F1 | -0,120 | [-0,333; 0,075] |
| base_v7p_cpu-base_gpu | F1 trung bình (macro) | -0,039 | [-0,091; 0,015] |
| base_v7p_cpu-base_gpu | full_name Acc | 0,038 | [0,000; 0,125] |
| base_v7p_cpu-base_gpu | email Acc | 0,034 | [0,000; 0,107] |
| base_v7p_cpu-base_gpu | phone Acc | -0,036 | [-0,115; 0,000] |
| base_v7p_cpu-base_gpu | github_url Acc | 0,000 | [-0,150; 0,154] |
| v7aug2-base_gpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | experience.company F1 | -0,131 | [-0,330; 0,103] |
| v7aug2-base_gpu | experience.job_title F1 | 0,042 | [0,000; 0,094] |
| v7aug2-base_gpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_gpu | personal_projects.name F1 | 0,083 | [-0,025; 0,212] |
| v7aug2-base_gpu | skills F1 | 0,079 | [0,046; 0,111] |
| v7aug2-base_gpu | skills_canonical F1 | 0,074 | [0,045; 0,106] |
| v7aug2-base_gpu | certificates F1 | 0,113 | [-0,167; 0,667] |
| v7aug2-base_gpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_gpu | languages F1 | -0,114 | [-0,336; 0,088] |
| v7aug2-base_gpu | F1 trung bình (macro) | 0,054 | [-0,045; 0,173] |
| v7aug2-base_gpu | full_name Acc | 0,038 | [-0,087; 0,174] |
| v7aug2-base_gpu | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base_gpu | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base_gpu | github_url Acc | -0,053 | [-0,250; 0,125] |
| base_v7p_cpu-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | experience.company F1 | 0,030 | [-0,081; 0,157] |
| base_v7p_cpu-base_v4p_cpu | experience.job_title F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | education.school F1 | -0,056 | [-0,133; 0,014] |
| base_v7p_cpu-base_v4p_cpu | personal_projects.name F1 | 0,053 | [-0,017; 0,166] |
| base_v7p_cpu-base_v4p_cpu | skills F1 | 0,017 | [-0,005; 0,039] |
| base_v7p_cpu-base_v4p_cpu | skills_canonical F1 | 0,013 | [-0,007; 0,035] |
| base_v7p_cpu-base_v4p_cpu | certificates F1 | -0,123 | [-0,335; 0,080] |
| base_v7p_cpu-base_v4p_cpu | honours F1 | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | languages F1 | 0,011 | [-0,102; 0,131] |
| base_v7p_cpu-base_v4p_cpu | F1 trung bình (macro) | -0,008 | [-0,051; 0,039] |
| base_v7p_cpu-base_v4p_cpu | full_name Acc | 0,038 | [0,000; 0,125] |
| base_v7p_cpu-base_v4p_cpu | email Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | phone Acc | 0,000 | [0,000; 0,000] |
| base_v7p_cpu-base_v4p_cpu | github_url Acc | 0,053 | [-0,125; 0,238] |
| v7aug2-base_v4p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v4p_cpu | experience.company F1 | -0,101 | [-0,311; 0,154] |
| v7aug2-base_v4p_cpu | experience.job_title F1 | 0,061 | [0,000; 0,127] |
| v7aug2-base_v4p_cpu | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base_v4p_cpu | personal_projects.name F1 | 0,100 | [-0,028; 0,259] |
| v7aug2-base_v4p_cpu | skills F1 | 0,087 | [0,049; 0,125] |
| v7aug2-base_v4p_cpu | skills_canonical F1 | 0,082 | [0,047; 0,118] |
| v7aug2-base_v4p_cpu | certificates F1 | 0,148 | [-0,119; 0,667] |
| v7aug2-base_v4p_cpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_v4p_cpu | languages F1 | 0,017 | [-0,121; 0,168] |
| v7aug2-base_v4p_cpu | F1 trung bình (macro) | 0,084 | [-0,007; 0,199] |
| v7aug2-base_v4p_cpu | full_name Acc | 0,038 | [-0,087; 0,174] |
| v7aug2-base_v4p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v4p_cpu | phone Acc | 0,036 | [0,000; 0,115] |
| v7aug2-base_v4p_cpu | github_url Acc | 0,000 | [-0,211; 0,211] |
| v7aug2-base_v7p_cpu | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base_v7p_cpu | experience.company F1 | -0,131 | [-0,333; 0,115] |
| v7aug2-base_v7p_cpu | experience.job_title F1 | 0,061 | [0,000; 0,127] |
| v7aug2-base_v7p_cpu | education.school F1 | 0,041 | [0,000; 0,089] |
| v7aug2-base_v7p_cpu | personal_projects.name F1 | 0,047 | [-0,049; 0,169] |
| v7aug2-base_v7p_cpu | skills F1 | 0,070 | [0,040; 0,102] |
| v7aug2-base_v7p_cpu | skills_canonical F1 | 0,068 | [0,038; 0,102] |
| v7aug2-base_v7p_cpu | certificates F1 | 0,271 | [0,061; 0,635] |
| v7aug2-base_v7p_cpu | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base_v7p_cpu | languages F1 | 0,006 | [-0,138; 0,146] |
| v7aug2-base_v7p_cpu | F1 trung bình (macro) | 0,093 | [0,009; 0,182] |
| v7aug2-base_v7p_cpu | full_name Acc | 0,000 | [-0,111; 0,111] |
| v7aug2-base_v7p_cpu | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-base_v7p_cpu | phone Acc | 0,036 | [0,000; 0,115] |
| v7aug2-base_v7p_cpu | github_url Acc | -0,053 | [-0,176; 0,000] |

## Ảnh hưởng thay nhãn (v7conv − cũ)

| Biến thể | Model | Trường | Δ F1 | CI95 |
|---|---|---|---:|---|
| A | base_gpu | experience.company | -0,016 | [-0,058; 0,000] |
| A | base_gpu | languages | 0,000 | [-0,048; 0,048] |
| A | base_gpu | certificates | -0,137 | [-0,688; 0,389] |
| A | base_gpu | honours | 0,000 | [0,000; 0,000] |
| A | base_v4p_cpu | experience.company | -0,016 | [-0,057; 0,000] |
| A | base_v4p_cpu | languages | 0,000 | [-0,045; 0,046] |
| A | base_v4p_cpu | certificates | -0,114 | [-0,611; 0,351] |
| A | base_v4p_cpu | honours | -0,071 | [-0,242; 0,000] |
| A | base_v7p_cpu | experience.company | -0,016 | [-0,055; 0,000] |
| A | base_v7p_cpu | languages | 0,000 | [-0,052; 0,050] |
| A | base_v7p_cpu | certificates | -0,054 | [-0,313; 0,173] |
| A | base_v7p_cpu | honours | -0,118 | [-0,400; 0,000] |
| A | v7aug2 | experience.company | -0,026 | [-0,091; 0,000] |
| A | v7aug2 | languages | 0,036 | [0,000; 0,105] |
| A | v7aug2 | certificates | -0,208 | [-0,629; 0,257] |
| A | v7aug2 | honours | -0,213 | [-0,600; 0,000] |
| B | base_gpu | experience.company | 0,015 | [0,000; 0,056] |
| B | base_gpu | languages | 0,035 | [0,000; 0,099] |
| B | base_gpu | certificates | -0,137 | [-0,688; 0,389] |
| B | base_gpu | honours | 0,000 | [0,000; 0,000] |
| B | base_v4p_cpu | experience.company | 0,014 | [0,000; 0,051] |
| B | base_v4p_cpu | languages | 0,030 | [0,000; 0,086] |
| B | base_v4p_cpu | certificates | -0,118 | [-0,629; 0,357] |
| B | base_v4p_cpu | honours | -0,083 | [-0,308; 0,000] |
| B | base_v7p_cpu | experience.company | 0,015 | [0,000; 0,058] |
| B | base_v7p_cpu | languages | 0,030 | [0,000; 0,088] |
| B | base_v7p_cpu | certificates | -0,058 | [-0,337; 0,183] |
| B | base_v7p_cpu | honours | -0,133 | [-0,444; 0,000] |
| B | v7aug2 | experience.company | 0,016 | [0,000; 0,060] |
| B | v7aug2 | languages | 0,036 | [0,000; 0,105] |
| B | v7aug2 | certificates | -0,208 | [-0,629; 0,257] |
| B | v7aug2 | honours | -0,213 | [-0,600; 0,000] |
