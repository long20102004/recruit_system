# So sánh từng trường: v8 vs base (50 CV)

Micro F1 trên tập giá trị đã chuẩn hoá (NFC, chữ thường, gộp khoảng trắng) của từng trường;
trường văn bản dài (objective, description) khớp nguyên câu nên rất khắt khe.
CI95: bootstrap ghép cặp theo CV, 2000 vòng. **In đậm** khi CI không chứa 0. n_gold = số giá trị trong nhãn.

## Biến thể A (đầu ra trực tiếp)

| Trường | n_gold | base | v8 | v8 − base [CI95] |
|---|---:|---:|---:|---|
| personal_info.full_name | 33 | 0,771 | 0,941 | **0,170 [0,093; 0,265]** |
| personal_info.email | 36 | 0,776 | 0,946 | **0,169 [0,086; 0,272]** |
| personal_info.phone | 33 | 0,775 | 0,970 | **0,195 [0,108; 0,300]** |
| personal_info.github_url | 23 | 0,629 | 0,846 | **0,218 [0,087; 0,356]** |
| objective | 45 | 0,295 | 0,851 | **0,556 [0,417; 0,691]** |
| education.school | 46 | 0,825 | 0,860 | 0,035 [-0,078; 0,146] |
| education.major | 47 | 0,694 | 0,860 | **0,166 [0,014; 0,315]** |
| education.start_year | 36 | 0,828 | 0,897 | 0,070 [-0,008; 0,144] |
| education.end_year | 35 | 0,791 | 0,957 | **0,166 [0,067; 0,282]** |
| education.gpa | 24 | 0,836 | 0,898 | 0,062 [-0,075; 0,211] |
| experience.company | 37 | 0,496 | 0,676 | 0,180 [-0,022; 0,394] |
| experience.job_title | 37 | 0,464 | 0,746 | **0,282 [0,091; 0,482]** |
| experience.start_date | 39 | 0,488 | 0,849 | **0,361 [0,171; 0,571]** |
| experience.end_date | 34 | 0,459 | 0,831 | **0,372 [0,149; 0,620]** |
| experience.description | 189 | 0,391 | 0,779 | **0,388 [0,237; 0,517]** |
| personal_projects.name | 110 | 0,619 | 0,722 | 0,103 [-0,037; 0,250] |
| personal_projects.role | 50 | 0,540 | 0,780 | **0,240 [0,062; 0,407]** |
| personal_projects.team_size | 16 | 0,217 | 0,741 | **0,524 [0,338; 0,714]** |
| personal_projects.start_date | 71 | 0,467 | 0,840 | **0,372 [0,167; 0,572]** |
| personal_projects.end_date | 48 | 0,335 | 0,809 | **0,473 [0,263; 0,663]** |
| personal_projects.github_url | 49 | 0,606 | 0,830 | **0,224 [0,056; 0,410]** |
| personal_projects.description | 430 | 0,360 | 0,820 | **0,460 [0,353; 0,564]** |
| personal_projects.tech_stack | 644 | 0,763 | 0,753 | -0,009 [-0,122; 0,094] |
| skills | 979 | 0,713 | 0,890 | **0,177 [0,110; 0,251]** |
| certificates | 21 | 0,185 | 0,415 | **0,230 [0,042; 0,463]** |
| honours | 17 | 0,186 | 0,541 | **0,354 [0,041; 0,638]** |
| languages.language | 45 | 0,603 | 0,945 | **0,342 [0,232; 0,457]** |
| languages.note | 44 | 0,497 | 0,822 | **0,326 [0,214; 0,449]** |

## Biến thể B (sau hậu kiểm)

| Trường | n_gold | base | v8 | v8 − base [CI95] |
|---|---:|---:|---:|---|
| personal_info.full_name | 33 | 0,831 | 0,941 | **0,110 [0,044; 0,188]** |
| personal_info.email | 36 | 0,892 | 0,946 | 0,054 [0,000; 0,129] |
| personal_info.phone | 33 | 0,939 | 0,970 | 0,030 [0,000; 0,100] |
| personal_info.github_url | 23 | 0,746 | 0,846 | 0,100 [-0,027; 0,222] |
| objective | 45 | 0,391 | 0,894 | **0,503 [0,347; 0,647]** |
| education.school | 46 | 0,833 | 0,860 | 0,027 [-0,087; 0,138] |
| education.major | 47 | 0,701 | 0,860 | **0,159 [0,004; 0,310]** |
| education.start_year | 36 | 0,837 | 0,897 | 0,060 [-0,017; 0,134] |
| education.end_year | 35 | 0,800 | 0,957 | **0,157 [0,060; 0,271]** |
| education.gpa | 24 | 0,852 | 0,898 | 0,046 [-0,093; 0,190] |
| experience.company | 37 | 0,637 | 0,687 | 0,049 [-0,096; 0,227] |
| experience.job_title | 37 | 0,703 | 0,742 | 0,039 [-0,095; 0,195] |
| experience.start_date | 39 | 0,581 | 0,841 | **0,260 [0,068; 0,463]** |
| experience.end_date | 34 | 0,568 | 0,839 | **0,271 [0,081; 0,506]** |
| experience.description | 189 | 0,499 | 0,787 | **0,288 [0,075; 0,453]** |
| personal_projects.name | 110 | 0,637 | 0,722 | 0,085 [-0,050; 0,227] |
| personal_projects.role | 50 | 0,533 | 0,772 | **0,239 [0,062; 0,406]** |
| personal_projects.team_size | 16 | 0,217 | 0,741 | **0,524 [0,338; 0,714]** |
| personal_projects.start_date | 71 | 0,460 | 0,840 | **0,380 [0,176; 0,578]** |
| personal_projects.end_date | 48 | 0,329 | 0,817 | **0,488 [0,284; 0,675]** |
| personal_projects.github_url | 49 | 0,606 | 0,830 | **0,224 [0,056; 0,410]** |
| personal_projects.description | 430 | 0,366 | 0,820 | **0,453 [0,347; 0,555]** |
| personal_projects.tech_stack | 644 | 0,766 | 0,738 | -0,028 [-0,133; 0,076] |
| skills | 979 | 0,816 | 0,946 | **0,130 [0,086; 0,180]** |
| certificates | 21 | 0,185 | 0,415 | **0,230 [0,042; 0,463]** |
| honours | 17 | 0,190 | 0,541 | **0,350 [0,034; 0,634]** |
| languages.language | 45 | 0,880 | 0,945 | **0,065 [0,006; 0,138]** |
| languages.note | 44 | 0,727 | 0,822 | **0,095 [0,008; 0,209]** |
