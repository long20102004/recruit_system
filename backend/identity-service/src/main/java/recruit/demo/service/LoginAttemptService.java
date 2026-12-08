package recruit.demo.service;

import java.util.Optional;

/** Đếm đăng nhập sai theo email; đủ ngưỡng thì khoá tạm. */
public interface LoginAttemptService {

    /** Số giây còn khoá tạm, rỗng nếu không bị khoá. */
    Optional<Long> lockedForSeconds(String email);

    /** Ghi nhận một lần sai; trả true nếu lần này làm email bị khoá tạm. */
    boolean recordFailure(String email);

    /** Đăng nhập đúng: xoá bộ đếm sai. */
    void reset(String email);

    /** Đặt lại mật khẩu: gỡ cả khoá tạm lẫn bộ đếm. */
    void clear(String email);
}
