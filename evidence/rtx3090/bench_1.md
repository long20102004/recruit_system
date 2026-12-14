# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.039 | 0.569 | 0.499 | 0.624 | 62.4 |
| jd_to_cv | 10 | warm | 0.037 | 0.067 | 0.007 | 0.138 | 13.8 |
| jd_to_cv | 50 | cold | 0.057 | 0.441 | 0.235 | 0.526 | 10.5 |
| jd_to_cv | 50 | warm | 0.051 | 0.254 | 0.045 | 0.322 | 6.4 |
| jd_to_cv | 100 | cold | 0.078 | 0.559 | 0.198 | 0.656 | 6.6 |
| jd_to_cv | 100 | warm | 0.077 | 0.433 | 0.076 | 0.528 | 5.3 |
| jd_to_cv | 200 | cold | 0.129 | 1.036 | 0.216 | 1.185 | 5.9 |
| jd_to_cv | 200 | warm | 0.086 | 0.764 | 0.140 | 0.872 | 4.4 |
| jd_to_cv | 300 | cold | 0.130 | 1.339 | 0.215 | 1.493 | 5.0 |
| jd_to_cv | 300 | warm | 0.154 | 1.115 | 0.216 | 1.293 | 4.3 |
| cv_to_jd | 27 | cold | 0.016 | 0.180 | 0.036 | 0.217 | 8.0 |
| cv_to_jd | 27 | warm | 0.015 | 0.134 | 0.012 | 0.167 | 6.2 |
