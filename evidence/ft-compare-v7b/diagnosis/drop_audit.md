# Audit drop/recombine v7-aug2 (N1-2)

Chỉ đọc dữ liệu đã có, không inference/không can thiệp job eval. Đơn vị là dòng train hoặc CV, không phải người độc lập. So khớp literal bỏ dấu/hoa thường/khoảng trắng như label_check mở rộng; không fuzzy. Leaf trùng ≠ thực thể bị thiếu: báo cả ứng viên thô và kết quả đọc rà. Chi tiết, ID, đường dẫn nhãn, SHA256 nguồn trong `drop_audit.json`; dữ liệu cá nhân chỉ lưu hash.

## 1. Phân bố augmentation

| Loại | Dòng |
|---|---:|
| drop | 34 |
| header_swap | 30 |
| layout | 47 |
| oversample | 12 |
| real | 132 |
| recombine | 118 |
| swap | 51 |

132 dòng real_aug cũ không có aug_kind: lấy loại từ source, không đếm nhầm thành real.

| Section bị drop | Dòng |
|---|---:|
| personal_info | 19 |
| personal_projects | 10 |
| experience | 2 |
| certificates | 3 |
| languages | 0 |
| honours | 0 |

## 2. Drop rò rỉ

| Kiểm tra | Kết quả |
|---|---:|
| Có leaf nhãn đã xóa vẫn khớp text | 13/34 dòng; 101 leaf (khử trùng giá trị trong section/dòng) |
| Thiếu experience có company còn hiện rõ | 1/2 drop experience: pdf-173 |
| Rò GitHub còn trong link dự án | 2 dòng: pdf-004, pdf-069 |
| Drop languages | 0; không thể là tác nhân trực tiếp |

Các ca personal_projects còn leaf đều chỉ lặp công nghệ/vai trò/ngày, **không còn tên dự án**; không coi mọi leaf là nhãn thiếu. pdf-022 không khớp nguyên company/title nhưng vẫn còn tóm tắt hai giai đoạn thực tập: residual ngữ nghĩa, không đưa vào đếm literal.

## 3. Nhãn thiếu trong real train/dev — đã đọc rà ca nghi ngờ

| Split | CV | Experience: nghi ngờ → xác nhận | Languages: nghi ngờ → xác nhận |
|---|---:|---:|---:|
| train | 132 | 8 → 0 | 23 → 3 |
| dev | 15 | 0 → 0 | 3 → 0 |

Experience dùng số khoảng thời gian trong heading nhận dạng được (kể cả tháng tiếng Anh). 8 cảnh báo train đều là ngày dự án/học vấn/giải thưởng hoặc ranh giới heading lỗi; **0 xác nhận không có nghĩa toàn tập sạch** (không bắt mọi heading lạ, khoảng thời gian bị tách dòng/OCR).

Languages xác nhận: pdf-105, pdf-106 (cùng nội dung summary, 2 CV nhưng không phải 2 bằng chứng độc lập), pdf-191. Loại 11 train + 2 dev theo quy ước prompt_v7: điểm/chứng chỉ nằm trong certificates, không tự suy English từ TOEIC/IELTS. Các ca còn lại là sản phẩm/localization, quốc gia công ty, điểm môn học hoặc mục tiêu học thêm; JSON ghi quyết định từng CV.

## 4. Recombine

| Kiểm tra | Kết quả |
|---|---:|
| Dòng ghép experience / projects | 62 / 56 = 118 |
| Ứng viên anchor thô từ từ điển nhãn real train | 103 dòng / 420 hit |
| Company/name của section donor không có trong nhãn ghép | 0 |
| Company thiếu thực sự sau rà anchor | 0 xác nhận |
| Ngoại ngữ thiếu được tạo mới bởi ghép | 2 dòng: recombine-48, recombine-118 (English) |
| Ngoại ngữ thiếu kế thừa base | 1 dòng: recombine-57 (English) |
| Leaf ngoài section donor khớp nhưng thiếu nhãn cùng section | 113 dòng / 1427 hit, chỉ ứng viên |

Hai ca mới chép experience pdf-090 có câu làm việc trực tiếp với khách bằng English, nhưng giữ languages=[] của base. Chinese/Japanese trong cùng block chỉ là localization, không bổ sung nhãn. Company VUS là “5 VUs” trong benchmark k6; job title thường ở objective/header hoặc vai trò dự án; Shopping Cart/The Booking System/e-commerce thường là tính năng/mô tả, không phải mục mới. 113 dòng leaf thô chủ yếu skills/công nghệ/ngày/link xuyên section, chưa rà từng leaf nên **không được diễn giải thành 113 lỗi**.

Donor khôi phục bằng body khớp nguyên văn; vài CV phiên bản trùng body (vd pdf-075/pdf-134), nên JSON lưu nhóm donor ứng viên, không giả nhận provenance duy nhất. Không phát hiện được tên công ty vốn thiếu trong mọi nhãn nguồn bằng từ điển anchor này.

## 5. Train so với gold test

| Tập | CV/dòng | Experience 0/1/≥2 | Exp/CV | Languages 0/1/≥2 | Lang/CV |
|---|---:|---|---:|---|---:|
| train_real | 132 | 59/41/32 | 0.947 | 78/34/20 | 0.5833 |
| dev_real | 15 | 5/7/3 | 1.0 | 9/4/2 | 0.5333 |
| train_aug2 | 424 | 183/96/145 | 1.3797 | 252/118/54 | 0.5495 |
| gold_test | 34 | 16/13/5 | 0.7941 | 13/17/4 | 0.7647 |

| CV lỗi company | Bố cục quan sát trong input text | Train tương tự |
|---|---|---|
| pdf-005: 2 gold → 1 pred | Một WORK EXPERIENCE, 2 công ty + khoảng ngày inline; khá tuyến tính, không cần giả thuyết bảng | 21/132 có ≥2 company khác nhau và một heading experience (vd pdf-014, pdf-037) |
| pdf-038: 5 gold → 1 pred | Một heading, tên công ty/title dài xuống dòng; 4 khoảng ngày cho 5 đơn vị, kỹ năng/English đi ngay sau công ty cuối | 24/132 có ≥2 experience dưới một heading; gồm 21 CV ≥2 company khác nhau |
| pdf-055: 3 gold → 1 pred | Một heading nhưng SKILLS chen giữa công ty đầu và VNG/SHOPEE; tên/ngày bị tách dòng, heuristic chỉ đếm được 0 khoảng ngày | 1/132 đạt proxy ≥2 company khác nhau có SKILLS chen giữa lần nhắc: pdf-150. pdf-095 cũng trộn SKILLS EDUCATION nhưng chỉ 1 company. |

Các dòng train_aug2 có ≥2 experience tăng lên 145/424 (34,2%), trong khi gold chỉ 5/34 (14,7%); 125/424 có ≥2 experience và một heading. **Không thiếu multi-item nói chung.** Languages rỗng 252/424 (59,4%) so gold 13/34 (38,2%): độ phủ ngoại ngữ yếu hơn. Đếm CV thật: 32/132 có ≥2 experience nhưng chỉ 27/132 có ≥2 company khác nhau. Proxy SKILLS chen giữa dùng tên company trọn trên dòng nên có thể bỏ sót tên xuống dòng. Đây là bố cục của text đưa vào model; chưa mở PDF gốc nên không khẳng định bảng/hai cột hay số CV có hình học đó.

## Ví dụ đã rà (9 ca)

| Ca | Bằng chứng không chứa thông tin cá nhân | Quyết định |
|---|---|---|
| drop pdf-173 | Summary còn VNPT SI; VNPT Lowcoder giữ 7 description, experience=[] | Rò thật, dạy bỏ experience |
| drop pdf-022 | Summary còn hai giai đoạn thực tập, không còn nguyên company/title | Residual ngữ nghĩa; literal checker bỏ lọt |
| drop pdf-202 | Công nghệ lặp ở skills, không còn tên dự án đã drop | Không xác nhận mất dự án |
| train pdf-105/pdf-106 | strong ... English skills, languages=[] | 2 CV thiếu nhãn English, nội dung trùng |
| train pdf-191 | English-Vietnamese translation and interpretation services | Thiếu English, ngoài ngữ cảnh chứng chỉ |
| train pdf-133 | 2 công ty + 3 khoảng thời gian dự án con | Bác bỏ cảnh báo thiếu experience |
| train pdf-160 | English: 620 TOEIC trong CERTIFICATES | Không tính thiếu languages theo prompt v7 |
| recombine-48/-118 | Kinh nghiệm pdf-090 nói giao tiếp khách bằng English; base languages=[] | Rò xuyên section mới |
| recombine-50 | 5 VUs trong benchmark k6 | Không phải công ty VUS |

## Kết luận và sửa đề xuất (chưa áp dụng)

- **Drop là nguyên nhân hợp lý nhưng phạm vi nhỏ cho company**: một ca literal rõ + một residual ngữ nghĩa trên 2 dòng drop experience, không đủ quy kết 7 FN test; không có drop languages. Chưa chứng minh nhân quả huấn luyện.
- **Languages có bằng chứng trực tiếp, mức nhỏ nhưng nhất quán**: 3 CV real thiếu nhãn (2 cùng nội dung), 2 dòng recombine tạo thiếu mới và 1 dòng kế thừa. Ưu tiên làm sạch trước khi tăng augmentation.
- Sửa `_drop`: sau xóa phải kiểm toàn văn với anchor company/job_title/language và evidence span của mục bị xóa; còn năng lực/công việc thì giữ nhãn phù hợp hoặc từ chối variant, không xóa mọi token công nghệ lặp một cách máy móc. Thêm regression pdf-173 và summary diễn đạt khác pdf-022.
- Sửa recombine: audit/merge nhãn **xuyên section** từ nội dung thực sự chép (English trong experience, skills trong mô tả); không merge toàn bộ nhãn donor không được chép. Lưu donor IDs, section và spans để audit chính xác.
- Rà/sửa nhãn English pdf-105/pdf-106/pdf-191 theo một policy thống nhất rồi rebuild augmentation. Giữ quy tắc certificates ≠ tự suy languages từ tên kỳ thi; đừng sửa 13 ca chứng chỉ thành nhãn ngoại ngữ mù quáng.
- Thêm train đã rà có nhiều công ty/ngày bị tách dòng và section xen kẽ giống pdf-055; kiểm completeness theo từng employer, không chỉ `ungrounded` một chiều. Làm ablation train sạch/no-drop/no-recombine với cùng prompt/seed/scorer trên held-out mới; không chép CV test vào train.

## Chạy lại

Từ `ai-service/extraction`: `.venv/bin/python -m training.audit_drop_v7 --inspect` (chỉ in JSON); bỏ `--inspect` để tạo 2 evidence khi chưa tồn tại. Kết quả rà khóa bằng SHA256; đổi nguồn phải đọc rà lại. Test: `.venv/bin/python -m pytest tests/test_audit_drop_v7.py -q`.
