package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.service.OneTimeTokenService;
import recruit.demo.util.TokenUtils;

import java.time.Duration;
import java.util.Optional;

/**
 * Token dùng một lần (xác thực email, đặt lại mật khẩu) lưu ở Redis dạng SHA-256, tự hết hạn.
 * Cấp token mới làm token cũ cùng loại của user đó hết hiệu lực. Redis lỗi → 503.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class OneTimeTokenServiceImpl implements OneTimeTokenService {

    private final StringRedisTemplate redis;

    @Override
    public String issue(Purpose purpose, Integer userId, Duration ttl) {
        String raw = TokenUtils.randomToken();
        String hash = TokenUtils.sha256(raw);
        try {
            String userKey = userKey(purpose, userId);
            String previous = redis.opsForValue().getAndSet(userKey, hash);
            if (previous != null) redis.delete(tokenKey(purpose, previous));
            redis.expire(userKey, ttl);
            redis.opsForValue().set(tokenKey(purpose, hash), String.valueOf(userId), ttl);
        } catch (RuntimeException ex) {
            throw unavailable(ex);
        }
        return raw;
    }

    @Override
    public Optional<Integer> consume(Purpose purpose, String raw) {
        if (raw == null || raw.isBlank() || raw.length() > 200) return Optional.empty();
        String hash = TokenUtils.sha256(raw);
        try {
            String userId = redis.opsForValue().getAndDelete(tokenKey(purpose, hash));
            if (userId == null) return Optional.empty();
            redis.delete(userKey(purpose, Integer.valueOf(userId)));
            return Optional.of(Integer.valueOf(userId));
        } catch (RuntimeException ex) {
            throw unavailable(ex);
        }
    }

    @Override
    public boolean tryAcquireCooldown(Purpose purpose, String email, Duration cooldown) {
        try {
            Boolean ok = redis.opsForValue().setIfAbsent("auth:cooldown:" + purpose.key() + ":" + email, "1", cooldown);
            return Boolean.TRUE.equals(ok);
        } catch (RuntimeException ex) {
            throw unavailable(ex);
        }
    }

    private static String tokenKey(Purpose purpose, String hash) {
        return "auth:token:" + purpose.key() + ":" + hash;
    }

    private static String userKey(Purpose purpose, Integer userId) {
        return "auth:token:" + purpose.key() + ":user:" + userId;
    }

    private static BusinessException unavailable(RuntimeException ex) {
        log.warn("Redis unavailable for one-time token: {}", ex.getClass().getSimpleName());
        return new BusinessException(ErrorCode.SERVICE_UNAVAILABLE,
                "Chức năng tạm thời không khả dụng, vui lòng thử lại sau", null);
    }
}
