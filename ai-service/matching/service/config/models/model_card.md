# HireLens rerank 6.5

Hai mô hình LightGBM LambdaMART xếp hạng CV theo JD và JD theo CV. `rr-4.1` nạp revision `6.5`. Artifact gồm `lgbm-F-6.5.txt`, `lgbm-L-6.5.txt` và bảng hiệu chỉnh `iso-F-6.5.json`, `iso-L-6.5.json`. Model F chạy với BERTScore. Khi BERTScore lỗi hoặc hết thời gian, model L chấm toàn bộ lượt và bật cờ `degraded`.

| Schema | Thứ tự feature |
| --- | --- |
| `rerank-12` (F) | title_match, responsibility_coverage, responsibility_in_role, criteria_coverage, document_similarity, relevant_experience, months_since_relevant, level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage |
| `rerank-L8` (L) | level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage, relevant_experience_kb, months_since_relevant_kb, document_similarity |

title_match đo độ gần chức danh. responsibility_coverage đo độ phủ trách nhiệm bằng BERTScore Recall. responsibility_in_role cân Recall theo mức liên quan của công việc chứa bằng chứng. criteria_coverage tổng hợp Recall qua trách nhiệm, nhóm kỹ năng và miền nghiệp vụ. document_similarity là cosine tài liệu bge-m3. relevant_experience và months_since_relevant đo thời lượng và độ mới kinh nghiệm theo mức liên quan của từng công việc: 70 % từ chức danh (nhóm nghề của KB 0,75 và BERTScore 0,25), 30 % từ BERTScore của nội dung công việc; tin thực tập / fresher tính cả dự án có ghi thời gian với trọng số 0,6; chỉ có dự án đúng nghề không ghi thời gian thì để trống (không rõ). Còn relevant_experience_kb và months_since_relevant_kb dùng nhóm nghề. level_fit đo độ phù hợp cấp bậc. core_tech_evidence, required_skill_coverage, required_skill_depth và preferred_skill_coverage đo công nghệ chủ đạo, độ phủ bắt buộc, độ sâu công nghệ và độ phủ ưu tiên. domain_match cung cấp điểm khớp miền cho giải thích.


Kinh nghiệm liên quan lấy tối đa 60 tháng có trọng số cao nhất, mỗi tháng chỉ tính một lần. Những việc ít liên quan thiếu ngày không làm mất số tháng đã biết. Khi việc liên quan thiếu ngày và chức danh không cho biết cấp bậc, level_fit để trống.

## Huấn luyện và hiệu chỉnh

- Dữ liệu của F gồm bốn nguồn (L không dùng nguồn thứ tư): cặp gốc train-dev v4 (nhãn grade 0–3 theo rubric, chia 5 fold theo niche); nhóm thang v5 (một CV gốc và các bản chỉ đổi một điểm, do LLM xếp thứ tự, trọng số 1); 588 cặp CV thật và JD do AI gán nhãn 0–3 (trọng số 8); 409 cặp tự sinh giữa tin thực tập / fresher (và bản cần 3 năm của cùng tin) với CV sinh viên chỉ có dự án lẫn CV đã đi làm, Claude và Codex chấm độc lập, chỉ giữ cặp hai bên cùng kết luận đáng phỏng vấn hay không (kappa 0,85; trọng số 16). Điều kiện cổng được xử lý sau dự đoán.
- F dùng `feature_fraction=0.8`, `min_child_samples=20`, `lambda_l2=1`, và nhân 0,5 vào gain của `document_similarity` (`feature_contri`) để model không dựa quá nhiều vào độ giống cả văn bản. L giữ nguyên trọng số và hiệu chỉnh của 6.4. Bản L train thử có Brier 0,1852 so với 0,1803 khi giữ L cũ và tỷ lệ cặp tương phản đúng giảm từ 0,833 xuống 0,822. Cả hai chạy 200 vòng.
- months_since_relevant và months_since_relevant_kb có ràng buộc đơn điệu giảm. Các feature còn lại có ràng buộc đơn điệu tăng. LightGBM tự định tuyến giá trị thiếu.
- Hiệu chỉnh là một đường logistic, khớp trên dự đoán ngoài fold của cặp gốc và cặp thật (hai nguồn nặng bằng nhau) cho đích grade ≥ 2, ghi thành 200 mốc. Đường mượt thay bảng bậc thang isotonic, vì bảng bậc thang khiến thay đổi rất nhỏ của feature làm điểm nhảy từ mức trung bình lên mức cao. Điểm hiển thị là xác suất đã hiệu chỉnh nhân 100. Điểm thô dùng xếp hạng trong từng band và trạng thái cổng.

## Kết quả đo

Tập test tổng hợp, không dùng khi chọn cấu hình (1.100 cặp gốc, 45 cặp tương phản). Mỗi model đo với feature của phiên bản code đi cùng nó:

| Model | nDCG | Cặp tương phản đúng | Brier | Nhãn ≤ 1 nhưng điểm ≥ 70 | Nhãn ≥ 2 nhưng điểm < 40 |
| --- | --- | --- | --- | --- | --- |
| F 6.1 | 0,951 | 0,889 | 0,166 | 9,4 % | 17,0 % |
| F 6.4 | 0,956 | 0,889 | 0,170 | 9,5 % | 19,0 % |
| L 6.1 | 0,929 | 0,778 | 0,190 | 15,2 % | 14,4 % |
| F 6.5 | 0,953 | 0,878 | 0,168 | 9,9 % | 20,0 % |
| L 6.5 (trọng số cũ) | 0,939 | 0,833 | 0,180 | 10,2 % | 15,9 % |
| L 6.4 | 0,934 | 0,833 | 0,182 | 10,8 % | 15,4 % |

CV thật không dùng để huấn luyện, 298 cặp (60 cặp nhãn ≥ 2, 238 cặp nhãn ≤ 1), gồm 98 cặp trên 7 tin tuyển chưa từng dùng:

| Model F | Nhãn ≥ 2 nhưng điểm < 40 | Nhãn ≤ 1 nhưng điểm ≥ 70 | AUC | Brier |
| --- | --- | --- | --- | --- |
| 6.1 | 37/60 | 1/238 | 0,822 | 0,121 |
| 6.4 | 23/60 | 2/238 | 0,914 | 0,089 |
| 6.5 | 23/60 | 3/238 | 0,914 | 0,090 |

Ở bản 6.4, phần đóng góp của `document_similarity` vào điểm (SHAP, trên 298 cặp này): 35 % → 11 %.

Sinh viên thật chỉ có dự án × tin thực tập / fresher, 71 cặp, không dùng để huấn luyện (20 cặp nhãn ≥ 2): nhãn ≥ 2 nhưng điểm < 40 là 8/20 với 6.5, nhãn ≤ 1 nhưng điểm ≥ 70 là 0/51, AUC 0,875.

Trên 179 cặp được gán nhãn trước khi xem điểm của 9 tin mới, F 6.5 có 3/46 cặp phù hợp dưới 40 và 3/133 cặp còn lại từ 70 trở lên, AUC 0,942 và Brier 0,095. Bản 6.4 trước vòng sửa có 5/46 và 6/133, AUC 0,916 và Brier 0,114. Các tin này đã dùng để rà lỗi và chọn phiên bản.

Trên 477 cặp kiểm tra, tỷ trọng trung bình của trị tuyệt đối SHAP lớn nhất thuộc về months_since_relevant (13,8 %), required_skill_coverage (13,5 %) và criteria_coverage (13,0 %). document_similarity chiếm 9,9 %. Tỷ trọng này mô tả tác động tới điểm thô, không chứng minh từng đặc trưng làm thứ tự tốt hơn.

## Giới hạn sử dụng

Nhãn huấn luyện do rubric và LLM chấm, chưa có nhãn của nhà tuyển dụng. Mẫu CV thật để đo còn nhỏ và do cùng một AI gán nhãn. Khoảng 40 % số cặp phù hợp trong mẫu CV thật vẫn dưới 40 điểm, nên điểm thấp chưa đủ để kết luận CV không hợp. Hay gặp nhất là CV mô tả quá sơ sài hoặc chỉ liệt kê kỹ năng. CV không ghi kỹ năng hoặc mốc thời gian thường bị chấm thấp. Hiệu chỉnh nhắm đích grade ≥ 2, nên điểm hiển thị cần được đọc cùng bằng chứng, trạng thái cổng và ngữ cảnh tuyển dụng.
