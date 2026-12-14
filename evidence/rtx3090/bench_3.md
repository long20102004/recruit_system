# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.037 | 0.579 | 0.501 | 0.636 | 63.6 |
| jd_to_cv | 10 | warm | 0.036 | 0.068 | 0.006 | 0.136 | 13.6 |
| jd_to_cv | 50 | cold | 0.058 | 0.412 | 0.235 | 0.498 | 10.0 |
| jd_to_cv | 50 | warm | 0.038 | 0.200 | 0.034 | 0.255 | 5.1 |
| jd_to_cv | 100 | cold | 0.074 | 0.542 | 0.196 | 0.635 | 6.3 |
| jd_to_cv | 100 | warm | 0.056 | 0.442 | 0.084 | 0.516 | 5.2 |
| jd_to_cv | 200 | cold | 0.126 | 0.990 | 0.210 | 1.136 | 5.7 |
| jd_to_cv | 200 | warm | 0.105 | 0.771 | 0.143 | 0.897 | 4.5 |
| jd_to_cv | 300 | cold | 0.167 | 1.337 | 0.223 | 1.528 | 5.1 |
| jd_to_cv | 300 | warm | 0.171 | 1.138 | 0.220 | 1.334 | 4.4 |
| cv_to_jd | 27 | cold | 0.016 | 0.182 | 0.037 | 0.220 | 8.1 |
| cv_to_jd | 27 | warm | 0.019 | 0.129 | 0.012 | 0.167 | 6.2 |
