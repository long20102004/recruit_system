package recruit.demo.security;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import org.junit.jupiter.api.Test;
import recruit.demo.config.AppProperties;
import recruit.demo.enums.*;
import static org.junit.jupiter.api.Assertions.*;
class JwtContractTest {
    @Test void signedIdentityIsPortableAndTamperingIsRejected() {
        AppProperties properties = new AppProperties();
        properties.getJwt().setSecret("test-secret-with-at-least-32-characters-long");
        properties.getJwt().setExpirationMs(60000);
        JwtService issuer = new JwtService(properties);
        JwtService verifier = new JwtService(properties);
        String token = issuer.generateToken(12, "test@example.com", AccountType.CANDIDATE);
        String id = verifier.parseClaims(token).getId();
        assertNotNull(java.util.UUID.fromString(id));
        assertNotEquals(id, verifier.parseClaims(issuer.generateToken(12, "test@example.com", AccountType.CANDIDATE)).getId());
        assertTrue(verifier.isValid(token));
        assertEquals(12, verifier.getUserId(token));
        assertEquals("test@example.com", verifier.getEmail(token));
        assertFalse(verifier.isValid(token.substring(0, 10) + "x" + token.substring(11)));
    }
    @Test void bannedAccountsCannotBeAuthenticated() {
        var user = new UserPrincipal(1, "test@example.com", "", "Test", AccountType.CANDIDATE, UserStatus.BANNED);
        assertFalse(user.isEnabled());
        assertFalse(user.isAccountNonLocked());
    }
}
