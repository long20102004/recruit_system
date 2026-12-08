package recruit.demo.service;

import java.time.Duration;
import java.util.Optional;

/**
 * Token dùng một lần (xác thực email, đặt lại mật khẩu), tự hết hạn.
 * Cấp token mới làm token cũ cùng loại của user đó hết hiệu lực.
 */
public interface OneTimeTokenService {

    enum Purpose {
        VERIFY("verify"), RESET("reset"),
        /** Chỉ dùng cho giãn cách gửi; token lời mời lưu ở company_invitations. */
        INVITE("invite");

        private final String key;

        Purpose(String key) { this.key = key; }

        public String key() { return key; }
    }

    /** Trả token gốc để đặt vào link; máy chủ chỉ giữ bản băm. */
    String issue(Purpose purpose, Integer userId, Duration ttl);

    /** Dùng token đúng một lần; trả userId nếu token hợp lệ và còn hạn. */
    Optional<Integer> consume(Purpose purpose, String raw);

    /** true nếu được phép gửi mail lúc này (chưa gửi trong khoảng giãn cách). */
    boolean tryAcquireCooldown(Purpose purpose, String email, Duration cooldown);
}
