# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.032 | 0.747 | 0.483 | 0.799 | 79.9 |
| jd_to_cv | 10 | warm | 0.035 | 0.068 | 0.006 | 0.135 | 13.5 |
| jd_to_cv | 50 | cold | 0.065 | 0.454 | 0.238 | 0.547 | 10.9 |
| jd_to_cv | 50 | warm | 0.050 | 0.261 | 0.045 | 0.328 | 6.6 |
| jd_to_cv | 100 | cold | 0.080 | 0.520 | 0.192 | 0.617 | 6.2 |
| jd_to_cv | 100 | warm | 0.054 | 0.378 | 0.070 | 0.450 | 4.5 |
| jd_to_cv | 200 | cold | 0.107 | 1.036 | 0.221 | 1.164 | 5.8 |
| jd_to_cv | 200 | warm | 0.137 | 0.801 | 0.174 | 0.959 | 4.8 |
| jd_to_cv | 300 | cold | 0.160 | 1.149 | 0.224 | 1.332 | 4.4 |
| jd_to_cv | 300 | warm | 0.342 | 1.126 | 0.217 | 1.492 | 5.0 |
| cv_to_jd | 27 | cold | 0.015 | 0.199 | 0.038 | 0.235 | 8.7 |
| cv_to_jd | 27 | warm | 0.015 | 0.136 | 0.011 | 0.168 | 6.2 |
