# 020: Thu hồi JWT bằng blacklist `jti`

Ngày: 2026-12-18 · Trạng thái: xong, chưa triển khai · Bổ sung cho [003-auth-flow](../003-auth-flow/spec.md)

## Vấn đề

Đăng xuất chỉ xoá token ở trình duyệt; token bị lộ vẫn dùng được tới khi hết hạn (24 giờ). Khoá tài khoản dựa vào `users.sessions_valid_after` và `BANNED`,
chưa thu hồi từng token.

## Yêu cầu

- **FR-001** Mỗi JWT có `jti` là UUID ngẫu nhiên.
- **FR-002** Mỗi lần cấp token, lưu `jti` vào danh sách phiên của người dùng ở Redis.
- **FR-003** `POST /api/auth/logout` (cần token) đưa `jti` của **đúng token đang dùng** vào blacklist. Thiết bị khác không bị đăng xuất.
- **FR-004** Khoá tài khoản đưa **mọi** `jti` còn hạn của người đó vào blacklist sau khi giao dịch commit.
- **FR-005** Mọi dịch vụ dùng `JwtAuthenticationFilter` trả 401 khi `jti` nằm trong blacklist.
- **FR-006** Khoá blacklist tự hết hạn đúng lúc token hết hạn.
- **FR-007** Giao diện gọi API đăng xuất rồi xoá token cục bộ; API lỗi vẫn đăng xuất được ở trình duyệt.
- **FR-008** Khi tài khoản bị khoá, mọi tab đang mở luồng `/api/notifications/stream` của người đó nhận sự kiện SSE `account-locked`, rồi máy chủ đóng luồng.
- **FR-009** Giao diện nhận `account-locked` thì xoá phiên cục bộ, về trang đăng nhập và hiện "Tài khoản của bạn đã bị khoá. Vui lòng liên hệ quản trị viên."
- **FR-010** Không gửi lý do khoá cho người dùng: màn đăng nhập hiện tại cũng không hiện lý do.

## Luồng báo khoá tài khoản

```
lock() ── cùng giao dịch ──► outbox_events ─► RabbitMQ account.locked ─► notification-service ─► SseHub: gửi account-locked, đóng luồng ─► giao diện đăng xuất
   └── sau commit ─► blacklist mọi jti, xoá cache quyền
```

Luồng SSE được xác thực lúc mở nên vẫn đẩy được sự kiện dù token đã bị thu hồi; khi nối lại thì nhận 401.
Sự kiện này không lưu vào `notifications`, không gửi email, không hiện trong tuỳ chọn bật/tắt thông báo.

Giới hạn: người không mở tab nào, hoặc đang mất kết nối, không nhận được sự kiện; yêu cầu kế tiếp của họ nhận 401. `SseHub` giữ kết nối trong bộ nhớ nên chỉ đúng khi chạy
một bản notification-service (giới hạn có sẵn). Khi triển khai, cập nhật notification-service trước identity-service để nó hiểu loại sự kiện mới.

## Khoá Redis

| Khoá | Kiểu | Nội dung | Thời hạn |
|---|---|---|---|
| `auth:sessions:{userId}` | Sorted set | thành viên = `jti`, điểm = `exp` (epoch giây) | tới `exp` của token cấp sau cùng |
| `auth:blacklist:{jti}` | String | `1` | thời gian còn lại của token |

## Khi Redis lỗi

| Thao tác | Xử lý | Lý do |
|---|---|---|
| Kiểm tra blacklist | Cho qua, ghi log (fail-open) | Không để Redis làm sập toàn hệ thống; khoá tài khoản vẫn được chặn bởi dữ liệu MySQL |
| Đăng xuất | Trả 503 | Không báo thành công khi chưa thu hồi được |
| Ghi phiên khi đăng nhập, thu hồi khi khoá tài khoản | Ghi log, tiếp tục | `BANNED` và `sessions_valid_after` ở MySQL vẫn chặn |

## Quyết định

- Giữ `BANNED` và `sessions_valid_after`: Redis không lưu xuống đĩa, MySQL là lớp chặn bền. Blacklist là lớp bổ sung.
- Reset và đổi mật khẩu giữ cơ chế `sessions_valid_after` hiện có, ngoài phạm vi lần này.
- Token cấp trước khi triển khai không có `jti`: vẫn dùng được tới khi hết hạn (tối đa 24 giờ); đăng xuất bằng token đó trả thành công nhưng không thu hồi được.
