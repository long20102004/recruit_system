package recruit.demo.security;

import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.DefaultTypedTuple;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.data.redis.core.ZSetOperations;

import java.time.Duration;
import java.time.Instant;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class TokenBlacklistTest {
    private final StringRedisTemplate redis = mock(StringRedisTemplate.class);
    @SuppressWarnings("unchecked")
    private final ZSetOperations<String, String> sets = mock(ZSetOperations.class);
    @SuppressWarnings("unchecked")
    private final ValueOperations<String, String> values = mock(ValueOperations.class);
    private final TokenBlacklist blacklist = new TokenBlacklist(redis);

    @Test
    void registerStoresExpiryAndCleansExpiredSessions() {
        when(redis.opsForZSet()).thenReturn(sets);
        Instant exp = Instant.now().plusSeconds(60);
        blacklist.register(7, "id", exp);
        verify(sets).add("auth:sessions:7", "id", exp.getEpochSecond());
        verify(sets).removeRangeByScore(eq("auth:sessions:7"), eq(0d), anyDouble());
        verify(redis).expireAt("auth:sessions:7", exp);
    }

    @Test
    void revokeStoresTtlThenRemovesSessionAndSkipsOldTokens() {
        when(redis.opsForValue()).thenReturn(values);
        when(redis.opsForZSet()).thenReturn(sets);
        blacklist.revoke(7, "id", Instant.now().plusSeconds(60));
        var order = inOrder(values, sets);
        order.verify(values).set(eq("auth:blacklist:id"), eq("1"), argThat((Duration d) -> !d.isZero() && !d.isNegative() && d.compareTo(Duration.ofSeconds(60)) <= 0));
        order.verify(sets).remove("auth:sessions:7", "id");
        blacklist.revoke(7, null, Instant.now().plusSeconds(60));
        blacklist.revoke(7, "old", Instant.now().minusSeconds(1));
        verifyNoMoreInteractions(values, sets);
    }

    @Test
    void revokeAllBlacklistsBeforeRemovingAndKeepsSessionsOnFailure() {
        when(redis.opsForZSet()).thenReturn(sets);
        when(redis.opsForValue()).thenReturn(values);
        double exp = Instant.now().plusSeconds(60).getEpochSecond();
        when(sets.rangeByScoreWithScores(eq("auth:sessions:7"), anyDouble(), anyDouble()))
                .thenReturn(Set.of(new DefaultTypedTuple<>("id", exp)));
        doThrow(new IllegalStateException()).when(values).set(anyString(), anyString(), any(Duration.class));
        assertDoesNotThrow(() -> blacklist.revokeAll(7));
        verify(sets, never()).remove(anyString(), any());
        doNothing().when(values).set(anyString(), anyString(), any(Duration.class));
        blacklist.revokeAll(7);
        var order = inOrder(values, sets);
        order.verify(values, times(2)).set(eq("auth:blacklist:id"), eq("1"), any(Duration.class));
        order.verify(sets).remove("auth:sessions:7", "id");
    }

    @Test
    void redisFailureIsFailOpenExceptLogout() {
        when(redis.opsForZSet()).thenThrow(new IllegalStateException());
        when(redis.opsForValue()).thenThrow(new IllegalStateException());
        when(redis.hasKey(anyString())).thenThrow(new IllegalStateException());
        assertDoesNotThrow(() -> blacklist.register(1, "id", Instant.now().plusSeconds(60)));
        assertFalse(blacklist.isRevoked("id"));
        assertFalse(blacklist.isRevoked(null));
        assertThrows(IllegalStateException.class, () -> blacklist.revoke(1, "id", Instant.now().plusSeconds(60)));
    }
}
