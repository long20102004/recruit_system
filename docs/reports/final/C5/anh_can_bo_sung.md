# Ảnh Chương 5

Các Hình 5.5–5.9 đã được chụp từ hệ thống chạy thật ngày 05/12/2026 trên máy phát triển
(`docker compose --profile ai --profile cv-ai --profile match up -d --build`, AI chạy CPU).

| Hình | Tệp | Nguồn |
|---|---|---|
| 5.5 | `figures/H5-5_docker_compose_ps.png` | `logs/docker_compose_ps.txt`, dựng bằng `src/render_terminal.py` (in nguyên văn) |
| 5.6 | `figures/H5-6_docker_stats_ai.png` | `logs/docker_stats.txt` (thay cho nvidia-smi vì máy không có GPU) |
| 5.7 | `figures/H5-7_health_ai.png` | `logs/health.txt` |
| 5.8 | `figures/H5-8_rabbitmq_queues.png` | `src/capture_ui.py`, RabbitMQ UI localhost:15672 |
| 5.9 | `figures/H5-9_mailpit_email.png` | `src/capture_ui.py`, Mailpit localhost:8025; thư sinh ra khi tài khoản recruiter seed chuyển đơn #1 sang REVIEWING |

Nếu muốn ảnh nvidia-smi thật cho cấu hình GPU, chụp trên máy GPU thuê rồi thay Hình 5.6.
