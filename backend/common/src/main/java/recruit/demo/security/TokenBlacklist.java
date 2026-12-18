package recruit.demo.security;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.time.Instant;
import java.util.Set;

/**
 * Lưu phiên tại {@code auth:sessions:{userId}} và token bị thu hồi tại {@code auth:blacklist:{jti}}.
 * Kiểm tra blacklist cho qua khi Redis lỗi (fail-open).
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class TokenBlacklist {
    private final StringRedisTemplate redis;

    public void register(Integer userId, String jti, Instant expiresAt) {
        try {
            String key = "auth:sessions:" + userId;
            redis.opsForZSet().add(key, jti, expiresAt.getEpochSecond());
            redis.opsForZSet().removeRangeByScore(key, 0, Instant.now().getEpochSecond());
            redis.expireAt(key, expiresAt);
        } catch (RuntimeException ex) {
            log.warn("Không thể lưu phiên vào Redis: {}", ex.getClass().getSimpleName());
        }
    }

    /** Thu hồi một phiên còn hạn; lỗi Redis được chuyển cho người gọi. */
    public void revoke(Integer userId, String jti, Instant expiresAt) {
        Duration ttl = Duration.between(Instant.now(), expiresAt);
        if (jti == null || ttl.isZero() || ttl.isNegative()) return;
        redis.opsForValue().set("auth:blacklist:" + jti, "1", ttl);
        redis.opsForZSet().remove("auth:sessions:" + userId, jti);
    }

    /** Thu hồi các phiên còn hạn trước khi xoá chúng khỏi danh sách; Redis lỗi chỉ ghi cảnh báo. */
    public void revokeAll(Integer userId) {
        try {
            String key = "auth:sessions:" + userId;
            Set<ZSetOperations.TypedTuple<String>> sessions = redis.opsForZSet()
                    .rangeByScoreWithScores(key, Instant.now().getEpochSecond() + 1, Double.POSITIVE_INFINITY);
            if (sessions == null) return;
            for (var session : sessions) {
                Duration ttl = Duration.between(Instant.now(), Instant.ofEpochSecond(session.getScore().longValue()));
                if (!ttl.isNegative() && !ttl.isZero()) {
                    redis.opsForValue().set("auth:blacklist:" + session.getValue(), "1", ttl);
                }
            }
            if (!sessions.isEmpty()) {
                redis.opsForZSet().remove(key, sessions.stream().map(ZSetOperations.TypedTuple::getValue).toArray());
            }
        } catch (RuntimeException ex) {
            log.warn("Không thể thu hồi các phiên trong Redis: {}", ex.getClass().getSimpleName());
        }
    }

    public boolean isRevoked(String jti) {
        if (jti == null) return false;
        try {
            return Boolean.TRUE.equals(redis.hasKey("auth:blacklist:" + jti));
        } catch (RuntimeException ex) {
            log.warn("Không thể kiểm tra phiên trong Redis: {}", ex.getClass().getSimpleName());
            return false;
        }
    }
}
