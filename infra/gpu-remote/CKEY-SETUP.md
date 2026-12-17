# Dựng 3 module AI trên máy GPU ckey.vn cho backend AWS (một lệnh)

Backend Java và database matching chạy trên AWS (`ubuntu@16.179.253.32`). Máy GPU thuê ở ckey.vn chỉ chạy 3 module AI. Backend gọi các module qua một URL công khai.

```
Backend AWS (api.hirelens.dpdns.org)
   │ HTTP http://<IP>:<cổng vLLM>/{interview,extraction,cvmatch}/...
   ▼
Máy GPU ckey: Caddy :8000  (ckey public cổng 8000 ra ngoài ở mục "vLLM API")
   ├─ /interview/*  → 127.0.0.1:8100  interview-ai     (BERTScore, cuda)
   ├─ /extraction/* → 127.0.0.1:8101  cv-extraction-ai (llama.cpp GGUF v9)
   └─ /cvmatch/*    → 127.0.0.1:8103  cvmatch-ai       (bge-m3, cuda)
                         └─ Postgres trên AWS 16.179.253.32:5433 (nối thẳng, không tunnel)
```

Máy ckey là container: không có Docker, không có systemd. Ngoài SSH, ckey chỉ public hai cổng: cổng 8000 (mục "vLLM API") và cổng 7681 (TTYD). Vì vậy dùng một cổng và chia theo đường dẫn. Caddy không kiểm tra token, còn cvmatch-ai vẫn tự kiểm `SERVICE_TOKEN`.

## 1. Thuê máy

- Template: chọn bất kỳ template CUDA nào, script tự cài nvcc 12.8. Đã chạy được với `cuda-12.4.1-runtime-ubuntu22.04`.
- GPU có VRAM ≥ 12 GB. Đã thử RTX 5060 Ti 16 GB.
- Disk 30 GB. Dựng xong còn trống khoảng 14 GB.
- Ghi lại 3 thông tin trên trang quản lý: lệnh SSH (`ssh root@<IP> -p <SSH>`), cổng của mục **vLLM API** (`<PUB>`) và mật khẩu root.

## 2. Chạy (từ laptop, ở gốc repo)

```bash
CKEY_PASS='<mật khẩu root>' ./infra/gpu-remote/ckey-setup.sh <IP> <SSH> <PUB>
# ví dụ: CKEY_PASS='...' ./infra/gpu-remote/ckey-setup.sh 171.235.163.188 10065 10042
```

Script tự làm các việc sau:
1. Cài SSH key bằng mật khẩu (cần `sshpass`).
2. Đọc compute capability của GPU để chọn `CUDA_ARCH`.
3. Lấy `SERVICE_TOKEN`, `CVMATCH_HMAC_KEY`, `CVMATCH_DB_PASSWORD` và `HF_READ_TOKEN` từ `.env` trên AWS. Các giá trị này không hiện ra màn hình.
4. Đẩy `ai-service/` lên bằng tar qua SSH.
5. Chạy [ckey/remote-bootstrap.sh](ckey/remote-bootstrap.sh) ở chế độ nền trên máy GPU.
6. Chờ cả 3 `/health`, rồi chạy `update-ai-url.sh` trên AWS và kiểm tra từ AWS.

Điều kiện: laptop SSH được vào AWS bằng key. Không cần Docker, KB hay model trên laptop.

Muốn dựng mà không trỏ AWS sang máy này: thêm `NO_AWS_UPDATE=1`.

## 3. Thời gian đo được (2026-12-17, RTX 5060 Ti, EPYC 64 vCPU)

Các bước chạy song song. Mốc giây tính từ lúc bắt đầu bootstrap.

| Bước | Xong lúc | Ghi chú |
|---|---|---|
| Đẩy code + secret | 10 s (tính từ lúc chạy script) | |
| Caddy | 1 s | |
| uv + Python 3.11 | 5 s | |
| Tải GGUF v9 từ HF (1,1 GB) | 65 s | |
| venv matching / interview (torch cu130) | 91 s / 98 s | interview lên ngay |
| apt (nvcc 12.8, build-essential, libgomp1) | 208 s | cvmatch chờ bước này vì cần `libgomp.so.1` |
| **Build llama-cpp-python CUDA** | **765 s** | **chiếm phần lớn thời gian** |
| Cả 3 `/health` OK, cập nhật AWS, backend restart xong | **867 s ≈ 14,5 phút** | |

**Lần 2 (2026-12-17, RTX 5060 Ti, Xeon E5-2680 v4, quota 6,72 CPU), dùng wheel build sẵn:**

| Bước | Xong lúc |
|---|---|
| Caddy / uv / tải wheel / tải GGUF | 1 s / 11 s / 15 s / 44 s |
| venv matching / interview (interview bật luôn) | 102 s / 107 s |
| venv extraction (wheel + thư viện CUDA từ pip) | 150 s |
| `apt-get update` (mirror của máy chậm) | 197 s |
| Cả 3 `/health` OK, cập nhật AWS, backend restart xong | **395 s ≈ 6,6 phút** |

Lần này mất khoảng 80 s vì extraction phải chờ apt để có `libgomp` (lỗi đã sửa, xem mục 7). Với script hiện tại, không bước nào phải chờ apt nữa. **Ước tính khoảng 4–5 phút.**

Từ 2026-12-17, bootstrap tải wheel build sẵn (mục 6) thay cho bước apt nvcc và bước build llama.cpp. Đã đo từng bước của nhánh mới: tải wheel 22 s, cài wheel cùng thư viện CUDA từ pip 24 s; apt chỉ còn `libgomp1`. Đường dài nhất giờ là venv torch (khoảng 1,5 phút) cộng lần đầu nạp BERT và bge-m3. **Ước tính tổng khoảng 4–5 phút**; con số này chưa đo bằng một lần dựng đầy đủ trên máy mới. Nếu tải wheel lỗi, script tự quay về build tại chỗ (khoảng 14,5 phút như bảng trên).

## 4. Dùng hằng ngày

| Việc | Lệnh |
|---|---|
| Trạng thái | `ssh -p <SSH> root@<IP> /root/ai-services.sh status` |
| Tiến độ bootstrap | `ssh -p <SSH> root@<IP> cat /root/logs/bootstrap.log` |
| Log | `/root/logs/{interview,extraction,matching,caddy}.log`, `/root/logs/step-<bước>.log` |
| Khởi động lại 1 service | `/root/ai-services.sh restart-one <interview\|extraction\|matching\|caddy>` |
| Chỉ đổi URL trên AWS | `ssh ubuntu@16.179.253.32 'cd recruit_system && ./update-ai-url.sh <url-interview> <url-extraction> <url-cvmatch>'` |

## 5. Trước khi trả máy (bắt buộc: máy chứa secret)

```bash
ssh -p <SSH> root@<IP> '/root/ai-services.sh stop; rm -rf /root/recruit_system /root/data /root/logs /root/.cache /root/wheel-build /root/wheels /root/*.sh /root/Caddyfile'
ssh-keygen -R "[<IP>]:<SSH>"
```

Sau đó tắt máy trên trang ckey. Backend AWS sẽ báo lỗi khi gọi AI cho tới lần thuê sau.

## 6. Wheel llama-cpp-python build sẵn

[ckey/build-wheel.sh](ckey/build-wheel.sh) build một wheel dùng chung cho sm_86 (RTX 30xx), sm_89 (RTX 40xx), sm_120 (RTX 50xx) và PTX compute_120 cho GPU đời mới hơn. Wheel build với `GGML_NATIVE=OFF` để không phụ thuộc CPU của máy build. Chạy trên máy GPU sau khi bootstrap xong:

```bash
ssh -p <SSH> root@<IP> 'nohup /root/build-wheel.sh > /root/logs/build-wheel.log 2>&1 &'
```

Kết quả build ngày 2026-12-17:

| Mục | Giá trị |
|---|---|
| File | `llama_cpp_python-0.3.38-py3-none-linux_x86_64.whl`, 616 MB |
| SHA256 | `6bb9c9e487202f83083383eba0b78197bfd1ce18f38313fa000e5250a84f1d09` |
| Kernel có sẵn (`cuobjdump`) | SASS `sm_86`, `sm_89`, `sm_120a` (150 kernel mỗi loại); PTX `sm_120a` |
| Thời gian build | 3.904 giây (khoảng 65 phút) trên container 7,68 CPU, kể cả khi bị tạm dừng nhường CPU cho service |
| Thử trên RTX 5060 Ti | Nạp model 0,8 s, đủ 29/29 lớp lên GPU, sinh token 194 token/giây (bằng bản build tại chỗ) |
| Bản lưu trên laptop | `~/.local/share/hirelens/wheels/` |

Lưu ý:
- llama.cpp tự đổi `120` thành `120a` (bản dành riêng cho Blackwell), nên PTX là `sm_120a`. PTX dạng này không tự biên dịch lại cho GPU đời sau. Mục `120-virtual` vì vậy không đem lại khả năng chạy trên GPU mới hơn. Gặp GPU ngoài 30xx/40xx/50xx thì build tại chỗ.
- Wheel lớn vì `libggml-cuda.so` (120 MB) bị chép 6 lần: thư mục `lib/` và `llama_cpp/lib/`, mỗi nơi có thêm hai bản ứng với hai symlink `.so.1` và `.so.1.0.0`.
- Chưa thử được trên RTX 30xx/40xx.
- Wheel nằm trên HF ở `wheels/llama_cpp_python-0.3.38-py3-none-linux_x86_64.whl` (commit `ec63bf0`). `remote-bootstrap.sh` tải file này bằng `HF_READ_TOKEN` và kiểm SHA256. Thư viện CUDA lúc chạy (`libcudart`, `libcublas`, `libcublasLt` 12.8) lấy từ các gói pip `nvidia-cuda-runtime-cu12` và `nvidia-cublas-cu12`; `ai-services.sh` đưa chúng vào `LD_LIBRARY_PATH`.
- Muốn bỏ qua wheel và build tại chỗ: chạy bootstrap với `LLAMA_WHEEL=` (để rỗng).
- Đổi phiên bản llama-cpp-python: chạy `build-wheel.sh` với `LLAMA_VER` mới, upload lên HF bằng `hf upload`, rồi sửa `LLAMA_WHEEL` và `LLAMA_WHEEL_SHA` trong `remote-bootstrap.sh`.

## 7. Lỗi đã gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| SSH key đang dùng được bỗng báo `Permission denied` | Ngay sau khi khởi tạo, ckey khởi động lại container và ghi đè `/root/.ssh/authorized_keys` | Chạy lại với `CKEY_PASS`, script tự cài lại key |
| cvmatch hoặc extraction chết với `libgomp.so.1: cannot open shared object file` | Image không có libgomp. Lightgbm (cvmatch) và `libllama.so` (extraction) đều cần thư viện này. Chờ apt thì có máy mất hơn 3 phút chỉ cho `apt-get update` | Bootstrap chép `libgomp.so.1` đi kèm torch (venv matching) sang `/root/lib`; `ai-services.sh` đưa `/root/lib` vào `LD_LIBRARY_PATH`. Đã thử llama.cpp chạy được với bản libgomp này |
| Máy mới thuê không vào được (SSH, TTYD, vLLM đều hết thời gian chờ, cả từ laptop lẫn AWS), dù trang báo "Hoạt động" | Máy đối tác chưa chuyển cổng ra Internet (gặp với máy 42.113.141.163) | Đợi khoảng 5 phút; vẫn không vào được thì trả máy, thuê máy đối tác khác |
| Interview không lên được ở cổng 8000 | `src/bootstrap.py` gắn cứng cổng 8000, trong khi Caddy đang giữ cổng này | `ai-services.sh` gọi `prepare()` rồi tự chạy uvicorn ở 8100 |
| Extraction chậm gấp khoảng 8 lần (CV 1.771 ký tự mất 14,8 s thay vì 1,8 s), GPU chỉ bận khoảng 5% | Container bị giới hạn **7,68 CPU** (`/sys/fs/cgroup/cpu.max`) dù `nproc` báo 64. Một lần build song song (ví dụ build wheel) chiếm hết CPU. Vòng lặp sinh token của llama-cpp-python chạy trên CPU nên bị nghẽn | Không build khi đang có người dùng. `build-wheel.sh` đã chạy ở nice 19 và giới hạn số job theo quota |
| URL công khai báo `connection refused` | Caddy chưa chạy | `/root/ai-services.sh restart-one caddy` |
