# Tasks 020: blacklist `jti`

Đường dẫn gốc: `backend/`. COM = `common/src/main/java/recruit/demo`, IDN = `identity-service/src/main/java/recruit/demo`.

- [x] **T001** `COM/security/JwtService.java`: `generateToken` thêm `.id(UUID.randomUUID().toString())`. Không đổi chữ ký hàm.
- [x] **T002** Tạo `COM/security/TokenBlacklist.java` (`@Component`, `StringRedisTemplate`):
  - `void register(Integer userId, String jti, Instant expiresAt)`: ZADD vào `auth:sessions:{userId}` với điểm là epoch giây của `exp`, xoá thành viên đã hết hạn, EXPIREAT khoá theo `expiresAt`. Redis lỗi: log cảnh báo.
  - `void revoke(Integer userId, String jti, Instant expiresAt)`: SET `auth:blacklist:{jti}` = `1` với TTL là thời gian còn lại, rồi ZREM khỏi danh sách phiên. `jti` null hoặc token đã hết hạn: bỏ qua. Redis lỗi: để ngoại lệ đi ra ngoài.
  - `void revokeAll(Integer userId)`: lấy mọi `jti` còn hạn kèm điểm, blacklist từng cái với TTL riêng, **sau đó** mới bỏ các `jti` đã xử lý khỏi danh sách phiên. Redis lỗi: log cảnh báo, không ném.
  - `boolean isRevoked(String jti)`: null → false. Redis lỗi: log, trả false.
  - Không ghi `jti` hay token vào log.
- [x] **T003** `COM/security/JwtAuthenticationFilter.java`: sau khi token hợp lệ và **trước** khi nạp principal, `isRevoked(jti)` → `sendError(401)`, dừng.
- [x] **T004** Tạo `IDN/service/SessionTokenService.java` và `impl/SessionTokenServiceImpl.java`:
  - `String issue(User user)`: `JwtService.generateToken` + `TokenBlacklist.register`.
  - `void logout(String token)`: đọc claims, `TokenBlacklist.revoke`; Redis lỗi → `BusinessException(ErrorCode.SERVICE_UNAVAILABLE, …)` như `OneTimeTokenServiceImpl`.
  - `void revokeAllAfterCommit(Integer userId)`: `TransactionUtils.afterCommit(() -> blacklist.revokeAll(userId))`.
- [x] **T005** `AuthServiceImpl.issueSession` và `AccountServiceImpl.changePassword` dùng `SessionTokenService.issue` thay `JwtService`.
- [x] **T006** `AdminUserServiceImpl.lock`: gọi `revokeAllAfterCommit(user.getId())` cạnh `evictAfterCommit`. Giữ nguyên `BANNED`, `invalidateSessions`.
- [x] **T007** `AuthController`: `POST /api/auth/logout`, lấy token từ header `Authorization`, gọi `SessionTokenService.logout`, trả `BaseResponse<MessageResponse>` "Đã đăng xuất". **Không** thêm vào `permitAll`.
- [x] **T008** Frontend: `authApi.logout` (`keepalive: true`) trong `frontend/src/api/client.ts`; `AuthContext.logout` gọi API khi có token (bỏ qua lỗi), rồi xoá token như cũ. Yêu cầu phải được gửi **kèm token**, tức gọi trước `setToken(null)`.
- [x] **T009** Kiểm thử: `TokenBlacklistTest`, `SessionTokenServiceImplTest`; bổ sung `JwtContractTest` (có `jti`, hai token khác `jti`), `SessionRevocationTest` (token trong blacklist → 401 và không nạp principal), `AdminUserServiceTest` (khoá → `revokeAllAfterCommit`; từ chối khoá → không gọi); sửa các test cũ theo constructor mới, không nới lỏng assertion.

## Đợt 2: SSE báo khoá tài khoản (NTF = `notification-service/src/main/java/recruit/demo`)

- [x] **T010** COM: `NotificationConstants.RK_ACCOUNT_LOCKED = "account.locked"`; `NotificationTopology` thêm binding `account.*`; `NotificationType.ACCOUNT_LOCKED` kèm `userConfigurable()` (chỉ loại này trả false). `AccountServiceImpl`: danh sách tuỳ chọn thông báo chỉ gồm loại `userConfigurable()`.
- [x] **T011** `AdminUserServiceImpl.lock`: ghi sự kiện `ACCOUNT_LOCKED` cho đúng người bị khoá qua `ObjectProvider<OutboxWriter>` (theo mẫu `InvitationServiceImpl.notify`), trong cùng giao dịch, **không kèm lý do khoá**. Mở khoá không gửi gì.
- [x] **T012** NTF `SseHub.closeLocked(Integer userId)`: gửi sự kiện `account-locked` với dữ liệu `{"message": "..."}` tới mọi emitter của người đó rồi `complete()` và gỡ khỏi map; emitter hỏng không được làm hỏng emitter khác. `NotificationConsumer`: gặp `ACCOUNT_LOCKED` thì gọi `closeLocked` và **không** gọi identity, không lưu thông báo, không tạo email.
- [x] **T013** Frontend: `AuthContext.accountLocked()` xoá token và user, **không** gọi API logout, `loggedOut=false`, bật cờ để `LoginPage` hiện thông báo khoá; cờ tắt khi đăng nhập thành công. Hiện thêm toast (trang công khai không bị chuyển hướng). `useNotificationStream` xử lý sự kiện `account-locked` tại một chỗ (trong hook), dừng nối lại.
- [x] **T014** Kiểm thử: `SseHub` (đúng người, đúng sự kiện, đóng luồng, người khác không bị ảnh hưởng, gọi hai lần không lỗi); consumer (không lưu, không email, không gọi identity); `AdminUserServiceTest` (khoá ghi sự kiện không có lý do; từ chối khoá và mở khoá không ghi); tuỳ chọn thông báo không có `ACCOUNT_LOCKED`; topology có binding `account.*`.

Nghiệm thu: toàn bộ test `common`, `identity-service`, `notification-service` đạt, các module khác biên dịch; frontend `tsc` và lint đạt.
