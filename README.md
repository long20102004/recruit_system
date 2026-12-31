# HireLens: hệ thống tuyển dụng ngành CNTT có hỗ trợ AI

> **Mã nguồn đầy đủ nằm ở nhánh [`develop`](https://github.com/long20102004/recruit_system/tree/develop).** Nhánh `main` chỉ chứa bản khởi tạo và trang giới thiệu này.

**English summary.** HireLens is a graduation project by a team of three at PTIT. It extracts structured profiles from CVs with a fine-tuned Qwen3-1.7B model, matches CVs with job descriptions, and scores interview practice answers. The platform runs as Spring Boot microservices with a React frontend and three Python AI services. The full source code is on the [`develop`](https://github.com/long20102004/recruit_system/tree/develop) branch.

**Mục lục:** [Tính năng](#tính-năng) · [Demo](#demo) · [Kiến trúc](#kiến-trúc) · [Trích xuất CV](#trích-xuất-cv) · [Phân quyền](#phân-quyền) · [Công nghệ](#công-nghệ) · [Chạy thử](#chạy-thử) · [Nhóm thực hiện](#nhóm-thực-hiện) · [Tài liệu](#tài-liệu)

## Tính năng

| Vai trò | Chức năng chính |
|---|---|
| **Ứng viên** | Tải CV (PDF/DOCX) và kiểm tra thông tin AI trích xuất, tạo CV theo mẫu, xem việc phù hợp với CV, ứng tuyển, luyện phỏng vấn có chấm điểm |
| **Nhà tuyển dụng** | Đăng tin, quản lý đơn ứng tuyển, xếp hạng ứng viên theo tin tuyển dụng, nhập CV hàng loạt, quản lý thành viên và vai trò trong công ty |
| **Quản trị viên** | Duyệt công ty, quản lý tài khoản, mẫu CV, ngân hàng câu hỏi và phân quyền |

Ba module AI:

1. **Trích xuất CV:** chuyển file CV thành hồ sơ có cấu trúc.
2. **Đối sánh CV và tin tuyển dụng:** chấm mức phù hợp, chỉ ra kỹ năng đã có và còn thiếu.
3. **Chấm phỏng vấn:** chấm câu trả lời theo barem, chỉ ra ý đã nêu và ý còn thiếu.

## Demo

Ảnh chụp từ ứng dụng đang chạy ngày 29/11/2026; giao diện hiện tại có thể khác một vài chi tiết.

### Tải CV và kiểm tra thông tin AI trích xuất

![Màn hình tải CV và kiểm tra thông tin AI trích xuất](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-04.png)

### Các màn hình khác

| | |
|---|---|
| ![Trang chủ ứng viên](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-01.png)<br>**Trang chủ ứng viên** | ![Việc làm phù hợp với CV](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-06.png)<br>**Việc làm phù hợp với CV** |
| ![Tạo và sửa CV theo mẫu](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-05.png)<br>**Tạo và sửa CV theo mẫu** | ![Kết quả luyện phỏng vấn](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-07.png)<br>**Kết quả luyện phỏng vấn** |
| ![Xếp hạng ứng viên theo tin tuyển dụng](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-10.png)<br>**Xếp hạng ứng viên theo tin tuyển dụng** | ![Quản lý tin tuyển dụng](https://raw.githubusercontent.com/long20102004/recruit_system/6099f7c/docs/reports/figures/M-UI-11.png)<br>**Quản lý tin tuyển dụng** |

## Kiến trúc

```mermaid
flowchart LR
    FE["Frontend<br/>React"] --> GW["API Gateway<br/>Spring Cloud Gateway"]
    GW --> ID["Identity<br/>tài khoản, phân quyền"]
    GW --> RC["Recruitment<br/>CV, việc làm, ứng tuyển"]
    GW --> IV["Interview<br/>phiên phỏng vấn"]
    GW --> NT["Notification<br/>thông báo, email"]
    RC --> M1["AI trích xuất CV"]
    RC --> M2["AI đối sánh CV"]
    IV --> M3["AI chấm phỏng vấn"]
    ID & RC & IV -->|sự kiện| MQ[RabbitMQ] --> NT
    ID & RC & IV --> RD[(Redis)]
```

- Mỗi service Java có database MySQL riêng, không truy cập database của service khác.
- Các service gọi nhau qua OpenFeign, còn thông báo đi qua RabbitMQ theo mẫu transactional outbox.
- Ba module AI là các service Python độc lập; module đối sánh dùng PostgreSQL với pgvector.

## Trích xuất CV

```mermaid
flowchart LR
    A["PDF / DOCX"] --> B["Đọc chữ theo bố cục,<br/>tách cột"] --> C["Qwen3-1.7B<br/>đã fine-tune"] --> D["Hậu kiểm và<br/>đối chiếu CV gốc"] --> E["Hồ sơ<br/>có cấu trúc"] --> F["Ứng viên<br/>kiểm tra và lưu"]
```

- **Đọc file:** thuật toán XY-cut khôi phục thứ tự đọc của CV nhiều cột. CV dạng ảnh scan chưa được hỗ trợ.
- **Mô hình:** Qwen3-1.7B tinh chỉnh bằng LoRA, lượng tử hóa GGUF Q4_K_M và chạy bằng llama.cpp.
- **Hậu kiểm:** chuẩn hóa dữ liệu và loại bỏ các mục không xuất hiện trong CV gốc.

Kết quả trên tập kiểm thử 60 CV, cả hai mô hình đều chạy qua cùng bước hậu kiểm:

| Chỉ số | Qwen3-1.7B gốc | Sau fine-tune |
|---|---:|---:|
| **Macro F1** | 0,57 | **0,85** |
| F1 tên công ty | 0,75 | 0,91 |
| F1 trường học | 0,77 | 0,93 |
| F1 kỹ năng | 0,59 | 0,82 |
| F1 chứng chỉ | 0,24 | 0,59 |
| Tỷ lệ kết quả hợp lệ | 83% | 100% |

Số liệu gốc: [`evidence/ft-compare-v9/results.json`](https://github.com/long20102004/recruit_system/blob/develop/evidence/ft-compare-v9/results.json) (phương án B, sau hậu kiểm).

## Phân quyền

- Quyền được cấp theo **màn hình và hành động** (xem, sửa, xóa); backend kiểm tra ở từng API.
- Một người có thể có nhiều vai trò, quyền là hợp của các vai trò đó.
- Mỗi công ty tự tạo vai trò, mời thành viên qua email và chỉ truy cập dữ liệu tuyển dụng của mình.

Chi tiết: [`docs/RBAC.md`](https://github.com/long20102004/recruit_system/blob/develop/docs/RBAC.md).

## Công nghệ

| Phần | Công nghệ |
|---|---|
| Backend | Java 17, Spring Boot 4, Spring Security, Spring Cloud Gateway, OpenFeign, Flyway |
| Frontend | React 19, TypeScript, Vite |
| AI | Python, FastAPI, Qwen3-1.7B (LoRA, llama.cpp), bge-m3, BERTScore, LightGBM |
| Dữ liệu | MySQL, PostgreSQL + pgvector, Redis, Cloudflare R2 |
| Hạ tầng | Docker Compose, RabbitMQ |

## Chạy thử

```bash
git clone -b develop https://github.com/long20102004/recruit_system.git
cd recruit_system
cp .env.microservices.example .env   # điền các biến bắt buộc
docker compose up -d --build
```

Cần có tài khoản Cloudflare R2 và token đọc mô hình trích xuất CV trên Hugging Face (repo mô hình đang để riêng tư). Các bước đầy đủ, cách chạy AI trên GPU và cách xử lý sự cố nằm trong [README của nhánh `develop`](https://github.com/long20102004/recruit_system/blob/develop/README.md).

## Nhóm thực hiện

Đồ án tốt nghiệp, Học viện Công nghệ Bưu chính Viễn thông (PTIT), 2026.

| Thành viên | Phụ trách chính |
|---|---|
| [Hocnv0204](https://github.com/Hocnv0204) | Module trích xuất CV; phân quyền, tài khoản và thông báo ở backend |
| nguyenloc | Module đối sánh CV với tin tuyển dụng |
| [long20102004](https://github.com/long20102004) | Module phỏng vấn |

## Tài liệu

- [Backend](https://github.com/long20102004/recruit_system/blob/develop/backend/README.md)
- [Các module AI](https://github.com/long20102004/recruit_system/blob/develop/ai-service/README.md): [trích xuất CV](https://github.com/long20102004/recruit_system/blob/develop/ai-service/extraction/README.md), [đối sánh](https://github.com/long20102004/recruit_system/blob/develop/ai-service/matching/service/README.md), [phỏng vấn](https://github.com/long20102004/recruit_system/blob/develop/docs/Module3_Interview_Flow.md)
- [Đặc tả từng tính năng](https://github.com/long20102004/recruit_system/tree/develop/specs)
