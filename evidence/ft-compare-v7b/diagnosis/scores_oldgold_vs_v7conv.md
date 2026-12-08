# Chấm nhãn cũ và v7conv

- Bootstrap ghép cặp theo CV, 2000 vòng, seed 20261130; CI95 cho **chênh lệch**.
- Cùng predictions/text cho hai nhãn; A/B dùng nguyên VARIANTS và score_sample/get_kb.
- Đối chiếu report cũ: `{'status': 'match', 'checked_rounded_point_values': 96, 'mismatches': [], 'path': '/home/hocnguyen/Documents/Projects/PTIT Projects/recruit_system/evidence/ft-compare-v7b/report.md'}`.

## old, A (n=34)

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

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| v7aug-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | hallucination_rate | -0,055 | [-0,094; -0,023] |
| v7aug-base | experience.company F1 | 0,089 | [-0,171; 0,351] |
| v7aug-base | experience.job_title F1 | 0,060 | [-0,017; 0,151] |
| v7aug-base | education.school F1 | -0,029 | [-0,102; 0,029] |
| v7aug-base | personal_projects.name F1 | -0,007 | [-0,107; 0,106] |
| v7aug-base | skills F1 | 0,061 | [0,029; 0,092] |
| v7aug-base | skills_canonical F1 | 0,041 | [0,010; 0,071] |
| v7aug-base | certificates F1 | -0,202 | [-0,610; 0,471] |
| v7aug-base | honours F1 | 0,444 | [0,000; 0,889] |
| v7aug-base | languages F1 | 0,139 | [0,011; 0,281] |
| v7aug-base | F1 trung bình (macro) | 0,069 | [-0,041; 0,202] |
| v7aug-base | full_name Acc | 0,036 | [-0,077; 0,161] |
| v7aug-base | email Acc | 0,034 | [0,000; 0,107] |
| v7aug-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug-base | github_url Acc | -0,056 | [-0,263; 0,133] |
| v7aug2-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | hallucination_rate | -0,051 | [-0,089; -0,017] |
| v7aug2-base | experience.company F1 | 0,107 | [-0,184; 0,402] |
| v7aug2-base | experience.job_title F1 | 0,085 | [-0,003; 0,182] |
| v7aug2-base | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base | personal_projects.name F1 | 0,057 | [-0,041; 0,183] |
| v7aug2-base | skills F1 | 0,063 | [0,026; 0,097] |
| v7aug2-base | skills_canonical F1 | 0,049 | [0,017; 0,082] |
| v7aug2-base | certificates F1 | 0,184 | [-0,018; 0,588] |
| v7aug2-base | honours F1 | 0,588 | [0,105; 0,900] |
| v7aug2-base | languages F1 | 0,172 | [-0,031; 0,378] |
| v7aug2-base | F1 trung bình (macro) | 0,155 | [0,056; 0,267] |
| v7aug2-base | full_name Acc | 0,036 | [-0,077; 0,161] |
| v7aug2-base | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base | github_url Acc | -0,056 | [-0,263; 0,133] |
| v7aug2-v7aug | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | hallucination_rate | 0,004 | [0,000; 0,014] |
| v7aug2-v7aug | experience.company F1 | 0,018 | [-0,091; 0,130] |
| v7aug2-v7aug | experience.job_title F1 | 0,025 | [-0,007; 0,097] |
| v7aug2-v7aug | education.school F1 | 0,014 | [0,000; 0,046] |
| v7aug2-v7aug | personal_projects.name F1 | 0,065 | [-0,003; 0,145] |
| v7aug2-v7aug | skills F1 | 0,002 | [-0,023; 0,024] |
| v7aug2-v7aug | skills_canonical F1 | 0,008 | [-0,005; 0,023] |
| v7aug2-v7aug | certificates F1 | 0,386 | [-0,016; 0,721] |
| v7aug2-v7aug | honours F1 | 0,144 | [0,000; 0,365] |
| v7aug2-v7aug | languages F1 | 0,033 | [-0,140; 0,213] |
| v7aug2-v7aug | F1 trung bình (macro) | 0,086 | [0,021; 0,141] |
| v7aug2-v7aug | full_name Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-v7aug | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | github_url Acc | 0,000 | [0,000; 0,000] |

## old, B (n=34)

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

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| v7aug-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | experience.company F1 | -0,090 | [-0,277; 0,118] |
| v7aug-base | experience.job_title F1 | 0,015 | [-0,070; 0,079] |
| v7aug-base | education.school F1 | -0,029 | [-0,102; 0,029] |
| v7aug-base | personal_projects.name F1 | 0,006 | [-0,085; 0,115] |
| v7aug-base | skills F1 | 0,051 | [0,021; 0,082] |
| v7aug-base | skills_canonical F1 | 0,044 | [0,014; 0,073] |
| v7aug-base | certificates F1 | -0,202 | [-0,610; 0,471] |
| v7aug-base | honours F1 | 0,444 | [0,000; 0,889] |
| v7aug-base | languages F1 | -0,117 | [-0,319; 0,088] |
| v7aug-base | F1 trung bình (macro) | 0,010 | [-0,098; 0,139] |
| v7aug-base | full_name Acc | 0,000 | [-0,107; 0,103] |
| v7aug-base | email Acc | 0,034 | [0,000; 0,107] |
| v7aug-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug-base | github_url Acc | -0,056 | [-0,263; 0,133] |
| v7aug2-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | experience.company F1 | -0,131 | [-0,327; 0,096] |
| v7aug2-base | experience.job_title F1 | 0,042 | [0,000; 0,094] |
| v7aug2-base | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base | personal_projects.name F1 | 0,056 | [-0,042; 0,177] |
| v7aug2-base | skills F1 | 0,053 | [0,019; 0,089] |
| v7aug2-base | skills_canonical F1 | 0,052 | [0,022; 0,084] |
| v7aug2-base | certificates F1 | 0,184 | [-0,018; 0,588] |
| v7aug2-base | honours F1 | 0,588 | [0,105; 0,900] |
| v7aug2-base | languages F1 | -0,115 | [-0,330; 0,083] |
| v7aug2-base | F1 trung bình (macro) | 0,083 | [-0,011; 0,186] |
| v7aug2-base | full_name Acc | 0,000 | [-0,107; 0,103] |
| v7aug2-base | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base | github_url Acc | -0,056 | [-0,263; 0,133] |
| v7aug2-v7aug | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | experience.company F1 | -0,042 | [-0,147; 0,037] |
| v7aug2-v7aug | experience.job_title F1 | 0,027 | [0,000; 0,097] |
| v7aug2-v7aug | education.school F1 | 0,014 | [0,000; 0,046] |
| v7aug2-v7aug | personal_projects.name F1 | 0,050 | [-0,013; 0,124] |
| v7aug2-v7aug | skills F1 | 0,002 | [-0,020; 0,023] |
| v7aug2-v7aug | skills_canonical F1 | 0,008 | [-0,004; 0,023] |
| v7aug2-v7aug | certificates F1 | 0,386 | [-0,016; 0,721] |
| v7aug2-v7aug | honours F1 | 0,144 | [0,000; 0,365] |
| v7aug2-v7aug | languages F1 | 0,003 | [-0,170; 0,175] |
| v7aug2-v7aug | F1 trung bình (macro) | 0,073 | [0,009; 0,129] |
| v7aug2-v7aug | full_name Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-v7aug | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | github_url Acc | 0,000 | [0,000; 0,000] |

## v7conv, A (n=34)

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

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| v7aug-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | hallucination_rate | -0,055 | [-0,094; -0,023] |
| v7aug-base | experience.company F1 | 0,081 | [-0,186; 0,346] |
| v7aug-base | experience.job_title F1 | 0,069 | [-0,010; 0,159] |
| v7aug-base | education.school F1 | -0,029 | [-0,102; 0,029] |
| v7aug-base | personal_projects.name F1 | 0,045 | [-0,060; 0,167] |
| v7aug-base | skills F1 | 0,072 | [0,043; 0,101] |
| v7aug-base | skills_canonical F1 | 0,048 | [0,018; 0,079] |
| v7aug-base | certificates F1 | 0,415 | [-0,087; 0,889] |
| v7aug-base | honours F1 | 0,353 | [0,000; 0,750] |
| v7aug-base | languages F1 | 0,139 | [0,011; 0,276] |
| v7aug-base | F1 trung bình (macro) | 0,143 | [0,037; 0,242] |
| v7aug-base | full_name Acc | 0,077 | [-0,074; 0,238] |
| v7aug-base | email Acc | 0,034 | [0,000; 0,107] |
| v7aug-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug-base | github_url Acc | -0,053 | [-0,250; 0,125] |
| v7aug2-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | hallucination_rate | -0,051 | [-0,089; -0,017] |
| v7aug2-base | experience.company F1 | 0,097 | [-0,195; 0,395] |
| v7aug2-base | experience.job_title F1 | 0,068 | [-0,013; 0,159] |
| v7aug2-base | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base | personal_projects.name F1 | 0,085 | [-0,025; 0,222] |
| v7aug2-base | skills F1 | 0,089 | [0,059; 0,118] |
| v7aug2-base | skills_canonical F1 | 0,071 | [0,042; 0,102] |
| v7aug2-base | certificates F1 | 0,113 | [-0,167; 0,667] |
| v7aug2-base | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base | languages F1 | 0,208 | [0,003; 0,437] |
| v7aug2-base | F1 trung bình (macro) | 0,128 | [0,022; 0,249] |
| v7aug2-base | full_name Acc | 0,077 | [-0,074; 0,238] |
| v7aug2-base | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base | github_url Acc | -0,053 | [-0,250; 0,125] |
| v7aug2-v7aug | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | hallucination_rate | 0,004 | [0,000; 0,014] |
| v7aug2-v7aug | experience.company F1 | 0,016 | [-0,094; 0,127] |
| v7aug2-v7aug | experience.job_title F1 | -0,002 | [-0,010; 0,000] |
| v7aug2-v7aug | education.school F1 | 0,014 | [0,000; 0,046] |
| v7aug2-v7aug | personal_projects.name F1 | 0,040 | [-0,027; 0,121] |
| v7aug2-v7aug | skills F1 | 0,017 | [-0,003; 0,041] |
| v7aug2-v7aug | skills_canonical F1 | 0,023 | [0,003; 0,053] |
| v7aug2-v7aug | certificates F1 | -0,301 | [-0,679; 0,143] |
| v7aug2-v7aug | honours F1 | 0,022 | [0,000; 0,050] |
| v7aug2-v7aug | languages F1 | 0,069 | [-0,098; 0,253] |
| v7aug2-v7aug | F1 trung bình (macro) | -0,016 | [-0,080; 0,057] |
| v7aug2-v7aug | full_name Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-v7aug | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | github_url Acc | 0,000 | [0,000; 0,000] |

## v7conv, B (n=34)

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

| Chênh lệch | Chỉ số | Δ | CI95 |
|---|---|---:|---|
| v7aug-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug-base | experience.company F1 | -0,088 | [-0,278; 0,133] |
| v7aug-base | experience.job_title F1 | 0,015 | [-0,070; 0,079] |
| v7aug-base | education.school F1 | -0,029 | [-0,102; 0,029] |
| v7aug-base | personal_projects.name F1 | 0,058 | [-0,031; 0,168] |
| v7aug-base | skills F1 | 0,061 | [0,033; 0,090] |
| v7aug-base | skills_canonical F1 | 0,050 | [0,021; 0,079] |
| v7aug-base | certificates F1 | 0,415 | [-0,087; 0,889] |
| v7aug-base | honours F1 | 0,353 | [0,000; 0,750] |
| v7aug-base | languages F1 | -0,153 | [-0,353; 0,047] |
| v7aug-base | F1 trung bình (macro) | 0,079 | [-0,032; 0,183] |
| v7aug-base | full_name Acc | 0,038 | [-0,087; 0,174] |
| v7aug-base | email Acc | 0,034 | [0,000; 0,107] |
| v7aug-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug-base | github_url Acc | -0,053 | [-0,250; 0,125] |
| v7aug2-base | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-base | experience.company F1 | -0,131 | [-0,330; 0,103] |
| v7aug2-base | experience.job_title F1 | 0,042 | [0,000; 0,094] |
| v7aug2-base | education.school F1 | -0,015 | [-0,091; 0,059] |
| v7aug2-base | personal_projects.name F1 | 0,083 | [-0,025; 0,212] |
| v7aug2-base | skills F1 | 0,079 | [0,046; 0,111] |
| v7aug2-base | skills_canonical F1 | 0,074 | [0,045; 0,106] |
| v7aug2-base | certificates F1 | 0,113 | [-0,167; 0,667] |
| v7aug2-base | honours F1 | 0,375 | [0,000; 0,783] |
| v7aug2-base | languages F1 | -0,114 | [-0,336; 0,088] |
| v7aug2-base | F1 trung bình (macro) | 0,054 | [-0,045; 0,173] |
| v7aug2-base | full_name Acc | 0,038 | [-0,087; 0,174] |
| v7aug2-base | email Acc | 0,034 | [-0,074; 0,161] |
| v7aug2-base | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-base | github_url Acc | -0,053 | [-0,250; 0,125] |
| v7aug2-v7aug | valid_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | hallucination_rate | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | experience.company F1 | -0,043 | [-0,149; 0,038] |
| v7aug2-v7aug | experience.job_title F1 | 0,027 | [0,000; 0,097] |
| v7aug2-v7aug | education.school F1 | 0,014 | [0,000; 0,046] |
| v7aug2-v7aug | personal_projects.name F1 | 0,026 | [-0,040; 0,097] |
| v7aug2-v7aug | skills F1 | 0,017 | [-0,001; 0,044] |
| v7aug2-v7aug | skills_canonical F1 | 0,024 | [0,003; 0,056] |
| v7aug2-v7aug | certificates F1 | -0,301 | [-0,679; 0,143] |
| v7aug2-v7aug | honours F1 | 0,022 | [0,000; 0,050] |
| v7aug2-v7aug | languages F1 | 0,039 | [-0,128; 0,215] |
| v7aug2-v7aug | F1 trung bình (macro) | -0,025 | [-0,086; 0,043] |
| v7aug2-v7aug | full_name Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | email Acc | 0,000 | [-0,100; 0,100] |
| v7aug2-v7aug | phone Acc | 0,000 | [0,000; 0,000] |
| v7aug2-v7aug | github_url Acc | 0,000 | [0,000; 0,000] |

## Ảnh hưởng thay nhãn (v7conv − cũ)

| Biến thể | Model | Trường | Δ F1 | CI95 |
|---|---|---|---:|---|
| A | base | experience.company | -0,016 | [-0,058; 0,000] |
| A | base | languages | 0,000 | [-0,048; 0,048] |
| A | base | certificates | -0,137 | [-0,688; 0,389] |
| A | base | honours | 0,000 | [0,000; 0,000] |
| A | v7aug | experience.company | -0,025 | [-0,085; 0,000] |
| A | v7aug | languages | 0,000 | [-0,056; 0,053] |
| A | v7aug | certificates | 0,480 | [0,084; 0,754] |
| A | v7aug | honours | -0,092 | [-0,500; 0,039] |
| A | v7aug2 | experience.company | -0,026 | [-0,091; 0,000] |
| A | v7aug2 | languages | 0,036 | [0,000; 0,105] |
| A | v7aug2 | certificates | -0,208 | [-0,629; 0,257] |
| A | v7aug2 | honours | -0,213 | [-0,600; 0,000] |
| B | base | experience.company | 0,015 | [0,000; 0,056] |
| B | base | languages | 0,035 | [0,000; 0,099] |
| B | base | certificates | -0,137 | [-0,688; 0,389] |
| B | base | honours | 0,000 | [0,000; 0,000] |
| B | v7aug | experience.company | 0,017 | [0,000; 0,063] |
| B | v7aug | languages | 0,000 | [-0,058; 0,054] |
| B | v7aug | certificates | 0,480 | [0,084; 0,754] |
| B | v7aug | honours | -0,092 | [-0,500; 0,039] |
| B | v7aug2 | experience.company | 0,016 | [0,000; 0,060] |
| B | v7aug2 | languages | 0,036 | [0,000; 0,105] |
| B | v7aug2 | certificates | -0,208 | [-0,629; 0,257] |
| B | v7aug2 | honours | -0,213 | [-0,600; 0,000] |
