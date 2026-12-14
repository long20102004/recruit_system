# Đo thời gian match theo cỡ pool (S05)

- Thiết bị: `cuda`, 6 luồng torch · kho: 300 CV · rerank toàn bộ pool (K = N = n)
- `cold`: lần đầu với pool đó (cache token BERTScore chỉ ở RAM, chưa có) · `warm`: chạy lại ngay

| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| jd_to_cv | 10 | cold | 0.034 | 0.575 | 0.520 | 0.624 | 62.4 |
| jd_to_cv | 10 | warm | 0.024 | 0.046 | 0.005 | 0.093 | 9.3 |
| jd_to_cv | 50 | cold | 0.036 | 0.440 | 0.238 | 0.496 | 9.9 |
| jd_to_cv | 50 | warm | 0.051 | 0.259 | 0.044 | 0.328 | 6.6 |
| jd_to_cv | 100 | cold | 0.081 | 0.561 | 0.195 | 0.660 | 6.6 |
| jd_to_cv | 100 | warm | 0.082 | 0.436 | 0.074 | 0.537 | 5.4 |
| jd_to_cv | 200 | cold | 0.129 | 1.043 | 0.222 | 1.192 | 6.0 |
| jd_to_cv | 200 | warm | 0.137 | 0.771 | 0.142 | 0.930 | 4.7 |
| jd_to_cv | 300 | cold | 0.168 | 1.341 | 0.222 | 1.534 | 5.1 |
| jd_to_cv | 300 | warm | 0.169 | 1.130 | 0.216 | 1.323 | 4.4 |
| cv_to_jd | 27 | cold | 0.016 | 0.171 | 0.036 | 0.207 | 7.7 |
| cv_to_jd | 27 | warm | 0.015 | 0.132 | 0.012 | 0.165 | 6.1 |
