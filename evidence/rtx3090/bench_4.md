# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.040 | 0.566 | 0.506 | 0.625 | 62.5 |
| jd_to_cv | 10 | warm | 0.024 | 0.047 | 0.005 | 0.091 | 9.1 |
| jd_to_cv | 50 | cold | 0.036 | 0.441 | 0.237 | 0.496 | 9.9 |
| jd_to_cv | 50 | warm | 0.051 | 0.258 | 0.045 | 0.327 | 6.5 |
| jd_to_cv | 100 | cold | 0.079 | 0.550 | 0.193 | 0.647 | 6.5 |
| jd_to_cv | 100 | warm | 0.078 | 0.437 | 0.073 | 0.534 | 5.3 |
| jd_to_cv | 200 | cold | 0.137 | 1.037 | 0.217 | 1.194 | 6.0 |
| jd_to_cv | 200 | warm | 0.146 | 0.759 | 0.141 | 0.928 | 4.6 |
| jd_to_cv | 300 | cold | 0.174 | 1.318 | 0.215 | 1.515 | 5.1 |
| jd_to_cv | 300 | warm | 0.148 | 1.125 | 0.232 | 1.297 | 4.3 |
| cv_to_jd | 27 | cold | 0.018 | 0.180 | 0.035 | 0.219 | 8.1 |
| cv_to_jd | 27 | warm | 0.015 | 0.139 | 0.012 | 0.174 | 6.4 |
