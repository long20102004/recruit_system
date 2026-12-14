# Đo lại trên một GPU: RTX 3090 (2026-12-12)

Mục đích: mọi số liệu suy luận trong Chương 3 dùng cùng một GPU. Trước đó trích xuất được đo trên RTX 5060 Ti (`evidence/ft-compare-v8`), chi phí trên D6 đo trên GTX 1650 4 GB. Môi trường: `env.txt`. Claude Code chạy các lệnh trên máy do tác giả thuê, theo yêu cầu của tác giả; các dòng `g3090-*` trong `evidence/claims.csv` để trống cột `verified` chờ tác giả chạy lại hoặc xác nhận.

| Trong báo cáo | File | Cách chạy |
|---|---|---|
| Bảng 3.3, 3.4, Hình 3.4 | `extraction/results.json`, `extraction/report.md` | `eval.run_models_server` (llama-server b12966, `-c 12288 -np 1 -ngl 99`), chấm bằng `tools.label_review.rescore --run` với nhãn tác giả đã đối chiếu |
| Bảng 3.5, số CV theo mức F1 | `summary.json` | Cùng lần chạy; `*_r2` là lần chạy thứ hai để kiểm tra độ ổn định |
| Kiểm tra với cùng lời nhắc | `extraction/hf_same_prompt.json` | `eval.eval_v8_gpu` (Unsloth 4 bit, lời nhắc v7, tối đa 2.048 token, lô 4) |
| Bảng 3.6 | `scorers.json` | `ai-service/matching/service/research/experiments/scorer_compare.py --batch 16 --repeats 3` |
| Bảng 3.7 | `bench_1.md` … `bench_5.md`, trung vị ở `summary.json` | `cvmatch demo seed` rồi `cvmatch eval bench --threads 6` (A1, B4, B1, B2), 5 tiến trình riêng |

Ghi chú:

- Mô hình tinh chỉnh tải từ Hugging Face, sha256 `ab3cea6a…`, là bản đã đánh giá trước đó. GGUF của mô hình nền được tạo lại từ cùng snapshot và cùng phiên bản llama.cpp vì bản cũ đã mất cùng máy thuê trước; sha256 khác bản cũ (`5f59ace7…` so với `350fd7ee…`) nên đầu ra có thể lệch nhẹ ngoài ảnh hưởng của GPU.
- Giải mã tham lam nhưng đổi GPU làm 18/50 đầu ra của mô hình tinh chỉnh và 39/50 của mô hình nền thay đổi. Trên cùng máy, hai lần chạy cho đầu ra giống hệt nhau.
- Mã so sánh năm mô hình của lần đo cũ không còn trong kho. `scorer_compare.py` được viết lại: số tình huống đạt ở S2 và S3 trùng lần đo cũ; ở S1 ba cross-encoder đạt ít hơn (23, 21, 21 so với 24, 24, 23).
- `bench_full7.md` là lần đo phụ với đủ bảy đặc trưng, không dùng trong báo cáo.
- Dự đoán từng CV chứa thông tin cá nhân, nằm ở `ai-service/extraction/data/ft_compare/run_v8_3090/` (gitignore).
