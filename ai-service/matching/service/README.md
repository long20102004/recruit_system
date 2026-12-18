# cvmatch

Dịch vụ đối sánh CV và JD cho backend Java. FastAPI nhận CV/JD đã trích xuất, PostgreSQL và pgvector lưu dữ liệu dẫn xuất, LightGBM xếp hạng các cặp. Hợp đồng HTTP được sinh từ [OpenAPI](openapi.json).

## Luồng dữ liệu và cấu hình

| Bước | Dữ liệu và cấu hình |
| --- | --- |
| Nạp CV | \`prep.yaml\` (\`prep-2.0\`). Chuẩn hóa, ẩn danh, gán nhãn hành động và vai trò từng span, tạo bằng chứng kỹ năng, văn bản full-text, vector tài liệu và ma trận token. |
| Nạp JD | Tách tiêu chí và nhóm kỹ năng AND/OR. Lưu \`jd_criterion\`, \`jd_skill_requirement\`, vector truy vấn và các token của tiêu chí. |
| Retrieve | \`retrieve.yaml\` (\`retrieve-2.0\`). PostgreSQL chạy ba nhánh Role, Skill và Semantic, sau đó hợp nhất bằng RRF với k = 60. Sourcing mặc định K = 200. Khi có \`include_cv_ids\` và danh sách có tối đa 300 ID phân biệt, chấm và trả toàn bộ pool đủ điều kiện. |
| Rerank | \`rr.yaml\` (\`rr-2.0\`). BERTScore Recall từ bge-m3 lớp 24, trạng thái tiêu chí và 27 feature A1–I4. Model F dùng LightGBM LambdaMART và isotonic để ánh xạ điểm lên thang 0–100. Khi BERTScore lỗi hoặc hết thời gian, Model L xử lý lượt đó và phản hồi ghi lý do trong \`degraded\`. |
| Explain | \`explain.yaml\` (\`explain-2.0\`). Đọc trạng thái đã lưu của run để tạo giải thích HR và phân tích cho ứng viên, kèm bằng chứng theo span và các phần token khớp. |

\`config/active.yaml\` chọn file cho từng bước. Hai file \`retrieve.yaml\` và \`rr.yaml\` khai báo trực tiếp các khóa ở cấp cao nhất. \`rr.yaml\` chọn revision \`2.0\` của Model F/L và isotonic trong \`config/models/\`. \`models.yaml\` chọn encoder, \`bertscore.yaml\` chọn lớp và cách chuẩn bị văn bản. Token được lưu fp16 nén Zstandard trong \`cv_span_tokens\` và \`jd_criterion_tokens\`.

## Chạy cục bộ

Cần Python 3.11, PostgreSQL 16 với pgvector 0.8 trở lên và một snapshot KB. Chạy từ thư mục service.

\`\`\`bash
python -m pip install -e ".[dev]"
docker compose up -d
export CVMATCH_DB_URL=postgresql://cvmatch:cvmatch@127.0.0.1:5433/cvmatch
export CVMATCH_HMAC_KEY=local-dev-key
export CVMATCH_DEVICE=cpu
cvmatch db migrate
cvmatch kb import ../kb-builder/out/snapshot/kb-2026-11-24
cvmatch api serve --port 8003
\`\`\`

Dùng \`CVMATCH_ONTOLOGY_VERSION\` nếu chọn snapshot khác. Dùng \`--fake-encoder\` với API hoặc demo để kiểm tra luồng trên CPU. FakeEncoder chỉ phù hợp cho kiểm thử chức năng.

### Demo và sandbox

\`\`\`bash
cvmatch demo seed --fake-encoder
cvmatch demo serve
# Chay o cua so khac
cvmatch demo scenarios
cvmatch demo postman
CVMATCH_FAKE_ENCODER=1 python -m pytest -q -m live
\`\`\`

Demo tạo 300 CV, 10 bản cập nhật và 30 JD tổng hợp trong database \`cvmatch_demo\`. Mở \`http://127.0.0.1:8090/docs\` hoặc import collection và environment sinh trong \`data/demo/postman/\`. Dùng \`cvmatch demo inspect <run_id>\` xem lại kết quả, hoặc \`cvmatch demo show <id>\` xem JSON gốc. Sandbox dùng cùng pipeline và database riêng để so sánh nhiều CV với một JD. [Hướng dẫn sandbox](tools/sandbox/README.md)

## API

| Phương thức | Đường dẫn | Công dụng |
| --- | --- | --- |
| POST | \`/cv\`, \`/cv/batch\`, \`/jd\` | Nạp dữ liệu. CV trùng trả ID đã có, JD có nội dung không đổi giữ version. |
| PATCH | \`/cv/{cv_id}\`, \`/jd/{jd_id}/status\` | Đổi tùy chọn nhận gợi ý của CV hoặc trạng thái JD. |
| DELETE | \`/cv/{cv_id}\` | Xóa CV và các dữ liệu dẫn xuất. |
| GET | \`/jd/{jd_id}/criteria\` | Lấy \`jd_version\` và các tiêu chí mới nhất để recruiter chọn \`criterion_id\`. |
| POST | \`/match/jd/{jd_id}\` | Nhận \`K\`, \`N\`, \`include_cv_ids\`, \`exclude_cv_ids\`, lọc cứng và \`critical_criteria\`. |
| POST | \`/match/cv/{cv_id}\` | Xếp hạng JD đang mở. Nhận \`include_jd_ids\`, \`exclude_jd_ids\`, lọc địa điểm và hình thức làm việc. |
| POST | \`/match/cv:preview\` | Chạy match và giải thích trong giao dịch rollback để xem trước với CV tạm. |
| GET | \`/match/{run_id}/cv/{cv_id}/explain\`, \`/match/{run_id}/jd/{jd_id}/explain\` | Giải thích HR hoặc ứng viên từ run đã lưu. \`force=true\` tạo lại giải thích. |
| GET | \`/health\`, \`/jobs/{job_id}\` | Sức khỏe dịch vụ hoặc kết quả tác vụ nền. |

\`critical_criteria\` chỉ áp dụng cho lượt match đó. Tiêu chí quyết định chưa đạt có thể hạ band và gắn cờ `gated`. Với kỹ năng được đánh dấu critical, CV có đủ mô tả kinh nghiệm/dự án (`gate.informative_min_bullets`) mà không tìm thấy kỹ năng ở đâu cũng bị chặn mềm (`critical_not_found`, tắt bằng `gate.critical_not_found_blocks`); CV quá sơ sài chỉ gắn cờ xác minh. Thứ tự ưu tiên band, trạng thái cổng trong band, rồi điểm thô giảm dần. Tiêu chí còn thiếu bằng chứng hoặc chỉ đạt một phần tạo cờ cần xác minh. Cờ tách theo nguồn: `critical_not_met`, `critical_not_found`, `critical_needs_verification` cho tiêu chí recruiter đánh dấu; `requirement_not_met`, `needs_verification` cho yêu cầu cứng bắt buộc trong `gate.hard_types`. Điểm một cặp không phụ thuộc các CV khác trong lượt (BERTScore tính riêng từng CV). Điểm hiển thị vẫn là điểm isotonic. \`views\` được tiếp nhận và trả cảnh báo \`views_ignored\`.

Các item giữ \`score\`, \`band\` (\`high\` từ 70, \`mid\` từ 40, còn lại \`low\` theo config mặc định), \`cap_applied\`, \`flags\`, \`features\` và \`skills.met/partial/missing\`. \`features\` chứa các giá trị v2 hoặc \`null\` khi thiếu dữ liệu. Explain giữ \`sections\`, đồng thời thêm tiêu chí, bằng chứng và đóng góp. \`/health\` trả thêm \`model_rev\` và \`token_store\`.

## Rerank 6.0

- Model F dùng `rerank-12` gồm title_match, responsibility_coverage, responsibility_in_role, criteria_coverage, document_similarity, relevant_experience, months_since_relevant, level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth và preferred_skill_coverage. Model L dùng `rerank-L8` gồm level_fit, core_tech_evidence, required_skill_coverage, required_skill_depth, preferred_skill_coverage, relevant_experience_kb, months_since_relevant_kb và document_similarity khi BERTScore lỗi hoặc quá thời gian.
- BERTScore đo chức danh, trách nhiệm, mức liên quan của từng công việc và mức khớp toàn JD. document_similarity đo cosine tài liệu. Các feature còn lại dùng cấp bậc, công nghệ và thời gian có cấu trúc. domain_match hỗ trợ giải thích miền nghiệp vụ.
- Giải thích HR nêu đoạn khớp miền và công việc chứa bằng chứng trách nhiệm, kèm độ liên quan. Giải thích ứng viên đánh dấu bằng chứng trách nhiệm nằm ở công việc khác nghề.

## Nâng cấp và triển khai

Chạy \`cvmatch db migrate\` để áp dụng các migration đến 014. Với JD đã nạp theo v2, chạy `python -m cvmatch.ingest.jd.backfill_tokens` để bổ sung token cho nhóm kỹ năng và miền nghiệp vụ. Dữ liệu \`prep-1.x\` cần nạp lại để sinh tiêu chí, vector và token v2. Nếu Java đang quản lý liên kết \`cv_id\`, dùng luồng backfill của backend để đồng bộ lại các ID. Với kho độc lập, dùng \`cvmatch reprocess cv --from A8\` và \`cvmatch reprocess jd\`. Các run đã lưu vẫn có thể xem lại giải thích đã cache hoặc bản tóm tắt từ điểm và kỹ năng đã lưu.

\`\`\`bash
docker build -t cvmatch-ai .
\`\`\`

Image CPU chạy \`cvmatch api prod\`, đợi Postgres, migrate, nạp KB nếu thiếu và làm nóng encoder cùng hai ranker. PostgreSQL duy trì các chỉ mục retrieval. Đặt \`CVMATCH_DB_URL\`, \`CVMATCH_KB_DIR\`, khóa \`CVMATCH_HMAC_KEY\` và \`CVMATCH_SERVICE_TOKEN\` khi chạy production. Mọi endpoint trừ \`/health\` yêu cầu header \`X-Service-Token\`. Mount thư mục cache Hugging Face để dùng lại bge-m3.

Sinh lại hợp đồng từ code mà không cần DB.

\`\`\`bash
python -c "import json; from pathlib import Path; from cvmatch.api.app import create_app; Path('openapi.json').write_text(json.dumps(create_app(token='', env='dev').openapi(), ensure_ascii=False, indent=2)+chr(10), encoding='utf-8')"
\`\`\`

## Đánh giá và huấn luyện

\`\`\`bash
cvmatch eval export-features --pairs pairs.jsonl --out features.csv --url "$EVAL_DB_URL"
cvmatch eval train-ranker --features features.csv --out ./trained-models --model-rev my-revision --report training.json
\`\`\`

Mỗi dòng của \`pairs.jsonl\` có \`jd_id\`, \`cv_id\`, \`grade\`, \`label_source\` và \`split\`. Export đọc các CV/JD đã nạp trong DB đánh giá và ghi feature cùng lý do thiếu. Train xuất hai ranker và hai bộ isotonic theo revision đã chọn. Dùng \`cvmatch api run-e2e --help\`, \`cvmatch eval bench --help\` hoặc \`cvmatch eval golden --help\` để kiểm tra luồng và thời gian chạy.

## Kiểm thử

Chạy \`python -m pytest -q -p no:cacheprovider --basetemp <thu-muc-tam>\` với Postgres tại \`CVMATCH_DB_URL\` và \`CVMATCH_FAKE_ENCODER=1\`. Test tích hợp tạo database riêng cho từng test. Marker \`live\` dùng API demo đang chạy, marker \`gpu\` dùng bge-m3 thật.
