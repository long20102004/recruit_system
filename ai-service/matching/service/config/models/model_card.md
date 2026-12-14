# HireLens rerank 6.0

Hai mô hình LightGBM LambdaMART xếp hạng CV theo JD và JD theo CV. `rr-4.0` nạp revision `6.0`. Artifact gồm `lgbm-F-6.0.txt`, `lgbm-L-6.0.txt` và bộ hiệu chỉnh isotonic tương ứng. Model F chạy với BERTScore. Khi BERTScore lỗi hoặc hết thời gian, model L chấm toàn bộ lượt và bật cờ `degraded`.

| Schema | Thứ tự feature |
| --- | --- |
| `rerank-12` (F) | D1, B1, B_role, B_all, E1, C2a, C4, D3, A0, A1, C3a, A2 |
| `rerank-L8` (L) | D3, A0, A1, C3a, A2, C2d, C4d, E1 |

D1 đo độ gần chức danh. B1 đo độ phủ trách nhiệm bằng BERTScore Recall. B_role cân Recall theo mức liên quan của công việc chứa bằng chứng. B_all tổng hợp Recall qua trách nhiệm, nhóm kỹ năng và miền nghiệp vụ. E1 là cosine tài liệu bge-m3. C2a và C4 đo thời lượng và độ mới kinh nghiệm theo BERTScore chức danh, còn C2d và C4d dùng nhóm nghề. D3 đo độ phù hợp cấp bậc. A0, A1, C3a và A2 đo công nghệ chủ đạo, độ phủ bắt buộc, độ sâu công nghệ và độ phủ ưu tiên. DM cung cấp điểm khớp miền cho giải thích.

## Huấn luyện và hiệu chỉnh

- Train-dev v4, nhãn grade 0–3 theo rubric, chia 5 fold theo niche. Cặp tương phản được chọn theo rubric chuyên môn. Điều kiện cổng được xử lý sau dự đoán.
- F dùng 200 vòng, `feature_fraction=0.8`, `min_child_samples=20`, `lambda_l2=10`. L dùng 400 vòng với bộ tham số mặc định của trainer.
- C4 và C4d có ràng buộc đơn điệu giảm. Các feature còn lại có ràng buộc đơn điệu tăng. LightGBM tự định tuyến giá trị thiếu.
- Mỗi bảng isotonic khớp dự đoán ngoài fold của chính mô hình cho đích grade ≥ 2. Điểm hiển thị là xác suất đã hiệu chỉnh nhân 100. Điểm thô dùng xếp hạng trong từng band và trạng thái cổng.

## Giới hạn sử dụng

Nhãn huấn luyện dựa trên rubric và phần lớn do LLM chấm. Bộ đánh giá R-real có 20 JD thật với CV sinh. Hiệu chỉnh nhắm đích grade ≥ 2, nên điểm hiển thị cần được đọc cùng bằng chứng, trạng thái cổng và ngữ cảnh tuyển dụng.
