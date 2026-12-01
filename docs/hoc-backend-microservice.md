# Tài liệu học: backend, cơ sở dữ liệu, microservice và xử lý PDF/DOCX của HireLens

Mục tiêu: giải thích được hệ thống backend được dựng bằng gì, vì sao chọn như vậy, các dịch vụ nói chuyện với nhau thế nào, và hệ thống đọc, sinh tệp PDF/DOCX ra sao. Mỗi phần có giải thích, chỗ trong mã, câu hay bị hỏi và nguồn học.

Số liệu và tên lớp lấy từ mã nhánh `hocnv/thesis-review` ngày 01/12/2026. Các liên kết đã được kiểm tra mở được cùng ngày.

---

## Phần 1. Bức tranh tổng thể

### Các thành phần

| Thành phần | Cổng | Vai trò | Lưu trữ |
|---|---|---|---|
| api-gateway | 8080 | Điểm vào duy nhất của giao diện, định tuyến theo đường dẫn | Không |
| identity-service | 8081 | Tài khoản, đăng nhập, JWT, phân quyền, công ty (thành viên, lời mời), nhật ký | MySQL `hirelens_identity` |
| recruitment-service | 8082 | Công ty, tin tuyển dụng, CV, mẫu CV, đơn ứng tuyển, đối sánh, tệp | MySQL `hirelens_recruitment`, Cloudflare R2 |
| interview-service | 8083 | Ngân hàng câu hỏi, phiên luyện phỏng vấn, kết quả chấm | MySQL `hirelens_interview` |
| notification-service | 8084 | Nhận sự kiện, lưu thông báo, đẩy thời gian thực, gửi email | MySQL `hirelens_notification` |
| cv-extraction-ai | 8001 | Trích xuất CV (Python) | Không |
| cvmatch-ai | 8003 | Đối sánh CV – việc làm (Python) | PostgreSQL 16 + pgvector |
| interview-ai | 8000 | Chấm câu trả lời phỏng vấn (Python) | Không |
| Redis 7 | 6380 | Bộ nhớ đệm thông tin người dùng và quyền | Bộ nhớ |
| RabbitMQ 4 | 5672 | Kênh sự kiện thông báo | Hàng đợi bền |
| Gotenberg 8 | 3100 | Chuyển DOCX sang PDF (LibreOffice) | Không |
| Mailpit | 1025 | SMTP giả khi phát triển | Không |

Mỗi MySQL chạy trong một container riêng (cổng 3307–3310 trên máy phát triển). Toàn bộ hạ tầng khai báo trong `docker-compose.yml`.

### Một yêu cầu đi qua hệ thống thế nào

Ví dụ: nhà tuyển dụng đổi trạng thái một đơn sang "Mời phỏng vấn".

1. Trình duyệt gửi `PATCH /api/applications/{id}/status` kèm `Authorization: Bearer <JWT>` tới gateway (8080).
2. Gateway khớp tiền tố `/api/applications/**` và chuyển nguyên yêu cầu tới recruitment-service (8082).
3. `JwtAuthenticationFilter` kiểm chữ ký và hạn của JWT, lấy mã người dùng, rồi đọc thông tin người dùng (loại tài khoản, công ty, vai trò, quyền) từ Redis. Không có trong Redis thì gọi identity-service qua `/internal/users/{id}` và lưu lại 60 giây.
4. `@PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")` kiểm quyền theo màn hình và hành động.
5. Tầng service kiểm đơn thuộc công ty của người gọi (không thì 404), kiểm bước chuyển trạng thái hợp lệ, rồi trong **cùng một giao dịch**: cập nhật đơn, ghi lịch sử, ghi sự kiện vào bảng `outbox_events`.
6. Sau khi giao dịch xong, tiến trình nền (mỗi giây) đẩy sự kiện lên RabbitMQ.
7. notification-service nhận sự kiện, lưu thông báo, đẩy ngay tới trình duyệt của ứng viên qua SSE, và xếp email vào hàng chờ gửi.

### File cần đọc

- `docker-compose.yml`
- `backend/pom.xml` và `pom.xml` của từng module
- `backend/*/src/main/resources/application.yml`

---

## Phần 2. Tech stack backend và cơ sở dữ liệu

### Bảng công nghệ

| Công nghệ | Phiên bản | Dùng để làm gì | Vì sao chọn |
|---|---|---|---|
| Java | 17 | Ngôn ngữ backend | Bản hỗ trợ dài hạn, nhóm thành thạo |
| Spring Boot | 4.1.1 | Khung ứng dụng: web, cấu hình, tiêm phụ thuộc | Hệ sinh thái lớn, nhiều thư viện tích hợp sẵn |
| Spring Cloud | 2025.1.5 | Gateway, Feign client | Đi cùng Spring Boot |
| Spring Security + jjwt | jjwt 0.12.6 | Xác thực bằng JWT, phân quyền bằng `@PreAuthorize` | Chuẩn của Spring; JWT không cần lưu phiên ở server |
| Spring Data JPA (Hibernate) | theo Spring Boot | Ánh xạ bảng thành lớp Java, repository | Bớt viết SQL cho thao tác thường |
| JdbcTemplate | theo Spring Boot | SQL viết tay cho outbox (`FOR UPDATE SKIP LOCKED`) | Cần câu lệnh mà JPA không diễn đạt gọn |
| Flyway | theo Spring Boot | Quản lý phiên bản lược đồ (`V1__schema.sql`, `V2__...`) | Lược đồ đi cùng mã, tự áp khi khởi động |
| MySQL | 8.4 | CSDL của 4 dịch vụ nghiệp vụ | Quan hệ, giao dịch; nhóm quen |
| PostgreSQL + pgvector | 16 | CSDL của cvmatch-ai, lưu vector nhúng | Có kiểu vector và phép tính khoảng cách |
| Redis | 7 | Đệm thông tin người dùng 60 giây, khoá chống bấm lặp | Nhanh, có TTL |
| RabbitMQ (Spring AMQP) | 4 | Gửi sự kiện thông báo bất đồng bộ | Hàng đợi bền, xác nhận khi nhận, hàng đợi lỗi |
| Lombok | theo Spring Boot | Sinh getter, setter, builder | Bớt mã lặp |
| AWS SDK S3 | 2.59.10 | Lưu tệp lên Cloudflare R2 (tương thích S3) | R2 dùng chung API của S3 |

### Thiết kế cơ sở dữ liệu

- **Mỗi dịch vụ một cơ sở dữ liệu** (database per service): dịch vụ khác không được truy vấn thẳng vào bảng của nhau, chỉ gọi qua API. Liên kết giữa hai dịch vụ lưu bằng mã, không có khoá ngoại; ví dụ `candidate_profiles.user_id` trỏ tới người dùng ở identity.
- **Flyway**: mỗi thay đổi lược đồ là một tệp `V<số>__<tên>.sql` trong `src/main/resources/db/migration`. Khi khởi động, Flyway áp các tệp chưa chạy theo thứ tự. Quy tắc: không sửa tệp đã chạy, muốn đổi thì thêm tệp mới.
- **Nội dung CV dạng trường – giá trị** (`cv_data`): thêm trường mới không phải đổi lược đồ.
- **Chỉ mục đáng nhớ**: (job_id, candidate_id) duy nhất cho đơn ứng tuyển; (event_id, user_id) duy nhất cho thông báo, dùng để chống trùng.

### JWT và phân quyền (tóm tắt, chi tiết ở `docs/RBAC.md`)

- JWT ký bằng HMAC, chứa: mã người dùng, email, loại tài khoản, thời điểm phát hành, hạn. **Không chứa quyền.**
- Quyền đọc lại ở mỗi yêu cầu qua Redis, nên đổi quyền có hiệu lực ngay mà không cần đăng nhập lại.
- Khoá tài khoản hoặc "đăng xuất mọi nơi": JWT phát hành trước mốc `sessionsValidAfter` bị từ chối.

### File cần đọc

- `backend/common/src/main/java/recruit/demo/security/JwtService.java`
- `backend/common/src/main/java/recruit/demo/security/JwtAuthenticationFilter.java`
- `backend/common/src/main/java/recruit/demo/security/RemotePrincipalLookup.java`
- `backend/common/src/main/java/recruit/demo/security/UserSnapshotCache.java`
- `backend/identity-service/src/main/resources/db/migration/`
- `docs/RBAC.md`

### Câu hay hỏi

- Vì sao dùng JWT mà vẫn phải đọc Redis ở mỗi yêu cầu? (Để thu hồi quyền và khoá tài khoản có hiệu lực ngay.)
- Redis hỏng thì sao? (Coi như trượt đệm, gọi thẳng identity-service; chậm hơn nhưng vẫn chạy.)
- Vì sao không để mọi dịch vụ dùng chung một CSDL? Mất gì khi tách?
- Làm sao giữ dữ liệu nhất quán giữa hai CSDL? (Không có giao dịch phân tán; dùng outbox cho sự kiện và đồng bộ có thử lại.)

### Nguồn

- Spring Boot: https://docs.spring.io/spring-boot/index.html
- Spring Security: https://docs.spring.io/spring-security/reference/index.html
- Spring Data JPA: https://docs.spring.io/spring-data/jpa/reference/
- Flyway: https://documentation.red-gate.com/flyway
- JWT là gì: https://jwt.io/introduction ; thư viện jjwt: https://github.com/jwtk/jjwt
- Redis: https://redis.io/docs/latest/develop/
- pgvector: https://github.com/pgvector/pgvector
- Lombok: https://projectlombok.org/features/
- Docker Compose: https://docs.docker.com/compose/

---

## Phần 3. Thiết kế microservice

### Kiến thức

- **Microservice**: chia hệ thống thành các dịch vụ nhỏ, mỗi dịch vụ lo một miền nghiệp vụ, có CSDL riêng, triển khai và khởi động lại độc lập.
- **Cách chia của HireLens** theo miền: định danh, tuyển dụng, phỏng vấn, thông báo; ba mô-đun AI tách riêng vì cần GPU và thư viện Python.
- **Lợi ích** nêu trong quyển: dịch vụ AI chạy trên máy khác; lỗi ở thông báo không làm hỏng ứng tuyển; mỗi dịch vụ giữ dữ liệu của mình.
- **Cái giá**: phải xử lý gọi mạng, lỗi một phần, dữ liệu nhất quán dần; khó gỡ lỗi hơn một ứng dụng nguyên khối.
- **Phân tầng trong mỗi dịch vụ**: controller (nhận HTTP, kiểm dữ liệu) → service (quy tắc nghiệp vụ, giao dịch) → repository (truy cập CSDL) → entity.
- **Mô-đun `common`** dùng chung: bảo mật JWT, client gọi dịch vụ, outbox, định dạng phản hồi `BaseResponse`, xử lý lỗi `GlobalExceptionHandler`.
- **API gateway**: Spring Cloud Gateway Server MVC, định tuyến theo URL cấu hình sẵn, **không dùng service discovery** (không có Eureka hay Consul). Gateway không đọc CSDL, không chứa nghiệp vụ. Đường dẫn `/internal/**` không có route nên bị trả 404 từ bên ngoài.

### File cần đọc

- `backend/api-gateway/src/main/resources/application.yml` (bảng route)
- `backend/common/src/main/java/recruit/demo/` (toàn bộ, khoảng 40 lớp)

### Câu hay hỏi

- Vì sao chọn microservice cho một đồ án? Nguyên khối có đơn giản hơn không? (Cần lý do của nhóm; lý do mạnh nhất là AI chạy trên máy GPU riêng.)
- Mô-đun `common` dùng chung có làm các dịch vụ phụ thuộc chặt vào nhau không? (Có: đổi `common` phải build lại mọi dịch vụ.)
- Vì sao không dùng service discovery? Thêm bản sao dịch vụ thì sao?
- Một dịch vụ chết thì phần nào của hệ thống còn chạy?

### Nguồn

- Martin Fowler, "Microservices": https://martinfowler.com/articles/microservices.html
- Mẫu database per service: https://microservices.io/patterns/data/database-per-service.html
- Mẫu API gateway: https://microservices.io/patterns/apigateway.html
- Spring Cloud Gateway Server MVC: https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webmvc.html

---

## Phần 4. Giao tiếp giữa các dịch vụ

Hệ thống dùng hai kiểu: **đồng bộ** (gọi HTTP, chờ kết quả) và **bất đồng bộ** (gửi sự kiện, không chờ).

### 4.1. Đồng bộ giữa các dịch vụ Java: OpenFeign

- **Feign** cho phép khai báo client như một interface Java, ví dụ `IdentityServiceClient` có phương thức `getUser(id)` ánh xạ tới `GET /internal/users/{id}`; Spring tự sinh phần gọi HTTP.
- Cấu hình chung (`ServiceClientConfiguration`):
  - Gắn header `X-Service-Token` vào mọi lời gọi.
  - Timeout kết nối 3 giây, đọc 10 giây.
  - Lỗi 400, 403, 404, 409, 422 của dịch vụ đích được giữ nguyên mã; lỗi khác đổi thành 502; mất kết nối hoặc quá thời gian thành 503.
  - Dùng `java.net.http.HttpClient` vì client mặc định không hỗ trợ PATCH.
- **API nội bộ** nằm dưới `/internal/...`, được `InternalAccessFilter` bảo vệ: so khớp `X-Service-Token` bằng phép so sánh thời gian hằng (`MessageDigest.isEqual`), sai thì 401.
- Ví dụ API nội bộ: lấy người dùng, gắn công ty cho người dùng, danh sách thành viên công ty, ngữ cảnh thông báo, điều kiện và kết quả phỏng vấn, thống kê cho quản trị.

### 4.2. Đồng bộ tới dịch vụ AI

- recruitment-service gọi cv-extraction-ai bằng `AiJsonClient` (java.net.http): POST JSON, kết nối 3 giây, chờ tối đa 180 giây vì mô hình có thể chạy lâu. Lỗi 413 (CV quá dài) giữ nguyên; lỗi khác thành 502; không gọi được thành 503.
- Gateway đặt timeout đọc 240 giây để không cắt các lời gọi dài này.

### 4.3. Bất đồng bộ: transactional outbox + RabbitMQ

**Vấn đề**: nếu lưu CSDL xong rồi mới gửi RabbitMQ, mà RabbitMQ đang lỗi thì mất thông báo; nếu gửi trước rồi giao dịch bị huỷ thì có thông báo cho việc không xảy ra.

**Cách giải (outbox)**:

1. `OutboxWriter` ghi sự kiện vào bảng `outbox_events` **trong cùng giao dịch** với thay đổi nghiệp vụ. Hai việc cùng thành công hoặc cùng huỷ.
2. `OutboxRelay` chạy mỗi giây: lấy tối đa 50 sự kiện chưa gửi bằng `SELECT ... FOR UPDATE SKIP LOCKED`, nên nhiều bản sao dịch vụ không lấy trùng một dòng.
3. Gửi lên RabbitMQ ở chế độ bền (persistent) và chờ **xác nhận của broker** (publisher confirm, tối đa 5 giây). Có xác nhận mới ghi `published_at`; lỗi thì giữ lại gửi ở lượt sau.
4. Hằng ngày lúc 3 giờ sáng xoá các sự kiện đã gửi quá 7 ngày.

**Topology RabbitMQ** (`NotificationTopology`):

- Exchange kiểu topic `hirelens.events`.
- Hàng đợi `notification.events` nhận các routing key `application.*`, `cv.*`, `company.*`, `job.*`.
- Tin lỗi chuyển qua exchange `hirelens.events.dlx` vào hàng đợi lỗi `notification.events.dlq` (dead-letter queue).
- Topology khai báo ở cả bên gửi lẫn bên nhận, để sự kiện không bị mất khi notification-service chưa từng khởi động.

**Bên nhận** (`NotificationConsumer`):

- Tin rỗng hoặc sai định dạng bị đẩy vào hàng đợi lỗi, không đưa lại hàng đợi.
- Với mỗi người nhận: hỏi identity-service ngữ cảnh (tên, email, có bật thông báo không), lưu thông báo, đẩy SSE, tạo bản ghi email chờ gửi.
- **Chống trùng**: RabbitMQ đảm bảo giao "ít nhất một lần", nên một sự kiện có thể tới hai lần. Ràng buộc duy nhất (event_id, user_id) khiến lần thứ hai bị bỏ qua.

**Gửi email** (`EmailDeliveryWorker`): mỗi 5 giây lấy email chờ gửi; lỗi thì thử lại với thời gian chờ tăng gấp đôi (30 giây, 60 giây, …), tới lần thứ 5 vẫn lỗi thì đánh dấu FAILED.

### 4.4. Đẩy thông báo thời gian thực: SSE

- **Server-Sent Events**: trình duyệt mở một kết nối HTTP giữ lâu, server đẩy sự kiện một chiều xuống. Đơn giản hơn WebSocket khi chỉ cần server → trình duyệt.
- `SseHub` giữ danh sách kết nối theo người dùng; gửi sự kiện `notification` và `unread` (số chưa đọc); gửi `ping` mỗi 25 giây để kết nối không bị cắt (gateway cắt sau 240 giây không có dữ liệu).

### 4.5. Sự kiện trong cùng dịch vụ và đồng bộ sang cvmatch

- Khi CV chính hoặc tin tuyển dụng thay đổi, recruitment-service phát một sự kiện nội bộ. `CvMatchSyncListener` xử lý bằng `@TransactionalEventListener(phase = AFTER_COMMIT)` + `@Async`: chỉ chạy **sau khi giao dịch đã lưu**, trên luồng khác, nên người dùng không phải chờ cvmatch.
- Đồng bộ lỗi thì có tác vụ định kỳ thử lại mỗi 60 giây.

### 4.6. Các tác vụ định kỳ

| Tác vụ | Chu kỳ | Việc |
|---|---|---|
| `OutboxRelay` | 1 giây | Đẩy sự kiện lên RabbitMQ |
| `OutboxRelay` (dọn) | 3 giờ sáng | Xoá sự kiện đã gửi quá 7 ngày |
| `EmailDeliveryWorker` | 5 giây | Gửi email chờ |
| `SseHub` | 25 giây | Gửi ping |
| `InterviewEvaluationWorker` | 1 giây | Chấm các câu trả lời đang chờ |
| `InterviewResultPublisher` | 5 giây | Gửi điểm của các phiên phỏng vấn được mời đã hoàn thành sang recruitment-service (gọi Feign, lỗi thì lượt sau gửi lại) |
| `CvMatchSyncListener` | 60 giây | Thử lại đồng bộ cvmatch |
| `CandidateSuggestionScheduler` | 60 giây | Tính lại "Việc phù hợp" cho ứng viên khi danh sách tin đang mở thay đổi (mỗi lượt 10 ứng viên) |
| `JobExpirationScheduler` | 5 phút | Đổi tin quá hạn sang EXPIRED |

### File cần đọc

- `backend/common/src/main/java/recruit/demo/client/` (Feign client và cấu hình)
- `backend/common/src/main/java/recruit/demo/security/InternalAccessFilter.java`
- `backend/common/src/main/java/recruit/demo/messaging/` (outbox, topology)
- `backend/notification-service/src/main/java/recruit/demo/service/NotificationConsumer.java`, `SseHub.java`, `EmailDeliveryWorker.java`
- `backend/recruitment-service/src/main/java/recruit/demo/service/cvmatch/CvMatchSyncListener.java`

### Câu hay hỏi

- RabbitMQ sập 10 phút thì thông báo có mất không? (Không: sự kiện nằm trong outbox, gửi lại khi broker sống.)
- Một thông báo có thể tới hai lần không? Xử lý thế nào?
- Vì sao chọn SSE mà không phải WebSocket?
- Gọi đồng bộ tới dịch vụ chết thì sao? (Lỗi 503 trả về người dùng; hệ thống không có circuit breaker hay tự thử lại cho lời gọi đồng bộ.)
- Token nội bộ bị lộ thì sao? (Gọi được mọi API nội bộ; phải đổi token. Các dịch vụ chỉ nên mở cổng trong mạng nội bộ.)

### Điểm yếu nên tự biết

- Không có circuit breaker, không tự thử lại cho lời gọi đồng bộ.
- Không có service discovery; địa chỉ dịch vụ đặt bằng biến môi trường.
- Một token nội bộ dùng chung cho mọi dịch vụ.
- Cấu hình hiện tại không có TLS giữa trình duyệt và gateway.

### Nguồn

- OpenFeign trong Spring Cloud: https://docs.spring.io/spring-cloud-openfeign/reference/
- Mẫu transactional outbox: https://microservices.io/patterns/data/transactional-outbox.html
- Spring AMQP: https://docs.spring.io/spring-amqp/reference/
- Hướng dẫn RabbitMQ (exchange, queue, routing): https://www.rabbitmq.com/tutorials
- Xác nhận của broker (publisher confirm): https://www.rabbitmq.com/docs/confirms
- Hàng đợi lỗi (dead letter exchange): https://www.rabbitmq.com/docs/dlx
- Sự kiện gắn giao dịch trong Spring: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
- Xử lý bất đồng bộ và SSE trong Spring MVC: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-async.html
- Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
- `SELECT ... FOR UPDATE SKIP LOCKED` (ví dụ ở tài liệu PostgreSQL, MySQL 8 có cùng cú pháp): https://www.postgresql.org/docs/16/sql-select.html

---

## Phần 5. Thư viện sử dụng

| Thư viện | Ở module | Dùng cho |
|---|---|---|
| spring-boot-starter-web | mọi dịch vụ | REST API |
| spring-boot-starter-security, jjwt | mọi dịch vụ | JWT, phân quyền |
| spring-boot-starter-validation | mọi dịch vụ | Kiểm dữ liệu đầu vào (`@Valid`, `@NotBlank`…) |
| spring-boot-starter-data-jpa | 4 dịch vụ nghiệp vụ | Truy cập CSDL |
| spring-boot-starter-flyway, flyway-mysql, mysql-connector-j | 4 dịch vụ nghiệp vụ | Lược đồ, kết nối MySQL |
| spring-boot-starter-data-redis | common | Đệm thông tin người dùng |
| spring-cloud-starter-openfeign, feign-java11 | common | Gọi giữa các dịch vụ |
| spring-boot-starter-amqp | common, identity, recruitment, notification | RabbitMQ |
| spring-boot-starter-jdbc | common | Outbox |
| spring-boot-starter-mail | identity, notification | Gửi email |
| spring-cloud-starter-gateway-server-webmvc | api-gateway | Định tuyến |
| pdfbox 3.0.5 | recruitment | Đọc chữ trong PDF, vẽ ảnh thu nhỏ trang đầu |
| poi-ooxml 5.4.1 | recruitment | Đọc DOCX |
| spring-boot-starter-thymeleaf | recruitment | Sinh HTML cho CV từ mẫu cấu hình |
| flying-saucer-pdf 9.13.0 | recruitment | Chuyển XHTML sang PDF |
| poi-tl 1.12.2 | recruitment | Điền dữ liệu vào mẫu Word |
| AWS SDK s3 2.59.10 | recruitment | Lưu tệp lên Cloudflare R2 |
| lombok | mọi module | Sinh mã lặp |

---

## Phần 6. Xử lý PDF và DOCX

Hệ thống làm hai chiều: **đọc** CV ứng viên tải lên, và **sinh** PDF từ mẫu CV.

### 6.1. Nhận tệp tải lên

- Giới hạn 10 MB mỗi tệp (`spring.servlet.multipart.max-file-size`); gateway không tự đọc multipart mà chuyển nguyên body tới recruitment-service.
- Loại tệp xác định theo **đuôi tên tệp** (`.pdf`, `.docx`) trong `CvFileType`; không kiểm nội dung bằng chữ ký đầu tệp. Nếu đuôi đúng mà nội dung sai, bước đọc sẽ báo 400.
- Thứ tự trong `CvServiceImpl.store()`:
  1. Đọc văn bản và gọi AI trích xuất **trước**.
  2. Lỗi thì dừng, không tạo CV rỗng.
  3. Thành công mới tạo bản ghi CV, đưa tệp lên R2 (bucket riêng tư) với khoá dạng `cvs/{candidateId}/{cvId}/...`, lưu dữ liệu trích xuất, ghi sự kiện "CV đã xử lý" vào outbox.
- Tải tệp về qua **link ký tạm 5 phút** (presigned URL), không có URL công khai cho tệp riêng tư.

### 6.2. Đọc PDF: `PdfTextExtractor`

PDF lưu từng mảnh ký tự kèm toạ độ, không lưu dòng hay cột. Bộ trích làm các bước:

1. **Lấy ký tự kèm toạ độ** bằng PDFBox (`PDFTextStripper` với `setSortByPosition(true)`).
2. **Tách mảnh bị dính hai cột**: PDFBox đôi khi gộp ký tự của hai cột cùng hàng thành một "từ". Bộ trích cắt chỗ hai ký tự liên tiếp cách xa nhau (lớn hơn 1,2 lần chiều cao chữ hoặc 3 lần độ rộng dấu cách).
3. **Ghép thành dòng** theo toạ độ dọc.
4. **XY-cut đệ quy**: tìm khe trắng dọc lớn nhất để chia trái/phải (cột), hoặc khe trắng ngang để chia trên/dưới (đoạn), chia tiếp từng phần. Kết quả là thứ tự đọc trên xuống, trái sang phải, không cần biết trước số cột.
5. **Không tách cột giả**: một dải hẹp ngày tháng hay nhãn bên cạnh văn bản rộng (dưới 25% bề rộng vùng) không bị coi là một cột, để ngày tháng vẫn đi cùng dòng của nó.
6. Mỗi khối giữ số trang và khung toạ độ để truy ngược.
7. **Chuẩn hoá** (`TextNormalizer`): đổi tab và dấu cách không ngắt thành dấu cách; nối từ bị ngắt dòng bằng gạch nối; quy dấu đầu dòng (•, ◦, ▪…) về "- "; gộp dòng trống thừa.

Giới hạn: tối đa 10 trang; dưới 50 ký tự thì coi là PDF ảnh và trả 422 (hệ thống chưa có OCR).

### 6.3. Đọc DOCX: `DocxTextExtractor`

- Apache POI mở tệp DOCX (thực chất là tệp zip chứa XML) và lấy chữ bằng `XWPFWordExtractor`, gồm đoạn văn, bảng, đầu trang và chân trang.
- Tệp hỏng hoặc không phải DOCX thì 400; ít hơn 50 ký tự thì 422.
- DOCX đơn giản hơn PDF vì đã lưu chữ theo thứ tự đọc, nhưng mất thông tin bố cục (cột, khung văn bản).

### 6.4. Sinh PDF từ mẫu CV

Có hai loại mẫu (`CvRenderServiceImpl`):

**Mẫu cấu hình (CONFIG)**:

1. Thymeleaf điền dữ liệu hồ sơ vào khuôn HTML theo cấu hình mẫu (bố cục, màu, phông, các mục).
2. Flying Saucer chuyển XHTML sang PDF khổ A4, nhúng phông TTF có tiếng Việt (Tinos, Be Vietnam Pro, Inter, EB Garamond, Noto Serif…). Phông phải nhúng thì PDF mới hiện đúng dấu.
3. PDFBox vẽ trang đầu thành ảnh PNG làm ảnh xem trước.

**Mẫu Word (DOCX)** do quản trị viên tải lên:

1. `DocxTemplateValidator` kiểm: đuôi `.docx`, tối đa 2 MB, không chứa macro VBA, mọi thẻ `{{...}}` thuộc danh sách hỗ trợ, các cặp khối `{{?muc}}...{{/muc}}` khớp nhau.
2. poi-tl điền dữ liệu vào mẫu; khối lặp rỗng bị ẩn cả khối.
3. Gotenberg (LibreOffice chạy trong container) chuyển DOCX đã điền sang PDF qua `POST /forms/libreoffice/convert`.

Sinh PDF lỗi thì nội dung CV vẫn được lưu và người dùng được báo để thử lại.

### File cần đọc

- `backend/recruitment-service/src/main/java/recruit/demo/service/impl/CvServiceImpl.java` (phương thức `store`)
- `backend/recruitment-service/src/main/java/recruit/demo/service/cv/CvExtractionModule.java`, `CvFileType.java`, `AiJsonClient.java`
- `backend/recruitment-service/src/main/java/recruit/demo/extraction/pdf/` (`PdfTextExtractor`, `TextBlock`, `TextNormalizer`)
- `backend/recruitment-service/src/main/java/recruit/demo/extraction/docx/DocxTextExtractor.java`
- `backend/recruitment-service/src/main/java/recruit/demo/cvtemplate/` (`CvRenderServiceImpl`, `CvHtmlRenderer`, `HtmlPdfRenderer`, `CvDocxRenderer`, `DocxTemplateValidator`, `GotenbergClient`)
- `backend/recruitment-service/src/main/java/recruit/demo/storage/R2StorageService.java`

### Câu hay hỏi

- Vì sao trích văn bản ở Java rồi mới gửi sang dịch vụ AI, thay vì gửi nguyên tệp? (Dịch vụ AI chỉ nhận văn bản; Java kiểm và từ chối tệp xấu trước khi tốn tài nguyên GPU.)
- CV hai cột, CV có bảng, CV scan xử lý thế nào?
- Vì sao kiểm loại tệp bằng đuôi mà không bằng nội dung?
- Mẫu Word do người khác tải lên có nguy hiểm không? (Có kiểm macro, kích thước và thẻ; tệp được chuyển đổi trong container Gotenberg tách riêng.)
- Đưa tệp lên R2 xong mà lưu CSDL lỗi thì sao? (Tệp có thể bị bỏ lại trên R2 vì R2 không nằm trong giao dịch CSDL; nên nêu là hạn chế.)
- Vì sao cần nhúng phông khi sinh PDF tiếng Việt?

### Nguồn

- Apache PDFBox 3: https://pdfbox.apache.org/3.0/getting-started.html
- Apache POI cho tài liệu Word: https://poi.apache.org/components/document/
- poi-tl (mẫu Word): https://deepoove.com/poi-tl/
- Thymeleaf: https://www.thymeleaf.org/documentation.html
- Flying Saucer: https://github.com/flyingsaucerproject/flyingsaucer
- Gotenberg: https://gotenberg.dev/docs/getting-started/introduction
- Cloudflare R2: https://developers.cloudflare.com/r2/
- AWS SDK for Java (S3, presigned URL): https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/home.html

---

## Lịch gợi ý

| Buổi | Nội dung |
|---|---|
| 1 | Phần 1: chạy hệ thống bằng Docker Compose, lần theo một yêu cầu từ gateway tới CSDL |
| 2 | Phần 2: JWT, Redis, Flyway, thiết kế CSDL |
| 3 | Phần 3: microservice, gateway, mô-đun common |
| 4–5 | Phần 4: Feign, outbox, RabbitMQ, SSE, tác vụ định kỳ |
| 6 | Phần 6.1–6.3: đọc PDF, DOCX |
| 7 | Phần 6.4: sinh PDF từ mẫu |
| 8 | Luyện câu hỏi |

## Cách luyện

- Thử từng tình huống lỗi trên máy: tắt RabbitMQ rồi đổi trạng thái một đơn, bật lại xem thông báo có tới không; tắt Redis xem hệ thống còn chạy không; tải một PDF scan xem lỗi 422.
- Mở một phiên Claude Code mới, gõ "luyện bảo vệ phần kiến trúc backend và microservice, mục 2.5 và 4". Skill `bachelor-thesis-review` sẽ đóng vai hội đồng.
