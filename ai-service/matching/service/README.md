# cvmatch

Dịch vụ đối sánh CV và JD cho backend Java (HireLens). FastAPI nhận CV / JD đã bóc tách, PostgreSQL + pgvector lưu dữ liệu, bge-m3 tính vector, LightGBM xếp hạng. Hợp đồng HTTP: [openapi.json](openapi.json).

## Đọc code từ đâu

Code nằm trong `src/cvmatch/`, chia theo đúng thứ tự xử lý:

```
cvmatch/
├── web_api/                    HTTP API cho backend (bắt đầu đọc ở app.py)
├── shared/                     dùng chung: cấu hình, database, model AI, knowledge base, xử lý chữ, BERTScore
├── stage1_prepare_documents/   bước 1: đọc, chuẩn hoá, tách tiêu chí, tính vector, lưu CV / JD
│   ├── cv/                     cv_pipeline.py liệt kê step01 ... step10
│   └── jd/                     jd_pipeline.py liệt kê step01 ... step09
├── stage2_find_candidates/     bước 2: tìm nhanh ứng viên từ cả kho (3 nhánh + gộp RRF)
├── stage3_score_and_rank/      bước 3: BERTScore, trạng thái tiêu chí, 12 feature, LightGBM, điểm 0-100
├── stage4_explain/             bước 4: lời giải thích cho HR và ứng viên
├── evaluation/                 công cụ đánh giá và train (offline)
├── demo/                       môi trường demo với dữ liệu giả
└── command_line.py             lệnh `cvmatch`; mỗi bước có commands.py riêng
```

Mỗi file mở đầu bằng vài dòng nói file làm gì, nằm ở bước nào; các chỗ khó có comment kèm ví dụ số.

### Đi theo một request `POST /match/jd/{jd_id}` (HR tìm ứng viên)

| Thứ tự | File | Việc |
| --- | --- | --- |
| 1 | `web_api/app.py` → `match_jd` | đọc request, gọi dịch vụ |
| 2 | `web_api/matching_service.py` → `MatchingService.match_jd` | mở kết nối, giữ khoá đọc, đóng gói kết quả |
| 3 | `stage3_score_and_rank/rank_candidates.py` → `rerank_jd_to_cvs` | điều phối bước 2 và 3 |
| 4 | `stage2_find_candidates/find_candidates.py` → `run_retrieval` | lọc cứng, 3 nhánh, gộp RRF → K ứng viên |
| 5 | `stage3_score_and_rank/step1_load_cv_facts.py` | đọc dữ liệu đã tính sẵn của các CV |
| 6 | `stage3_score_and_rank/step2_bertscore.py` | BERTScore từng tiêu chí với từng câu CV |
| 7 | `step3_criterion_status.py`, `step3_responsibility_status.py` | đạt / một phần / không đạt / không rõ cho từng tiêu chí |
| 8 | `step4_job_relevance.py`, `step4_features.py` | 12 feature của mỗi cặp |
| 9 | `step5_ranker_model.py`, `step6_final_score.py` | LightGBM → điểm 0-100, nhóm, cổng yêu cầu bắt buộc, thứ tự |

Lời giải thích (`GET /match/{run_id}/cv/{cv_id}/explain`) đi qua `stage4_explain/load_saved_result.py` → `build_explanation.py` → `for_hr.py`. Nạp CV (`POST /cv`) đi qua `stage1_prepare_documents/cv/cv_import_service.py` → `cv_pipeline.py`.

### Thuật ngữ

| Từ | Nghĩa |
| --- | --- |
| tiêu chí | một yêu cầu tách từ JD: một câu trách nhiệm, một nhóm kỹ năng, số năm, bằng cấp, ngoại ngữ... |
| BERTScore | độ giống nghĩa giữa hai câu, tính từ vector từng token của bge-m3 (giải thích ở `shared/bertscore/__init__.py`) |
| RRF | cách gộp nhiều danh sách xếp hạng chỉ dựa trên thứ hạng (`stage2_find_candidates/step3_merge_branches.py`) |
| feature | một con số mô tả một khía cạnh của cặp JD - CV, đầu vào của model xếp hạng |
| knowledge base (KB) | từ điển kỹ năng, chức danh, cấp bậc, ngành học, dựng bằng `../kb-builder` |
| model F / L | LightGBM 12 feature (bình thường) / 8 feature không cần BERTScore (dự phòng) |
| bộ phiên bản | (phiên bản KB, phiên bản luồng xử lý, model vector): chỉ so CV và JD cùng bộ phiên bản |

## Cấu hình

`config/active.yaml` chọn file cho từng phần: `preprocess.yaml` (bước 1), `retrieve.yaml` (bước 2), `rerank.yaml` (bước 3), `bertscore.yaml`, `explain.yaml`, `models.yaml`. Ý nghĩa từng khoá được ghi ở `src/cvmatch/shared/settings.py`. Model đã train nằm trong `config/models/` (`lgbm-F-6.5.txt`, `iso-F-6.5.json`...).

## Chạy cục bộ

Cần Python 3.11, PostgreSQL 16 với pgvector 0.8 trở lên và một bản chụp KB. Chạy từ thư mục này.

```bash
python -m pip install -e ".[dev]"
docker compose up -d                      # PostgreSQL + pgvector ở cổng 5433
export CVMATCH_DB_URL=postgresql://cvmatch:cvmatch@127.0.0.1:5433/cvmatch
export CVMATCH_HMAC_KEY=local-dev-key
export CVMATCH_DEVICE=cpu
cvmatch db migrate
cvmatch kb import ../kb-builder/out/snapshot/kb-2026-12-25-2
cvmatch api serve --port 8003
```

`--fake-encoder` (hoặc `CVMATCH_FAKE_ENCODER=1`) dùng encoder giả, chạy được không cần GPU nhưng điểm BERTScore không có ý nghĩa; chỉ dùng để kiểm luồng.

### Demo và sandbox

```bash
cvmatch demo seed --fake-encoder
cvmatch demo serve
cvmatch demo scenarios        # chạy ở cửa sổ khác
cvmatch demo postman
```

Demo tạo 300 CV, 10 bản cập nhật và 30 JD giả trong database `cvmatch_demo`. Mở `http://127.0.0.1:8090/docs`, hoặc import file Postman trong `data/demo/postman/`. Sandbox ([hướng dẫn](tools/sandbox/README.md)) dùng cùng luồng xử lý trên database riêng để so nhiều CV với một JD.

## API

| Phương thức | Đường dẫn | Công dụng |
| --- | --- | --- |
| POST | `/cv`, `/cv/batch`, `/jd` | Nạp dữ liệu. CV trùng trả mã đã có; JD không đổi giữ phiên bản. |
| PATCH | `/cv/{cv_id}`, `/jd/{jd_id}/status` | Bật / tắt nhận gợi ý của ứng viên, đổi trạng thái JD. |
| DELETE | `/cv/{cv_id}` | Xoá CV và dữ liệu dẫn xuất. |
| GET | `/jd/{jd_id}/criteria` | Tiêu chí của bản JD mới nhất (để recruiter chọn tiêu chí critical). |
| POST | `/match/jd/{jd_id}` | Tìm và chấm ứng viên: `K`, `N`, `include_cv_ids`, `exclude_cv_ids`, lọc cứng, `critical_criteria`. |
| POST | `/match/cv/{cv_id}` | Gợi ý JD đang mở cho một CV. |
| POST | `/match/cv:preview` | Xem trước với CV tạm (mọi thứ rollback, không lưu). |
| GET | `/match/{run_id}/cv/{cv_id}/explain`, `/match/{run_id}/jd/{jd_id}/explain` | Lời giải thích cho HR / ứng viên. `force=true` dựng lại. |
| GET | `/health`, `/jobs/{job_id}` | Tình trạng dịch vụ, kết quả việc chạy nền. |

Mỗi item trả về có `score` (0-100), `band` (`high` từ 70, `mid` từ 40, còn lại `low`), `gated` / `cap_applied` (bị cổng yêu cầu bắt buộc chặn), `flags`, `features` và `skills.met/partial/missing`. Cờ: `critical_not_met`, `critical_not_found`, `critical_needs_verification` cho tiêu chí recruiter đánh dấu; `requirement_not_met`, `needs_verification` cho yêu cầu bắt buộc thường. Điểm của một cặp không phụ thuộc các CV khác trong lượt.

## Triển khai

```bash
docker build -t cvmatch-ai .
```

Image chạy `cvmatch api prod`: chờ PostgreSQL, chạy migration, nạp KB nếu thiếu, làm nóng model. Đặt `CVMATCH_DB_URL`, `CVMATCH_KB_DIR`, `CVMATCH_HMAC_KEY`, `CVMATCH_SERVICE_TOKEN` khi chạy production; mọi endpoint trừ `/health` cần header `X-Service-Token`. Mount thư mục cache Hugging Face để dùng lại bge-m3.

Đổi KB / cách chuẩn hoá / model: `cvmatch reprocess cv --from A5|A8|A10` và `cvmatch reprocess jd` (ghi song song, bản cũ giữ nguyên). Thiếu vector token cho tiêu chí JD: `python -m cvmatch.stage1_prepare_documents.jd.fill_missing_tokens`.

Sinh lại `openapi.json` (không cần database):

```bash
python -c "import json; from pathlib import Path; from cvmatch.web_api.app import create_app; Path('openapi.json').write_text(json.dumps(create_app(token='', env='dev').openapi(), ensure_ascii=False, indent=2)+chr(10), encoding='utf-8')"
```

## Đánh giá và train

```bash
cvmatch eval export-features --pairs pairs.jsonl --out features.csv --url "$EVAL_DB_URL"
cvmatch eval train-ranker --features features.csv --out ./trained-models --model-rev my-revision --report training.json
```

Mỗi dòng `pairs.jsonl` có `jd_id`, `cv_id`, `grade`, `label_source`, `split`. Xem thêm `cvmatch eval --help`.

## Kiểm thử

```bash
python -m pytest -q -p no:cacheprovider
```

Cần PostgreSQL tại `CVMATCH_DB_URL` cho test tích hợp (mỗi test tạo database riêng; không có thì bị bỏ qua). `tests/regression/test_api_snapshot.py` so toàn bộ đầu ra API với ảnh chụp đã lưu: đổi tên / sắp xếp lại code thì phải còn xanh; cố ý đổi kết quả thì chạy lại với `CVMATCH_UPDATE_SNAPSHOT=1` và xem diff. Marker `gpu` dùng bge-m3 thật (`pytest -m gpu`), marker `live` gọi API demo đang chạy.
