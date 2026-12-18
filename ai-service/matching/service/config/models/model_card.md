# HireLens rerank 6.0

Hai mô hình LightGBM LambdaMART xếp hạng CV theo JD và JD theo CV. `rr-4.0` nạp revision `6.0`. Artifact gồm `lgbm-F-6.0.txt`, `lgbm-L-6.0.txt` và bộ hiệu chỉnh isotonic tương ứng. Model F chạy với BERTScore. Khi BERTScore lỗi hoặc hết thời gian, model L chấm toàn bộ lượt và bật cờ `degraded`.

| Schema | Thứ tự feature |
| --- | --- |
| `rerank-12` (F) | title_match, responsibility_coverage, responsibility_in_role, criteria_coverage, document_similarity, relevant_experience, months_since_relevant, level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage |
| `rerank-L8` (L) | level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage, relevant_experience_kb, months_since_relevant_kb, document_similarity |

title_match đo độ gần chức danh. responsibility_coverage đo độ phủ trách nhiệm bằng BERTScore Recall. responsibility_in_role cân Recall theo mức liên quan của công việc chứa bằng chứng. criteria_coverage tổng hợp Recall qua trách nhiệm, nhóm kỹ năng và miền nghiệp vụ. document_similarity là cosine tài liệu bge-m3. relevant_experience và months_since_relevant đo thời lượng và độ mới kinh nghiệm theo BERTScore chức danh, còn relevant_experience_kb và months_since_relevant_kb dùng nhóm nghề. level_fit đo độ phù hợp cấp bậc. core_tech_evidence, required_skill_coverage, required_skill_depth và preferred_skill_coverage đo công nghệ chủ đạo, độ phủ bắt buộc, độ sâu công nghệ và độ phủ ưu tiên. domain_match cung cấp điểm khớp miền cho giải thích.

## Huấn luyện và hiệu chỉnh

- Train-dev v4, nhãn grade 0–3 theo rubric, chia 5 fold theo niche. Cặp tương phản được chọn theo rubric chuyên môn. Điều kiện cổng được xử lý sau dự đoán.
- F dùng 200 vòng, `feature_fraction=0.8`, `min_child_samples=20`, `lambda_l2=10`. L dùng 400 vòng với bộ tham số mặc định của trainer.
- months_since_relevant và months_since_relevant_kb có ràng buộc đơn điệu giảm. Các feature còn lại có ràng buộc đơn điệu tăng. LightGBM tự định tuyến giá trị thiếu.
- Mỗi bảng isotonic khớp dự đoán ngoài fold của chính mô hình cho đích grade ≥ 2. Điểm hiển thị là xác suất đã hiệu chỉnh nhân 100. Điểm thô dùng xếp hạng trong từng band và trạng thái cổng.

## Giới hạn sử dụng

Nhãn huấn luyện dựa trên rubric và phần lớn do LLM chấm. Bộ đánh giá R-real có 20 JD thật với CV sinh. Hiệu chỉnh nhắm đích grade ≥ 2, nên điểm hiển thị cần được đọc cùng bằng chứng, trạng thái cổng và ngữ cảnh tuyển dụng.
