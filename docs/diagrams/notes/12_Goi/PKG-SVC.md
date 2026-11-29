# PKG-SVC — Sơ đồ gói tổng quan theo dịch vụ

**Bước 1.** Tổ chức các gói cấp 1 theo cấu trúc thực tế của hệ thống microservice trong `backend/pom.xml`, `frontend/src` và `ai-service/`: `frontend`, `api-gateway`, `identity-service`, `recruitment-service`, `interview-service`, `notification-service`, `common` và `ai-services`.

**Bước 2.** Bên trong mỗi gói dịch vụ, khai báo các gói con có lớp đại diện thật trong mã nguồn: `frontend` gồm `pages`, `api`, `context`; bốn dịch vụ Java gồm `controller`, `service`, `service.impl`, `repository`, `entity`, `dto`; riêng `recruitment-service` bổ sung `client`, `cvtemplate`, `storage`, `extraction`, `service.cvmatch`; gói `common` gồm `messaging`, `security`, `client`, `config`; gói `ai-services` gồm `cv-extraction-ai`, `cvmatch-ai`, `interview-ai`.

**Bước 3.** Thiết lập các quan hệ phụ thuộc (`dependency`) giữa các gói (không ghi nhãn trên đường nối theo quy tắc biểu đồ gói): `frontend` phụ thuộc `api-gateway`; `api-gateway` định tuyến tới 4 dịch vụ Java; 4 dịch vụ Java phụ thuộc `common`; `recruitment-service` phụ thuộc `cv-extraction-ai` và `cvmatch-ai`; `interview-service` phụ thuộc `interview-ai`; các dịch vụ nghiệp vụ gọi nội bộ tới `identity-service` và `recruitment-service`.

Ta được sơ đồ gói tổng quan theo dịch vụ:

## Bảng truy vết phần tử (gói chính)

| Gói / Phần tử | Loại | Nguồn truy vết |
|---|---|---|
| `frontend` (`pages`, `api`, `context`) | `package` | `frontend/src/App.tsx:1`, `frontend/src/api/client.ts:1`, `frontend/src/context/AuthContext.tsx:1` |
| `api-gateway` | `package` | `backend/api-gateway/src/main/resources/application.yml:1` |
| `identity-service` | `package` | `backend/identity-service/src/main/resources/application.yml:5` |
| `recruitment-service` (+ `cvtemplate`, `storage`, `extraction`, `service.cvmatch`) | `package` | `backend/recruitment-service/src/main/java/recruit/demo/cvtemplate/CvTemplate.java:1`, `storage/R2StorageService.java:1`, `extraction/pdf/PdfTextExtractor.java:1`, `service/cvmatch/CvMatchSync.java:1` |
| `interview-service` | `package` | `backend/interview-service/src/main/resources/application.yml:9` |
| `notification-service` | `package` | `backend/notification-service/src/main/resources/application.yml:5` |
| `common` (`messaging`, `security`, `client`, `config`) | `package` | `backend/common/src/main/java/recruit/demo/messaging/OutboxWriter.java:1`, `security/JwtService.java:1`, `client/IdentityServiceClient.java:1`, `config/AppProperties.java:1` |
| `ai-services` (`cv-extraction-ai`, `cvmatch-ai`, `interview-ai`) | `package` | `ai-service/extraction/app/main.py:9`, `ai-service/matching/service/src/cvmatch/cli.py:1`, `ai-service/interview/service/src/api.py:18` |
