# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.043 | 0.562 | 0.491 | 0.625 | 62.5 |
| jd_to_cv | 10 | warm | 0.035 | 0.067 | 0.006 | 0.136 | 13.6 |
| jd_to_cv | 50 | cold | 0.058 | 0.441 | 0.227 | 0.527 | 10.5 |
| jd_to_cv | 50 | warm | 0.051 | 0.268 | 0.044 | 0.336 | 6.7 |
| jd_to_cv | 100 | cold | 0.079 | 0.558 | 0.195 | 0.654 | 6.5 |
| jd_to_cv | 100 | warm | 0.077 | 0.438 | 0.076 | 0.534 | 5.3 |
| jd_to_cv | 200 | cold | 0.124 | 1.067 | 0.213 | 1.212 | 6.1 |
| jd_to_cv | 200 | warm | 0.137 | 0.761 | 0.141 | 0.919 | 4.6 |
| jd_to_cv | 300 | cold | 0.166 | 1.321 | 0.217 | 1.510 | 5.0 |
| jd_to_cv | 300 | warm | 0.172 | 1.143 | 0.221 | 1.338 | 4.5 |
| cv_to_jd | 27 | cold | 0.016 | 0.200 | 0.038 | 0.237 | 8.8 |
| cv_to_jd | 27 | warm | 0.017 | 0.143 | 0.011 | 0.177 | 6.5 |
