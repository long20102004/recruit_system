# So sánh khoảng trống v7aug2

**BẢN ĐỊNH LƯỢNG SƠ BỘ — chưa rà thủ công từng lỗi, chưa kết luận nguyên nhân hay đề xuất nhóm sinh.**

34 CV, nhãn reviewed gốc; paired bootstrap theo CV 2.000 vòng, seed 20261130. A và B dùng VARIANTS hiện có.
Dấu *: điểm v7aug2 thấp hơn base GPU. CPU gồm hai prompt v4/v7; dấu ≈ nghĩa là |Δ| không vượt giá trị lớn nhất của |CPU − GPU|, chỉ là độ dao động quan sát, không chứng minh nguyên nhân thiết bị.
Các trường có metric gốc dùng accuracy/F1 của scorer. Trường còn lại dùng micro-F1 của tập giá trị normalize, gộp các mục theo CV, không ghép thực thể; khác biệt diễn đạt/mô tả có thể bị tính sai.
Objective.presence chỉ đo đồng thuận có/rỗng; objective.content là fallback khớp nguyên văn sau normalize. Job title chỉ chấm trên cặp company khớp.
Khoảng tin cậy bỏ vòng bootstrap không xác định F1/accuracy; không có điểm hoặc CI được ghi là –.

## Biến thể A

| Trường (metric) | GPU | CPU v4 | CPU v7 | v7aug2 | Δ [CI95] |
|---|---:|---:|---:|---:|---|
| personal_info.full_name (accuracy) | 0,786 | 0,786 | 0,786 | 0,821 | 0,036 [-0,077; 0,161] |
| personal_info.email (accuracy) | 0,897 | 0,931 | 0,931 | 0,931 | 0,034 [-0,074; 0,161] |
| personal_info.phone (accuracy) | 1,000 | 0,963 | 0,963 | 1,000 | 0,000 [0,000; 0,000] |
| personal_info.github_url (accuracy) * ≈ | 0,889 | 0,833 | 0,889 | 0,833 | -0,056 [-0,263; 0,133] |
| education.school (micro-F1) * ≈ | 0,971 | 0,971 | 0,901 | 0,955 | -0,015 [-0,091; 0,059] |
| experience.company (micro-F1) | 0,628 | 0,628 | 0,587 | 0,735 | 0,107 [-0,184; 0,402] |
| experience.job_title (micro-F1) | 0,885 | 0,885 | 0,923 | 0,970 | 0,085 [-0,003; 0,182] |
| personal_projects.name (micro-F1) | 0,859 | 0,800 | 0,863 | 0,916 | 0,057 [-0,041; 0,183] |
| skills (micro-F1) | 0,779 | 0,763 | 0,768 | 0,842 | 0,063 [0,026; 0,097] |
| skills_canonical (micro-F1) | 0,854 | 0,847 | 0,855 | 0,902 | 0,049 [0,017; 0,082] |
| certificates (micro-F1) | 0,444 | 0,381 | 0,195 | 0,629 | 0,184 [-0,018; 0,588] |
| honours (micro-F1) | 0,000 | 0,071 | 0,118 | 0,588 | 0,588 [0,105; 0,900] |
| languages (micro-F1) | 0,556 | 0,505 | 0,610 | 0,727 | 0,172 [-0,031; 0,378] |
| education.major (normalized-set micro-F1 (fallback)) | 0,667 | 0,708 | 0,667 | 0,710 | 0,043 [0,009; 0,091] |
| education.start_year (normalized-set micro-F1 (fallback)) | 0,938 | 0,938 | 0,727 | 0,938 | 0,000 [-0,042; 0,046] |
| education.end_year (normalized-set micro-F1 (fallback)) | 0,828 | 0,828 | 0,633 | 0,941 | 0,114 [0,030; 0,214] |
| education.gpa (normalized-set micro-F1 (fallback)) | 0,750 | 0,714 | 0,571 | 0,833 | 0,083 [-0,084; 0,260] |
| experience.start_date (normalized-set micro-F1 (fallback)) | 0,385 | 0,405 | 0,429 | 0,708 | 0,324 [0,132; 0,557] |
| experience.end_date (normalized-set micro-F1 (fallback)) | 0,423 | 0,405 | 0,368 | 0,718 | 0,295 [0,100; 0,523] |
| experience.description (normalized-set micro-F1 (fallback)) | 0,321 | 0,322 | 0,368 | 0,462 | 0,141 [0,008; 0,381] |
| personal_projects.role (normalized-set micro-F1 (fallback)) | 0,675 | 0,675 | 0,692 | 0,814 | 0,138 [-0,052; 0,326] |
| personal_projects.team_size (normalized-set micro-F1 (fallback)) | 0,483 | 0,483 | 0,634 | 0,783 | 0,300 [-0,001; 0,555] |
| personal_projects.start_date (normalized-set micro-F1 (fallback)) | 0,442 | 0,505 | 0,495 | 0,861 | 0,419 [0,191; 0,639] |
| personal_projects.end_date (normalized-set micro-F1 (fallback)) | 0,333 | 0,400 | 0,390 | 0,885 | 0,552 [0,288; 0,769] |
| personal_projects.github_url (normalized-set micro-F1 (fallback)) | 0,585 | 0,565 | 0,585 | 0,857 | 0,272 [0,117; 0,456] |
| personal_projects.description (normalized-set micro-F1 (fallback)) | 0,238 | 0,328 | 0,249 | 0,510 | 0,272 [0,110; 0,425] |
| personal_projects.tech_stack (normalized-set micro-F1 (fallback)) | 0,794 | 0,783 | 0,774 | 0,882 | 0,087 [-0,009; 0,184] |
| languages.note (normalized-set micro-F1 (fallback)) | 0,410 | 0,386 | 0,427 | 0,642 | 0,232 [0,003; 0,455] |
| objective.content (normalized-set micro-F1 (fallback)) | 0,328 | 0,328 | 0,500 | 0,588 | 0,260 [0,059; 0,464] |
| objective.presence (presence agreement) | 0,971 | 0,971 | 1,000 | 1,000 | 0,029 [0,000; 0,088] |

## Biến thể B

| Trường (metric) | GPU | CPU v4 | CPU v7 | v7aug2 | Δ [CI95] |
|---|---:|---:|---:|---:|---|
| personal_info.full_name (accuracy) | 0,821 | 0,821 | 0,821 | 0,821 | 0,000 [-0,107; 0,103] |
| personal_info.email (accuracy) | 0,897 | 0,931 | 0,931 | 0,931 | 0,034 [-0,074; 0,161] |
| personal_info.phone (accuracy) | 1,000 | 0,963 | 0,963 | 1,000 | 0,000 [0,000; 0,000] |
| personal_info.github_url (accuracy) * ≈ | 0,889 | 0,833 | 0,889 | 0,833 | -0,056 [-0,263; 0,133] |
| education.school (micro-F1) * ≈ | 0,971 | 0,971 | 0,914 | 0,955 | -0,015 [-0,091; 0,059] |
| experience.company (micro-F1) * | 0,881 | 0,852 | 0,881 | 0,750 | -0,131 [-0,327; 0,096] |
| experience.job_title (micro-F1) | 0,958 | 0,939 | 0,939 | 1,000 | 0,042 [0,000; 0,094] |
| personal_projects.name (micro-F1) | 0,861 | 0,807 | 0,859 | 0,916 | 0,056 [-0,042; 0,177] |
| skills (micro-F1) | 0,798 | 0,795 | 0,809 | 0,851 | 0,053 [0,019; 0,089] |
| skills_canonical (micro-F1) | 0,851 | 0,845 | 0,857 | 0,903 | 0,052 [0,022; 0,084] |
| certificates (micro-F1) | 0,444 | 0,390 | 0,208 | 0,629 | 0,184 [-0,018; 0,588] |
| honours (micro-F1) | 0,000 | 0,083 | 0,133 | 0,588 | 0,588 [0,105; 0,900] |
| languages (micro-F1) * ≈ | 0,842 | 0,716 | 0,727 | 0,727 | -0,115 [-0,330; 0,083] |
| education.major (normalized-set micro-F1 (fallback)) | 0,667 | 0,708 | 0,667 | 0,721 | 0,055 [0,011; 0,109] |
| education.start_year (normalized-set micro-F1 (fallback)) * ≈ | 0,938 | 0,938 | 0,727 | 0,921 | -0,017 [-0,071; 0,030] |
| education.end_year (normalized-set micro-F1 (fallback)) | 0,828 | 0,828 | 0,633 | 0,941 | 0,114 [0,030; 0,214] |
| education.gpa (normalized-set micro-F1 (fallback)) | 0,750 | 0,714 | 0,571 | 0,833 | 0,083 [-0,084; 0,260] |
| experience.start_date (normalized-set micro-F1 (fallback)) | 0,556 | 0,607 | 0,679 | 0,711 | 0,156 [-0,061; 0,395] |
| experience.end_date (normalized-set micro-F1 (fallback)) | 0,612 | 0,627 | 0,622 | 0,757 | 0,145 [-0,068; 0,379] |
| experience.description (normalized-set micro-F1 (fallback)) | 0,466 | 0,439 | 0,571 | 0,475 | 0,009 [-0,116; 0,203] |
| personal_projects.role (normalized-set micro-F1 (fallback)) | 0,667 | 0,675 | 0,684 | 0,814 | 0,147 [-0,038; 0,331] |
| personal_projects.team_size (normalized-set micro-F1 (fallback)) | 0,483 | 0,483 | 0,634 | 0,783 | 0,300 [-0,001; 0,555] |
| personal_projects.start_date (normalized-set micro-F1 (fallback)) | 0,438 | 0,500 | 0,510 | 0,861 | 0,423 [0,196; 0,642] |
| personal_projects.end_date (normalized-set micro-F1 (fallback)) | 0,329 | 0,372 | 0,386 | 0,885 | 0,556 [0,293; 0,772] |
| personal_projects.github_url (normalized-set micro-F1 (fallback)) | 0,585 | 0,565 | 0,585 | 0,857 | 0,272 [0,117; 0,456] |
| personal_projects.description (normalized-set micro-F1 (fallback)) | 0,249 | 0,341 | 0,261 | 0,510 | 0,261 [0,087; 0,417] |
| personal_projects.tech_stack (normalized-set micro-F1 (fallback)) | 0,794 | 0,783 | 0,774 | 0,885 | 0,091 [-0,006; 0,187] |
| languages.note (normalized-set micro-F1 (fallback)) | 0,607 | 0,567 | 0,525 | 0,642 | 0,034 [-0,230; 0,285] |
| objective.content (normalized-set micro-F1 (fallback)) | 0,290 | 0,281 | 0,444 | 0,588 | 0,298 [0,121; 0,470] |
| objective.presence (presence agreement) | 0,824 | 0,882 | 0,853 | 1,000 | 0,176 [0,059; 0,324] |

## Độ phủ train theo proxy

424 dòng; 132 doc thật duy nhất theo source=real/doc. Các proxy là điều kiện máy xác định, không đại diện chắc chắn bố cục hiển thị.

| Proxy | Dòng train | Doc thật |
|---|---:|---:|
| github_text | 229 | 64 |
| multi_school | 16 | 6 |
| multi_company | 138 | 29 |
| multi_project | 251 | 74 |
| technical_languages_heading | 107 | 26 |
| vietnamese_text | 257 | 76 |
| english_headings | 369 | 109 |
| gpa_text | 217 | 65 |
| date_range_text | 257 | 72 |

## Chưa hoàn tất

- Chưa đọc rà từng lỗi/CV, phân loại và liên kết đặc điểm với lỗi; không suy diễn proxy là nguyên nhân.
- Chưa đề xuất ngân sách CV tổng hợp: cần rà nhãn, bố cục nguồn và khả năng ghép/render trước.
- Tham khảo `../error_analysis.md` cho phân tích company/languages đã rà; certificates/honours ở đó chỉ heuristic.
- Tái chạy từ `ai-service/extraction`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m eval.gap_analysis_v8`; script từ chối ghi đè artifacts.
