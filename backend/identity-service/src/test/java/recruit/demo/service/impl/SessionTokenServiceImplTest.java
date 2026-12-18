package recruit.demo.service.impl;

import org.junit.jupiter.api.Test;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import recruit.demo.config.AppProperties;
import recruit.demo.entity.User;
import recruit.demo.enums.AccountType;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.security.JwtService;
import recruit.demo.security.TokenBlacklist;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class SessionTokenServiceImplTest {
    private final TokenBlacklist blacklist = mock(TokenBlacklist.class);
    private final JwtService jwt = jwt();
    private final SessionTokenServiceImpl service = new SessionTokenServiceImpl(jwt, blacklist);

    @Test
    void issueRegistersClaimsAndLogoutRevokesSameToken() {
        User user = User.builder().id(7).email("a@x.test").accountType(AccountType.CANDIDATE).build();
        String token = service.issue(user);
        var claims = jwt.parseClaims(token);
        verify(blacklist).register(7, claims.getId(), claims.getExpiration().toInstant());
        service.logout(token);
        verify(blacklist).revoke(7, claims.getId(), claims.getExpiration().toInstant());
    }

    @Test
    void logoutReportsRedisFailure() {
        String token = jwt.generateToken(7, "a@x.test", AccountType.CANDIDATE);
        doThrow(new IllegalStateException()).when(blacklist).revoke(any(), any(), any());
        BusinessException error = assertThrows(BusinessException.class, () -> service.logout(token));
        assertEquals((long) ErrorCode.SERVICE_UNAVAILABLE.getCode(), error.getCode());
    }

    @Test
    void revocationWaitsForCommit() {
        TransactionSynchronizationManager.initSynchronization();
        try {
            service.revokeAllAfterCommit(7);
            verifyNoInteractions(blacklist);
            TransactionSynchronizationManager.getSynchronizations().forEach(s -> s.afterCommit());
            verify(blacklist).revokeAll(7);
        } finally {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }

    @Test
    void rollbackDoesNotRevokeSessions() {
        TransactionSynchronizationManager.initSynchronization();
        try {
            service.revokeAllAfterCommit(7);
            TransactionSynchronizationManager.getSynchronizations().forEach(s -> s.afterCompletion(1));
            verifyNoInteractions(blacklist);
        } finally {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }

    private static JwtService jwt() {
        AppProperties p = new AppProperties();
        p.getJwt().setSecret("test-secret-with-at-least-32-characters-long");
        p.getJwt().setExpirationMs(60000);
        return new JwtService(p);
    }
}
