# Chạy interview-ai và cv-extraction trên Google Colab

Notebook: [`hirelens_ai_colab.ipynb`](hirelens_ai_colab.ipynb). Hai service AI chạy trên GPU T4 của Colab, đứng sau Caddy (bắt buộc `X-Service-Token`) và được mở ra ngoài qua Cloudflare Quick Tunnel. cvmatch-ai và cvmatch-db vẫn chạy local bằng Docker.

## Chuẩn bị (một lần)

1. Mở notebook trên Colab: File → Upload notebook, hoặc mở từ GitHub, nhánh `dev_hocnv`.
2. Runtime → Change runtime type → **T4 GPU**.
3. Vào Secrets (biểu tượng 🔑), thêm hai secret và bật *Notebook access* cho cả hai:
   - `SERVICE_TOKEN`: phải **giống hệt** `SERVICE_TOKEN` trong `.env` ở laptop.
   - `HF_READ_TOKEN`: token chỉ đọc có quyền vào repo private `hocnguyen1102/hirelens-cv-extraction`.

## Mỗi phiên

1. Trên Colab: Runtime → **Run all**. Lần đầu mất khoảng 10–15 phút: cài gói, tải `model-finetune` (1,1 GB) và BERT, tính calibration BERTScore. Nếu không có bản `llama-cpp-python` dựng sẵn cho GPU, notebook tự biên dịch, mất thêm khoảng 20–30 phút.
2. Ô [7] in ra hai dòng như sau. Dán vào `.env` ở laptop, thay cho giá trị cũ:
   ```
   AI_URL=https://<random>.trycloudflare.com/interview
   CV_EXTRACTION_URL=https://<random>.trycloudflare.com/extraction
   ```
3. Trên laptop, chạy stack nhưng bỏ hai service AI local, vì Colab đã thay chúng:
   ```bash
   docker compose up -d --build --scale interview-ai=0 --scale cv-extraction-ai=0
   ```
4. Khi không dùng Colab nữa, xóa hoặc comment hai dòng trên trong `.env`, rồi chạy lại `docker compose up -d --build`. Backend sẽ quay về các service AI local.

## Giới hạn

- **URL đổi sau mỗi lần chạy lại notebook.** Mỗi lần như vậy phải sửa `.env` và chạy lại `docker compose up -d` để backend nhận URL mới.
- Phiên Colab dài tối đa khoảng 12 giờ và bị ngắt khi để yên lâu. Ô [8] in trạng thái định kỳ, nhưng không bảo đảm giữ được phiên.
- Colab miễn phí đôi khi không cấp GPU. Không có GPU thì ô [1] báo lỗi.
- Không chia sẻ URL kèm `SERVICE_TOKEN`. Thiếu token, Caddy trả về 401.
- Log của từng service nằm trong `/content/logs/` trên Colab.
