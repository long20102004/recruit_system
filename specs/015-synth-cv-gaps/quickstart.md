# Quickstart: 015-synth-cv-gaps

Chạy từ `ai-service/extraction`, dùng `.venv/bin/python`.

```bash
# 1. Ghép hồ sơ (US1)
.venv/bin/python -m training.synth.compose_v7c --out data/synth_v7c --n 110 --seed 20261205

# 2. Render ra PDF, trích văn bản bằng PdfTextExtractor, đối chiếu nhãn (US2)
.venv/bin/python -m training.synth.extract_v7c --synth data/synth_v7c

# 3. Build tập train mới (US3)
.venv/bin/python -m training.build_dataset_v7c --out data/retrain_v7c --synth data/synth_v7c --max-synth-ratio 0.30

# Kiểm tra
.venv/bin/python -m pytest tests/training/test_compose_v7c.py tests/training/test_extract_v7c.py tests/training/test_build_dataset_v7c.py -q
sha256sum data/retrain_v7/full/* | sha256sum   # phải giống trước khi chạy
```

Kết quả mong đợi:

- `data/synth_v7c/summary.json`: 90–110 hồ sơ `ok`; mỗi nhóm đạt ≥90% tỷ lệ mục tiêu.
- `data/retrain_v7c/full/summary.json`: synth ≤30%; dev và test giữ nguyên sha256.
