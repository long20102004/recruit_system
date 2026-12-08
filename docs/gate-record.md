# Biên bản rà đồ án / Thesis review record

Biên bản ghi cảnh báo và quyết định của sinh viên. Đây không phải xác nhận đạt; quyền quyết định thuộc giảng viên và hội đồng.

Mỗi lần rà thêm một mục "Lần rà" mới ở dưới, giữ các lần trước.

## Lần rà / Review run

- Ngày / Date: 2026-11-30
- Commit: 5be9660
- Phạm vi / Scope: toàn văn / full ☒ — một phần / partial ☐:
- Phép kiểm toàn văn không chạy vì phạm vi / Whole-thesis checks not run because of the scope: không có. Quyển không có Tóm tắt nên bảng đối chiếu chỉ gồm Kết luận
- Thay đổi từ lần rà trước / Changes since the previous review: đây là lần rà đầu tiên
- Trường và căn cứ trình bày / School and format basis: PTIT, Khoa CNTT1; hồ sơ cộng đồng `.thesis/profile.md`, không phải quy định chính thức. Quy định của khoa và giảng viên được ưu tiên
- Loại đồ án, ngôn ngữ / Thesis type, language: build, tiếng Việt, đồ án nhóm 3 người (suy ra từ quyển)
- Phiên rà / Review session: phiên mới / new session ☐ — cùng phiên với lúc viết, chỉ là tự kiểm / same session as drafting, a self-check only ☒

Vị trí `tex:N` là `docs/reports/latex/main.tex:N`. Tệp này được sinh tự động: khi sửa, sửa ở `docs/reports/report_src/` rồi chạy lại `build_report.py`.

## Cảnh báo / Warnings

| # | Gate | Mức / Severity | Vị trí / Location | Nội dung / Finding | Nguồn / Source | Quyết định của sinh viên / Student's decision |
|---|---|---|---|---|---|---|
| 1 | Trung thực | high | Mục 3.6.3a, tex:1232 và phần Kết quả đạt được | Số liệu bảng 99 CV khớp `ai-service/extraction/data/runs/v1_gpu/report.md`, lần chạy ngày 04/11 mang nhãn v1. Hệ thống đang chạy v4 (tệp GGUF ngày 05/11), README mục "Model v4" ghi các bản v1/v2/v3/v5/v6.1 đã bỏ. Quyển không nêu phiên bản và dùng số này (F1 0,84–0,99, bịa 0,2%) cho hệ thống. Cần số của v4, hoặc ghi rõ phiên bản | [Agent] | |
| 2 | Trung thực | high | Bảng bộ dữ liệu, tex:1219 | Quyển ghi 99 CV là "tập kiểm định", "nhãn JSON đã rà soát". README ghi đây là **CV tổng hợp**, nhãn silver do LLM sinh, và thước đo chính là 50 CV thật. Kết quả v4 trên 50 CV thật đã có (`data/real_test/runs/cmp_v4_v61/v4/report.md`, biến thể A): company 0,849; job_title 0,945; certificates 0,609; honours 0,571; bịa 0,000. Trên 20 CV thật (`finetune_output_v4/eval_run`): company 0,765 ở C, certificates 0,000. Quyển không nhắc các kết quả này. Không tìm thấy bằng chứng cho "đã rà soát" | [Agent] | |
| 3 | Trung thực | high | Mục 3.3.2, tex:1107-1109 | Mô tả huấn luyện trộn nhiều phiên bản: "khoảng 530 mẫu" khớp `silver_dataset` cũ; "2 epoch, lần 3 epoch quá khớp từ bước 50" là ghi chú của v6.1 trong `retrain_qwen3_v2.ipynb` (514 mẫu). Tập v4 (`retrain_v4/summary.json`) có 895 mẫu: 552 sinh, 250 tổng hợp, 62 hoán đổi từ CV thật, 31 CV thật. Siêu tham số thật của v4: chưa tìm thấy (r = 16, α = 32, dropout 0 khớp `checkpoint-v4`) | [Agent] | |
| 4 | Trung thực | high | Mục 3.5, tex:1211-1215 | Cách chấm phỏng vấn không khớp mã. Quyển: tiêu chí đạt/không theo cách diễn đạt, Ridge cho ra điểm. Mã: mỗi tiêu chí có mức 1/0,75/0,5/0,25 theo độ tương đồng của mô hình thứ hai (`paraphrase-multilingual-MiniLM-L12-v2`, `meaning.py`); điểm cuối = min(0,5·Ridge + 5·độ phủ, 10·độ phủ + 2) (`scoring.py:37-43`). Quyển không nhắc mô hình và công thức này | [Agent] | |
| 5 | Trung thực | high | Mục 3.6.3c, tex:1215-1298 | "Điểm người chấm" không có căn cứ: 390 câu `synthetic_rubric`; 90 câu `assistant_graded`, `human_expert: false`; 940 câu cũ được mã ghi `legacy_unverified`. Quyển có nói "một phần là nhãn tổng hợp", nhưng các nguồn hiện có đều không chứng minh được người chấm. MAE 0,99/3,68 chỉ nằm trong README, không có tệp kết quả; tập 52 mẫu không còn tách riêng | [Agent] | |
| 6 | Trung thực | high | Mục 3.6.3c | MAE đo ở chế độ `fast` (trùng từ), trong khi cấu hình triển khai là `bertscore` (`docker-compose.yml:145,368`). README ghi `fast` chỉ để kiểm luồng mã. Cả phần chấm bằng BERTScore chưa có kết quả, trong khi tên đề tài dựa trên BERTScore | [Agent] | |
| 7 | Trung thực | high | tex:94, tex:997 | "Không gọi API mô hình thương mại bên ngoài" trái với mã: `useInterviewDictation.ts` gửi giọng nói ứng viên tới Deepgram. Ngoài ra lúc dựng đồ thị tri thức có gọi LLM qua Groq (`kb1/pipeline/s4_classify.py`), là bước ngoại tuyến nên cần nói rõ phạm vi | [Agent] | |
| 8 | Trung thực | high | tex:186, mục 2.5.4 (tex:735), Bảng API (tex:918), mục 2.3 (Role, AppRole/AppPermission), CSDL identity (tex:940), Hình 4.15 | Phân quyền đã cũ: quyền `job:create`… không còn; bảng cũ đổi tên thành `legacy_*`; nay là menu, màn hình, hành động, nhiều vai trò, vai trò công ty. "Hướng phát triển" liệt kê việc này là tương lai dù đã làm | [Agent] | |
| 9 | Trung thực | high | Mục 2.2.1a (tex:250), UC/ACT/SEQ/ST/CO-M1, yêu cầu chức năng | Luồng đăng ký đã cũ: chọn vai trò công ty nay bắt buộc thông tin công ty; thiếu trang đăng ký nhà tuyển dụng, thành viên, lời mời, vai trò công ty, thêm quản trị viên. Các hình M1 cần vẽ lại từ mã | [Agent] | |
| 10 | Trung thực | high | Mục 4.4 (tex:1363), Kết luận chương 4 | "Hệ thống chạy được toàn bộ luồng nghiệp vụ" nhưng không có kế hoạch, bảng ca kiểm thử, ngày, phiên bản, kết quả đạt/trượt. Đếm `@Test` hiện có 270 (quyển: khoảng 250). Không thấy kết quả chạy của kịch bản 11 phần trong quyển | [Agent] | |
| 11 | Trung thực | high | Mục 3.6.3b (tex:1260) | Kết quả golden là của **mô hình trần** (chưa đổi alias, chưa che số, chưa cờ phủ định) trên GTX 1650, theo `docs/design/10`. Quyển đặt cạnh cấu hình rr-1.3 có che số và hệ số phủ định mà không nói rõ. Tài liệu gốc ghi golden không đo chất lượng xếp hạng | [Agent] | |
| 12 | Trung thực | high | Mục 3.6.3b | "CV thật cao hơn CV nhồi +0,22": nguồn T14 ghi +0,2127, tức +0,21 | [Agent] | |
| 13 | Trung thực | high | Bảng thời gian sinh CV | 4,39 s và 3,48 s trên RTX 3090 (6 CV): không tìm thấy kết quả đo trong các tệp md/json của `ai-service/extraction`, `infra`, `specs`, `docs` | [Agent] | |
| 14 | Bố cục | high | Mục 3.4.5, tex:1204 | Hình AI-6 còn là khung "Hình còn thiếu", lộ đường dẫn nội bộ trong bản in. Đã có `docs/diagrams/specs/14_AI/AI-6.json` để vẽ | [Agent] | |
| 15 | Trung thực | medium | Mục 3.6.3b | "Đổi họ tên, tên trường, năm sinh: chênh 0" chỉ đúng với S2/S3. S1 lệch tới 0,65% span | [Agent] | |
| 16 | Trung thực | medium | Kết luận chương 3 | "24–25/26 tình huống": S1 là 24/25, S2 và S3 là 25/26. Cần giải thích S1 có ít hơn một tiêu chí | [Agent] | |
| 17 | Trung thực | medium | Mục 3.4.2, Hạn chế | "Phần lớn quan hệ cấu trúc mới có bằng chứng từ một nguồn": `trang-thai-kb.md` ghi **mọi** quan hệ cấu trúc; 1.701 quan hệ qua luật đều là `EVIDENCED_BY` | [Agent] | |
| 18 | Trung thực | medium | Phần Kết quả đạt được, Kết luận chương 3 | "300 CV trong 1,3–1,5 giây" đo trước khi thêm C2–C4. Bảng dữ liệu có ghi chú, kết luận thì không | [Agent] | |
| 19 | Trung thực | medium | Mục 2.8.2 (tex:986) | "Gọi API Gateway qua HTTPS": không thấy cấu hình TLS trong `docker-compose.yml` và gateway | [Agent] | |
| 20 | Trung thực | medium | Mục 2.6, Hướng phát triển | Mã đã có chấm bất đồng bộ (`queueEvaluation`, trạng thái PENDING) và trả lời bằng giọng nói; quyển chưa mô tả, và ghi giọng nói là việc tương lai | [Agent] | |
| 21 | Trung thực | medium | Chương 1 và 2 | Không có trích dẫn nào trước chương 3. Nhận định thị trường, "phần lớn nền tảng tìm theo từ khoá", "học sâu giải quyết tốt", bảng khảo sát TopCV/ITviec/VietnamWorks/LinkedIn đều không nguồn, không ngày khảo sát | [Agent] | |
| 22 | Trung thực | medium | Danh mục tài liệu | [10]–[13] có trong danh mục nhưng không được trích dẫn | [Script] | |
| 23 | Trung thực | medium | Toàn bản | Chưa có `evidence/claims.csv`, `docs/ai-log.md`, `docs/sign-off.md`. Lịch sử repo cho thấy có AI tham gia nên cần nhóm tự ghi | [Script] | |
| 24 | Logic | medium | Mở đầu, Kết luận | Mục tiêu và yêu cầu không có mã, phần lớn không có ngưỡng; Kết luận không đối chiếu từng mục tiêu. Xem bảng chuỗi bên dưới | [Agent] | |
| 25 | Logic | medium | Mục 2.1.3 | Yêu cầu "trang dưới 2 giây", "hiển thị tốt trên điện thoại", "không mất sự kiện" chưa có kết quả đo trong quyển. Các ngưỡng không nêu căn cứ; ngưỡng đặt sau khi đo cần ghi rõ | [Agent] | |
| 26 | Logic | medium | Mục 1.4.2, 3.2.13 | Giới thiệu nDCG, Recall, MRR, Pearson, p95 nhưng không báo cáo. Đã có p95 (20,9 s, lần chạy v1) và nDCG trong báo cáo ablation; có thể dùng nếu nêu đúng giới hạn | [Agent] | |
| 27 | Logic | medium | Mục 3.6.3b | Chưa chứng minh BERTScore tốt hơn cách đơn giản hơn. Xem "Phản biện mạnh nhất" | [Agent] | |
| 28 | Bố cục | medium | Toàn bản | 113 hình/bảng có chú thích nhưng văn bản không dẫn số tới; nhiều chỗ viết "hình dưới đây" | [Script] | |
| 29 | Bố cục | medium | Mục 4.3 | Chỉ có ảnh, không có lời dẫn và giải thích. Ba ảnh (trang chủ, quản lý CV, quản lý đơn) lặp lại ở mục 2.7.4 | [Agent] | |
| 30 | Bố cục | medium | Chương 2 và 4 | Chương 2 khoảng 13.000 từ với 52 hình, chương 4 khoảng 1.000 từ, không có chương kiểm thử và đánh giá hệ thống riêng | [Agent] | |
| 31 | Bố cục | medium | Mục 2.2–2.4 | Đặc tả 8 use case nhưng biểu đồ hoạt động, tuần tự có 6, giao tiếp có 4. Cần vẽ thêm hoặc nêu lý do chọn | [Agent] | |
| 32 | Bố cục | medium | Mục 4.1 | Chỉ có một mục con 4.1.1 | [Script] | |
| 33 | Bố cục | medium | Phần đầu quyển | So với hồ sơ: thiếu Tóm tắt, Lời cam đoan, danh mục viết tắt, phân công công việc nhóm. `template.pdf` của thầy dường như cũng không có: hỏi giảng viên | [Agent] | |
| 34 | Trình bày | medium | Bản docx và PDF | Hai bản lệch nhau: docx lề trên/dưới 2,0 cm, giãn dòng 1,5; PDF lề 2,5 cm, giãn dòng 1,3. Hồ sơ: trên 2,5, dưới 3,0, giãn 1,3 | [Script] + [Agent] | |
| 35 | Trình bày | medium | Hình 2.39–2.42, 2.45, 2.17 | Chữ không đọc được ở khổ in (ảnh rộng 3.300–5.560 px in 14,4 cm; tỉ lệ thu nhỏ chênh tới 8,6 lần) | [Script] + [Agent] | |
| 36 | Trình bày | medium | Hình 2.17, 2.45 và cùng loại | Màu xanh và cam không có chú giải trong các hình đã xem | [Agent] | |
| 37 | Văn phong | medium | tex:602 và tex:910; tex:933 | Một loại hình hai tên: "Sơ đồ lớp" và "Biểu đồ lớp". | [Script] | |
| 38 | Văn phong | medium | tex:735, 1304, 1334, 1338, 1367 | Đường dẫn và tên quy trình nội bộ (`docs/RBAC.md` mục 10, `docs/KICH_BAN…`, Spec Kit) trong thân bài; người đọc không mở được | [Agent] | |
| 39 | Trung thực | low | `docs/diagrams/notes/02_KichBan/KB-M1.md:35` | Máy báo có mật khẩu; đã đọc, là tài khoản ví dụ `@hirelens.local`. Không thuộc quyển | [Script] | |
| 40 | Logic | low | Mục 2.2.1c ngoại lệ 9a | `apply` chỉ kiểm `PUBLISHED`; tin quá hạn được đổi sang EXPIRED theo chu kỳ mặc định 5 phút nên có khoảng trễ | [Agent] | |
| 41 | Logic | low | tex:751, 752 và 23 chỗ khác | Từ tuyệt đối ("mọi", "không bao giờ", "đảm bảo"): kiểm lại phạm vi đã thử | [Script] | |
| 42 | Bố cục | low | Mục 1.3 và 3.2 | Lý thuyết Transformer, LoRA, BGE-M3, BM25, BERTScore trình bày hai lần | [Agent] | |
| 43 | Trình bày | low | Danh mục tài liệu | Số thứ tự không theo lần trích đầu (bắt đầu từ [25]); thiếu ngày truy cập, trang, nhà xuất bản ở nhiều mục. Hồ sơ đề xuất IEEE | [Agent] | |
| 44 | Trình bày | low | Đầu trang PDF | Số trang thân bài ở góc trên phải; hồ sơ: giữa chân trang. Phông PDF là Liberation Serif, hồ sơ: Times New Roman | [Agent] | |
| 45 | Văn phong | low | Khoảng 43 đoạn, ví dụ tex:79, 278, 320, 1167 | Câu hoặc ô bảng rất dài | [Script] | |

Cột cuối do sinh viên tự viết.

Ứng viên của máy đã đọc và không giữ: trích dẫn [0] (là khoảng [0, 1]); "Markdown" ở docx:1204 (là đường dẫn `/**`); cỡ chữ 11 (style Normal đặt 13); "dưới đây là" (tex:730); "prompt", "tối ưu" (thuật ngữ). "Không thấy tài liệu tham khảo" khi chạy trên tex (máy không nhận `thebibliography`).

### Đính chính sau lần rà (2026-12-01)

- Cảnh báo 2: con số trên "50 CV thật" (company 0,849…) không dùng được. 14 trong 50 CV đó nằm trong dữ liệu huấn luyện của v4. Phần còn lại của cảnh báo giữ nguyên.
- Cảnh báo 3: "2 epoch" đúng với v4 (nhật ký dừng ở bước 224; 895 mẫu, lô hiệu dụng 8). Câu về lần thử 3 epoch là của v6.1. "530 mẫu" vẫn sai với v4.
- Cảnh báo 4: sai một phần. Mô hình MiniLM và các mức 0,75/0,25 chỉ thuộc chế độ `finetune`; chế độ triển khai `bertscore` dùng BERTScore theo mệnh đề với mức 1/0,5/0 (`rubric.py`). Công thức điểm cuối trong cảnh báo đúng.
- Cảnh báo 13: 4,39 s và 3,48 s có trong một dòng chú thích cấu hình `infra/gpu-remote`, nhưng không có dữ liệu thô.

Nội dung quyển đã đổi theo cảnh báo 1–4, 7–9 (phần chữ), 11, 12, 15, 16 (mục 2.1–2.3, 2.5.4, 2.6, 2.7, 3.1, 3.3.2, 3.5, 3.6, 3.7, Mở đầu, Kết luận) sau lần rà này và chưa được rà lại.

## Chuỗi mục tiêu

| Mục tiêu | Yêu cầu | Thiết kế | Cài đặt | Kiểm thử | Kết quả | Kết luận | Cùng mức? |
|---|---|---|---|---|---|---|---|
| Hệ thống cho 3 nhóm người dùng | 2.1.2 | 2.2–2.7 | 4.2, 4.3 | 4.4, chỉ liệt kê | Không có | "Xây dựng hệ thống…" | Kết luận chưa có kết quả đỡ |
| Trích xuất CV, chống bịa | 2.1.2, 2.1.3 | 3.3 | 3.3 | 3.6.1 | Của bản v1, CV tổng hợp | 0,2% | Không cùng phiên bản |
| Đối sánh hai tầng, có giải thích | 2.1.2, 2.1.3 | 3.4 | 3.4 | Golden, thời gian | Hành vi và tốc độ; chưa có chất lượng xếp hạng, chưa đánh giá phần giải thích | Nêu tốc độ, nhận thiếu nDCG | Gần đúng, thiếu điều kiện đo |
| Chấm phỏng vấn | 2.1.2 | 3.5 (khác mã) | 3.5 | 52 mẫu, `fast` | MAE 0,99 không phải cấu hình triển khai | "sai số khoảng 1 điểm" | Mạnh hơn bằng chứng |
| Microservice, phân quyền, thông báo, R2 | 2.1.3 | 2.5 (phân quyền cũ) | 4.1, 4.2 | 4.4, chỉ liệt kê | Không có | Có nêu | Kết luận chưa có kết quả đỡ |

## Kết luận, từng câu

| Câu | Chỗ đỡ | Cùng mức? |
|---|---|---|
| Xây dựng HireLens theo microservice, phân quyền, thông báo… | Chương 2, 4.2; không có kết quả kiểm thử | Chưa (#8, #10) |
| Qwen3-1.7B + LoRA, bịa 0,2% | Bảng 3.6.3a, bản v1, CV tổng hợp | Chưa (#1, #2) |
| Đối sánh có giải thích, 300 CV 1,3–1,5 s | Bảng thời gian, trước C2–C4 | Thiếu điều kiện (#18) |
| Đồ thị 1.710 kỹ năng từ ba nguồn, có phiên bản | `manifest.json` kb-2026-11-24 | Khớp |
| Chấm theo barem, sai số khoảng 1 điểm | README, `fast`, nhãn chưa xác minh | Chưa (#5, #6) |

## Phản biện mạnh nhất

"Tên đề tài dựa trên BERTScore, vậy BERTScore hơn cosine câu hay chỉ truy hồi ở đâu?" Quyển chưa trả lời (medium). Dự án có `research/reports/ablation/rerank_R_e2e_gpu`: nDCG@10 của P1 0,971, thay bằng cosine 0,949 (chênh −0,022, khoảng tin cậy [−0,065; 0,000]), không rerank 0,942. Nhưng chỉ có **3 truy vấn** trên dữ liệu tổng hợp và cấu hình rr-1.0, chưa đủ để kết luận hơn.

## Đã đối chiếu và khớp

Trọng số, cổng, hiệu chuẩn rr-1.3, K = 200, 300 đơn, RRF < 10, BM25 (`config/*.yaml`); số liệu bản chụp KB; bảng thời gian đối sánh; 824 kỹ năng (813 + 11) và 387 trường; r, α, dropout của `checkpoint-v4`; giới hạn 5 CV, 10 trang, 50 ký tự; link ký 5 phút; outbox SKIP LOCKED; đệm 60 giây; bảng chuyển trạng thái đơn; Java 17, Spring Boot 4.1, React 19, MySQL 8.4, Redis 7, RabbitMQ 4, pg16.

## Chưa kiểm

- Nội dung từng hình so với mã (chỉ xem mẫu vài trang; chưa soi 74 hình); tài liệu tham khảo có thật và đúng ý trích (không tra mạng); trùng lặp với tài liệu khác; phân công nhóm so với commit.
- Số gửi N = 50/20 từ backend, bộ chặn vòng lặp, ngưỡng sim 85, mức bằng chứng ev, HMAC.
- Đo tự động trên PDF (máy chưa có PyMuPDF). Chưa chạy lại test hoặc phép đo nào.

## Kết quả máy kiểm / Script findings

<!-- script-findings:start -->
Ngày chạy: 2026-11-30 · Commit: 5be9660 · Trường: Học viện Công nghệ Bưu chính Viễn thông (PTIT)
Gate đã chạy: honesty, logic, structure, format, style

Kết quả máy chỉ là ứng viên để đọc lại, không phải kết luận. / Script findings are candidates, not verdicts.

Tổng: 231 (cao 4, vừa 156, thấp 71)

### Trung thực / Honesty: 36
- [Script] [high] `docs/diagrams/notes/02_KichBan/KB-M1.md:35`: Lộ giá trị của 'Mật khẩu': …(10 ký tự, đã che). Thay bằng chỗ giữ chỗ như <TOKEN> hoặc ****; nếu tệp đã commit hoặc đã gửi đi, thu hồi và tạo lại khóa này.
- [Script] [high] `docs/reports/HireLens_BaoCao.docx:1533`: Trích dẫn [0] không có trong danh mục tài liệu tham khảo.
- [Script] [high] `docs/reports/HireLens_BaoCao.docx:1659`: Trích dẫn [0] không có trong danh mục tài liệu tham khảo.
- [Script] [medium] `evidence/claims.csv`: Chưa có sổ số liệu (claims.csv).
- [Script] [medium] `docs/ai-log.md`: Chưa có ai-log.
- [Script] [medium] `docs/sign-off.md`: Chưa có dòng xác nhận của sinh viên; cần tự đọc và tự ký trước khi gộp, gửi giảng viên hoặc chốt một phiên bản.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:153`: Số đo '1.7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:178`: Số đo '4.1' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:182`: Số đo '1.7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:184`: Số đo '8.4' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:256`: Số đo '2 giây' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:256`: Số đo '2 giây' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:383`: Số đo '4.000' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1191`: Số đo '1.7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1214`: Số đo '1.7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1216`: Số đo '8.4' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1216`: Số đo '60 giây' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1226`: Số đo '60 giây' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1241`: Số đo '5 phút' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1298`: Số đo '4.000' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1443`: Số đo '5 phút' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1445`: Số đo '60 giây' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1485`: Số đo '3.5' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1496`: Số đo '3.1' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1501`: Số đo '3.2' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1503`: Số đo '1.7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1503`: Số đo '1,7' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1507`: Số đo '3.3' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1508`: Số đo '4,2' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1508`: Số đo '1,6%' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1512`: Số đo '3.4' chưa có trong sổ số liệu; cần nguồn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1987`: Tài liệu [10] có trong danh mục nhưng chưa được trích dẫn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1988`: Tài liệu [11] có trong danh mục nhưng chưa được trích dẫn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1989`: Tài liệu [12] có trong danh mục nhưng chưa được trích dẫn.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1990`: Tài liệu [13] có trong danh mục nhưng chưa được trích dẫn.
- [Script] [low] `docs/gate-record.md`: Biên bản chưa có lần rà nào trong phiên mới ghi commit; chưa biết phần nào đã được rà.

### Logic: 25
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:151`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:171`: Khẳng định tuyệt đối (đảm bảo): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:258`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:377`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:438`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:523`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:813`: Khẳng định tuyệt đối (duy nhất): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1176`: Khẳng định tuyệt đối (duy nhất): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1202`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1204`: Khẳng định tuyệt đối (duy nhất): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1220`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1240`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1241`: Khẳng định tuyệt đối (không bao giờ): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1294`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1302`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1350`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1444`: Khẳng định tuyệt đối (duy nhất): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1445`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1455`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1456`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1457`: Khẳng định tuyệt đối (luôn): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1495`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1502`: Khẳng định tuyệt đối (luôn): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1504`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1559`: Khẳng định tuyệt đối (mọi): kiểm tra phạm vi đã đo có đủ không.

### Bố cục / Structure: 114
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1856`: Chỉ có một mục con dưới '4.1 Cài đặt hệ thống': '4.1.1 Môi trường và cấu hình triển khai'. Mỗi nhóm cần ít nhất hai mục con.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:171`: Bảng 1.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:203`: Bảng 2.1 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:425`: Bảng 2.10 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:455`: Bảng 2.11 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:480`: Bảng 2.12 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:524`: Bảng 2.13 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:589`: Bảng 2.14 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:634`: Bảng 2.15 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:675`: Bảng 2.16 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:736`: Bảng 2.17 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:797`: Bảng 2.18 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:842`: Bảng 2.19 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:221`: Bảng 2.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:887`: Bảng 2.20 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:917`: Bảng 2.21 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:950`: Bảng 2.22 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:994`: Bảng 2.23 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1031`: Bảng 2.24 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1067`: Bảng 2.25 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1170`: Bảng 2.26 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1370`: Bảng 2.27 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1417`: Bảng 2.28 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:235`: Bảng 2.3 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:252`: Bảng 2.4 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:276`: Bảng 2.5 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:308`: Bảng 2.6 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:337`: Bảng 2.7 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:369`: Bảng 2.8 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:399`: Bảng 2.9 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1578`: Bảng 3.1 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1602`: Bảng 3.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1633`: Bảng 3.3 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1681`: Bảng 3.4 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1703`: Bảng 3.5 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1778`: Bảng 3.6 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1791`: Bảng 3.7 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1808`: Bảng 3.8 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1842`: Bảng 3.9 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1858`: Bảng 4.1 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1891`: Bảng 4.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:506`: Hình 2.10 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:508`: Hình 2.11 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:510`: Hình 2.12 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:512`: Hình 2.13 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:514`: Hình 2.14 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:516`: Hình 2.15 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:521`: Hình 2.16 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1104`: Hình 2.17 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1111`: Hình 2.18 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1115`: Hình 2.19 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:275`: Hình 2.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1119`: Hình 2.20 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1123`: Hình 2.21 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1127`: Hình 2.22 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1131`: Hình 2.23 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1137`: Hình 2.24 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1141`: Hình 2.25 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1145`: Hình 2.26 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1149`: Hình 2.27 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1151`: Hình 2.28 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1153`: Hình 2.29 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:307`: Hình 2.3 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1155`: Hình 2.30 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1159`: Hình 2.31 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1161`: Hình 2.32 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1163`: Hình 2.33 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1165`: Hình 2.34 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1218`: Hình 2.35 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1222`: Hình 2.36 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1224`: Hình 2.37 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1232`: Hình 2.38 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1363`: Hình 2.39 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:336`: Hình 2.4 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1365`: Hình 2.40 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1367`: Hình 2.41 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1369`: Hình 2.42 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1416`: Hình 2.43 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1432`: Hình 2.44 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1434`: Hình 2.45 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1436`: Hình 2.46 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1438`: Hình 2.47 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1440`: Hình 2.48 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1463`: Hình 2.49 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:368`: Hình 2.5 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1465`: Hình 2.50 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1467`: Hình 2.51 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1472`: Hình 2.52 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:398`: Hình 2.6 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:424`: Hình 2.7 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:454`: Hình 2.8 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:479`: Hình 2.9 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1487`: Hình 3.1 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1568`: Hình 3.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1575`: Hình 3.3 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1664`: Hình 3.4 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1668`: Hình 3.5 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1678`: Hình 3.6 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1889`: Hình 4.1 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1936`: Hình 4.10 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1938`: Hình 4.11 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1940`: Hình 4.12 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1943`: Hình 4.13 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1945`: Hình 4.14 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1947`: Hình 4.15 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1950`: Hình 4.16 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1919`: Hình 4.2 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1921`: Hình 4.3 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1923`: Hình 4.4 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1925`: Hình 4.5 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1927`: Hình 4.6 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1929`: Hình 4.7 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1931`: Hình 4.8 có chú thích nhưng văn bản không dẫn tới và bàn luận.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1933`: Hình 4.9 có chú thích nhưng văn bản không dẫn tới và bàn luận.

### Trình bày / Format: 5
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx`: Lề top 2.0 cm, hồ sơ yêu cầu 2.5 cm.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx`: Lề bottom 2.0 cm, hồ sơ yêu cầu 3.0 cm.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx`: Cỡ chữ mặc định 11, hồ sơ yêu cầu 13.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:image43.png`: Ảnh được thu nhỏ theo các tỉ lệ chênh nhau tới 8.6 lần, nên chữ vẽ cùng cỡ sẽ in ra chênh tới 8.6 lần. Thu nhỏ nhiều nhất: image43.png (5560 px, in rộng 14.4 cm), image42.png (4498 px, in rộng 14.4 cm), image37.png (3960 px, in rộng 14.4 cm); ít nhất: image16.png (648 px, in rộng 14.4 cm). Xem các hình ở 100% trong PDF; vẽ hình đúng khổ in thay vì thu nhỏ cho vừa trang.
- [Script] [low] `docs/reports/latex/main.pdf`: Máy chưa có PyMuPDF; bỏ qua kiểm tra PDF.

### Văn phong / Style: 51
- [Script] [high] `docs/reports/HireLens_BaoCao.docx:1220`: Dấu hiệu văn phong (chat): 'dưới đây là'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1204`: Còn ký hiệu Markdown trong bản Word.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1441`: Dấu hiệu văn phong (hype): 'tối ưu'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1497`: Dấu hiệu văn phong (hype): 'tối ưu'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1506`: Dấu hiệu văn phong (hype): 'tối ưu'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1510`: Dấu hiệu văn phong (hype): 'tối ưu'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1516`: Dấu hiệu văn phong (tool): 'prompt'.
- [Script] [medium] `docs/reports/HireLens_BaoCao.docx:1087`: Một loại hình được gọi bằng nhiều tên: 'sơ đồ lớp' (docs/reports/HireLens_BaoCao.docx:1087); 'biểu đồ lớp' (docs/reports/HireLens_BaoCao.docx:1360). Chọn một tên và ghi vào docs/figures.md.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:91`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:92`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:94`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:120`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:123`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:148`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:151`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:153`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:155`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:157`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:159`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:171`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:200`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:269`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:519`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1088`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1117`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1135`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1139`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1169`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1202`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1206`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1208`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1212`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1220`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1226`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1229`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1230`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1235`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1414`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1453`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1470`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1480`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1484`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1490`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1491`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1497`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1498`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1502`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1503`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1508`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1513`: Đoạn có câu rất dài; kiểm tra độ rõ.
- [Script] [low] `docs/reports/HireLens_BaoCao.docx:1516`: Đoạn có câu rất dài; kiểm tra độ rõ.
<!-- script-findings:end -->

## Lần rà / Review run — Chương 5 (2026-12-05)

- Ngày / Date: 2026-12-05
- Commit: ac8abb9 (thư mục `docs/reports/final/C5/` chưa commit; đọc bản PDF 14:30 và bản docx 14:37, docx đang mở trong LibreOffice)
- Phạm vi / Scope: toàn văn / full ☐ — một phần / partial ☒: Chương 5 `Chuong5_CaiDat_TrienKhai.{pdf,docx}`, các hình trong `C5/figures`, `C5/logs`, đối chiếu với mã nguồn. Phụ lục đoạn mã chỉ xem số trang
- Phép kiểm toàn văn không chạy vì phạm vi: tổng 120 trang, tên đề tài trên bìa, danh mục 10–12 tài liệu tham khảo và tỷ lệ được trích dẫn, khớp số liệu giữa Mở đầu/Kết luận và Chương 5
- Thay đổi từ lần rà trước: Chương 5 là tệp mới, lần rà 2026-11-30 xét quyển cũ `HireLens_BaoCao.docx`
- Trường và căn cứ: PTIT, Khoa CNTT1; hồ sơ cộng đồng `.thesis/profile.md` và góp ý của thầy Quế ngày 05/12/2026 do sinh viên cung cấp. Không khẳng định quyển tuân thủ quy định
- Script `check_thesis.py`: không chạy (config trỏ tới quyển cũ, chương ở docx riêng); mọi cảnh báo dưới đây là [Agent]
- Phiên rà: phiên mới / new session ☒ (phiên này không soạn Chương 5)

Vị trí `pdf:N` là dòng trong bản trích `pdftotext -layout` của PDF; `docx:N` là đoạn thứ N có chữ trong docx.

| # | Gate | Mức | Vị trí | Nội dung | Nguồn | Quyết định của sinh viên |
|---|---|---|---|---|---|---|
| C5-1 | Trung thực / Logic | high | Hình 5.7; Bảng 5.1 "Mô hình AI"; Hình 5.1 "Qwen3-1.7B LoRA" | Hệ thống được chụp chạy mô hình **v4**: `/health` trả `model-v4-q4_k_m.gguf`, `prompt_version: v4` (`C5/logs/health.txt`); `docker-compose.yml:398-399` và `infra/gpu-remote/setup.sh:84` mặc định `v4`; `ai-service/models/cv-extraction/` chỉ có tệp v4. Chương 3 (`final/v7/3.3.2.tex`, `3.6.1.tex`, `3.7.tex`) trình bày v7 là mô hình được chọn. Chương 5 không nêu phiên bản, nên người đọc hiểu mô hình triển khai là mô hình đã đánh giá. Cần ghi rõ "hệ thống chạy v4, v7 chưa đóng gói GGUF" hoặc triển khai v7 rồi chụp lại | [Agent] | |
| C5-2 | Trung thực | medium | docx:90-94 (so với pdf:257, 266, 277) | Bản PDF ghi Hình 5.5–5.7 "dựng từ đầu ra lệnh docker compose ps / docker stats / curl kết hợp jq; phần đối sánh lọc các trường"; bản docx mới hơn đã bỏ các câu này. Ba hình được vẽ lại từ tệp log bằng `C5/src/render_terminal.py` (khung cửa sổ giả, nút màu), không phải ảnh chụp màn hình. Số liệu khớp log thật, nhưng bỏ chú thích thì hình trông như ảnh chụp, trái tinh thần góp ý số 5. Nên giữ lại câu ghi nguồn, hoặc thay bằng ảnh chụp terminal thật | [Agent] | |
| C5-3 | Trung thực | medium | Mục 5.2.2, 5.4 (pdf:145-151, 237-247), Hình 5.1, 5.2, 5.4 | Triển khai trên máy GPU RTX 3090 với cổng 42000–42003 và đường hầm SSH được mô tả như đã vận hành, nhưng mọi minh chứng chạy (Hình 5.5–5.9) là CPU trên máy phát triển; không có log `setup.sh`, `nvidia-smi` hay `/health` qua cổng 4200x (`C5/anh_can_bo_sung.md` thừa nhận). Hội đồng có thể hỏi bằng chứng. Nên nói rõ lần triển khai GPU diễn ra khi nào và minh chứng ở đâu, hoặc chuyển giọng văn sang "cấu hình được chuẩn bị" | [Agent] | |
| C5-4 | Cấu trúc | medium | Toàn chương | PDF 12 trang, dưới mức 15–20 trang/chương thầy nêu. Phần có thể bổ sung có minh chứng: ảnh chụp thật luồng gọi AI (tải CV → trích xuất, đối sánh với `n_cv > 0`), log `setup.sh` trên máy GPU, ảnh Swagger/FastAPI docs | [Agent] | |
| C5-5 | Trình bày | medium | Hình 5.1, 5.4 | Hai sơ đồ vẽ bằng script Python (`C5/src/svglib.py`, `d2_gpu_flow.py`) với biểu tượng sản phẩm, không theo ký pháp UML và không vẽ bằng công cụ mô hình hóa. Không phải ảnh AI sinh, nhưng Hình 5.1 thực chất là sơ đồ triển khai; nếu thầy coi đây là UML thì không đạt yêu cầu số 5. Chương đã nói đây là sơ đồ bổ sung cho biểu đồ triển khai UML ở Chương 2 (pdf:5-6); cần chắc Chương 2 có biểu đồ đó vẽ bằng Visual Paradigm. Nguồn của Hình 5.2 và 5.3 không có trong `C5/` | [Agent] | |
| C5-6 | Trình bày | low | Toàn chương | Không có trích dẫn tài liệu nào (0 mục `[n]`). Góp ý số 6 yêu cầu mọi tài liệu trong danh mục phải được trích dẫn; Chương 5 là chỗ tự nhiên để dẫn Docker, Spring Boot, FastAPI, llama.cpp nếu các tài liệu này nằm trong 10–12 mục | [Agent] | |
| C5-7 | Logic | low | pdf:242-247, Hình 5.4 | Văn bản và hình ghi 11 bước; `setup.sh` có 10 lời gọi `step` (dòng 54–190). Nếu tách bước kiểm tra `/health` thành bước riêng thì ghi rõ để người đọc đối chiếu được | [Agent] | |
| C5-8 | Trung thực | low | Hình 5.9, pdf:320-327 | Thư trong Mailpit sinh từ tài khoản và đơn ứng tuyển của dữ liệu khởi tạo (seed). Văn bản có nói rõ; chuẩn bị giải thích đây là dữ liệu kiểm thử chứ không phải "dữ liệu giả" theo góp ý số 5 | [Agent] | |
| C5-9 | Logic | low | Hình 5.7 | `/health` của cvmatch-ai trả `n_cv: 0, n_jd_open: 0`: lần chạy minh họa chưa có CV nào được đối sánh. Không mâu thuẫn với văn bản, nhưng Chương 5 không có hình nào cho thấy luồng AI chạy thật trên dữ liệu | [Agent] | |
| C5-10 | Văn phong | low | docx:90, 94; pdf:293-296 | "cùng stack" (từ tiếng Anh); hai dấu cách thừa "Hình 5.5  liệt kê", "Hình 5.7  trình bày" sau khi xóa chú thích; đoạn mở mục 5.5 chung chung ("có cấu trúc xác định, giúp mỗi mô-đun xử lý đúng nhiệm vụ") không nêu giao diện cụ thể | [Agent] | |
| C5-11 | Trình bày | low | `C5/*.pdf` | PDF (14:30) cũ hơn docx (14:37); xuất lại PDF trước khi nộp | [Agent] | |
| C5-12 | Trung thực | medium | Mục 5.4, pdf:230-233 | "Nếu điểm kiểm tra /health đã nhận được yêu cầu mà mô hình chưa sẵn sàng, dịch vụ trả mã 503" chỉ đúng với cv-extraction-ai (`ai-service/extraction/app/api/routes.py:37-42`). interview-ai luôn trả 200 với `status: ok` và cờ `model_loaded` (`ai-service/interview/service/src/api.py:154-176`); cvmatch-ai trả 503 khi kết nối CSDL lỗi (`degraded`), không phải khi mô hình chưa nạp (`cvmatch/api/app.py:249-254`). Nên viết riêng cho từng dịch vụ | [Agent] | |

### Đối chiếu yêu cầu của thầy (chỉ là đối chiếu, không phải kết luận đạt)

| Góp ý | Hiện trạng Chương 5 |
|---|---|
| Tiêu đề gọn, không có "Mã nguồn" | "CÀI ĐẶT VÀ TRIỂN KHAI HỆ THỐNG": không có chữ "Mã nguồn" |
| Bổ sung hình minh họa | 9 hình, 5 hình từ lần chạy ngày 05/12/2026; xem C5-2, C5-9 |
| Đoạn mở đầu chương, Kết luận chương | Có (pdf:2-6; mục 5.7) |
| 15–20 trang | 12 trang (C5-4) |
| UML vẽ bằng công cụ chuẩn | C5-5 |
| Ảnh, số liệu khớp code | Khớp, trừ phiên bản mô hình (C5-1) |
| Không dữ liệu giả | C5-2, C5-8 |
| Trích dẫn tài liệu | C5-6 |

### Đã đối chiếu và khớp

Phiên bản Spring Boot 4.1.1, Java 17, React 19, TypeScript 6, Vite 8 (`backend/pom.xml`, `frontend/package.json`); toàn bộ cổng ở Bảng 5.1 và việc gắn 127.0.0.1, profile `legacy` mở 3306 (`docker-compose.yml`); `cv-extraction-ai` và `gotenberg` không có healthcheck; `AI_URL` gán cứng ở interview-service; Dockerfile hai giai đoạn, `USER hirelens`; api-gateway không phụ thuộc `common`; outbox chỉ ở identity và recruitment; timeout 3 s/180 s và mã 413 (`AiJsonClient.java:13-21`); `MAX_ATTEMPTS = 12`, backoff 1, 2, 4 … 60 phút, chu kỳ 60 s (`CvMatchSync.java:38,262`, `CvMatchSyncListener.java:43`); 202 + PENDING/FAILED (`InterviewController.java:56`); `db-tunnel.sh` chờ 5 s; `setup.sh` dừng khi thiếu SERVICE_TOKEN/CVMATCH_HMAC_KEY; số liệu docker stats và docker compose ps khớp `C5/logs`.

### Đối chiếu bổ sung (cùng ngày, sau câu hỏi của sinh viên)

Khớp: 404/409 từ AI đối sánh → 409, lỗi HTTP khác → 502, mất kết nối → 503 (`CvMatchMatching.java:244-255`); recruitment-service không khởi động khi thiếu cấu hình R2 (`R2Properties.java`, `@Validated` + `@NotBlank`), liên kết tải tệp có thời hạn mặc định 5 phút (`presignTtl`); cvmatch-ai yêu cầu `X-Service-Token` (`cvmatch/api/app.py:60-78`); SSE qua `/stream` (`NotificationController.java:56`). Không khớp: xem C5-12.

### Chưa kiểm

Xác thực của kết nối SSE (chỉ thấy endpoint, chưa xem cấu hình bảo mật); nội dung Phụ lục đoạn mã; nội dung Hình 5.2, 5.3 so với mã.
