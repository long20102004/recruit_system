package recruit.demo.service.impl;

import recruit.demo.dto.auth.RegisterRecruiterRequest;
import recruit.demo.dto.auth.CompanyInfoRequest;
import recruit.demo.dto.auth.AuthResponse;
import recruit.demo.dto.auth.EmailRequest;
import recruit.demo.dto.auth.GoogleLoginRequest;
import recruit.demo.dto.auth.LoginRequest;
import recruit.demo.dto.auth.RegisterRequest;
import recruit.demo.dto.auth.RegisterResponse;
import recruit.demo.dto.auth.ResetPasswordRequest;
import recruit.demo.dto.auth.TokenRequest;

import recruit.demo.service.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import recruit.demo.config.AuthProperties;
import recruit.demo.enums.AccountType;
import recruit.demo.entity.User;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.repository.UserRepository;
import recruit.demo.service.OneTimeTokenService.Purpose;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

/** specs/003-auth-flow US1–US3. */
class AuthServiceTest {

    private static final BCryptPasswordEncoder ENCODER = new BCryptPasswordEncoder(4);
    private static final String HASH = ENCODER.encode("abc12345");

    private UserRepository repo;
    private SessionTokenService sessionTokens;
    private LoginAttemptService attempts;
    private OneTimeTokenService tokens;
    private AuthMailService mail;
    private UserCacheInvalidator cache;
    private GoogleTokenVerifier google;
    private AuthService service;
    private final recruit.demo.service.RbacService rbac = mock(recruit.demo.service.RbacService.class);
    private final recruit.demo.service.CompanyRegistrationService companyRegistrations = mock(recruit.demo.service.CompanyRegistrationService.class);
    private final recruit.demo.service.InvitationService invitations = mock(recruit.demo.service.InvitationService.class);

    @BeforeEach
    void setUp() {
        repo = mock(UserRepository.class);
        sessionTokens = mock(SessionTokenService.class);
        attempts = mock(LoginAttemptService.class);
        tokens = mock(OneTimeTokenService.class);
        mail = mock(AuthMailService.class);
        cache = mock(UserCacheInvalidator.class);
        when(sessionTokens.issue(any())).thenReturn("jwt");
        when(attempts.lockedForSeconds(anyString())).thenReturn(Optional.empty());
        when(repo.save(any(User.class))).thenAnswer(i -> i.getArgument(0));
        when(rbac.permissionsOf(9)).thenReturn(List.of("CAN_CV:VIEW", "CAN_INTERVIEW:VIEW"));
        google = mock(GoogleTokenVerifier.class);
        when(repo.findByGoogleSub(anyString())).thenReturn(Optional.empty());
        when(repo.findByEmailIgnoreCase(anyString())).thenReturn(Optional.empty());
        service = new AuthServiceImpl(repo, ENCODER, sessionTokens, new AuthProperties(), attempts, tokens, mail, cache, rbac, google,
                invitations, companyRegistrations);
    }

    @Test
    void registerFromInvitationVerifiesEmailAndRejectsOtherEmail() {
        when(invitations.emailOfToken("tok")).thenReturn(java.util.Optional.of("moi@x.test"));
        assertThrows(BusinessException.class, () -> service.register(new RegisterRequest("khac@x.test", "Abc12345", "tok")));
        verify(repo, never()).save(any());
        verify(repo, never()).saveAndFlush(any());

        when(repo.saveAndFlush(any())).thenAnswer(i -> i.getArgument(0));
        service.register(new RegisterRequest("Moi@x.test", "Abc12345", "tok"));
        verify(repo).saveAndFlush(org.mockito.ArgumentMatchers.argThat(u -> u.emailVerified() && !u.isRoleChosen()));
        verify(mail, never()).sendVerification(any(), any(), any());
    }

    private static CompanyInfoRequest company(String name) {
        return CompanyInfoRequest.builder().companyName(name).phone("0901234567").businessModel("IN_HOUSE").termsAccepted(true).build();
    }

    @Test
    void registerRecruiterCreatesUnverifiedCompanyAccountWithAdminRole() {
        when(repo.saveAndFlush(any())).thenAnswer(i -> {
            User u = i.getArgument(0);
            u.setId(31);
            return u;
        });
        var request = new RegisterRecruiterRequest("Trần A", "HR@x.test", "Abc12345", company("Công ty X"));
        service.registerRecruiter(request);
        verify(repo).saveAndFlush(org.mockito.ArgumentMatchers.argThat(u -> u.getAccountType() == AccountType.COMPANY
                && u.isRoleChosen() && !u.emailVerified() && u.getEmail().equals("hr@x.test")));
        verify(rbac).assignDefaultRole(31, AccountType.COMPANY);
        verify(companyRegistrations).save(31, request.getCompany());
        verify(mail).sendVerification(org.mockito.ArgumentMatchers.eq("hr@x.test"), any(), any());
    }

    @Test
    void registerRecruiterRejectsTakenCompanyName() {
        org.mockito.Mockito.doThrow(new recruit.demo.exception.ApiException(org.springframework.http.HttpStatus.CONFLICT, "x"))
                .when(companyRegistrations).requireNameAvailable("Công ty X");
        assertThrows(recruit.demo.exception.ApiException.class,
                () -> service.registerRecruiter(new RegisterRecruiterRequest("A", "a2@x.test", "Abc12345", company("Công ty X"))));
        verify(repo, never()).saveAndFlush(any());
    }

    private static User user(boolean verified, UserStatus status) {
        return User.builder().id(9).email("a@x.test").fullName("A").passwordHash(HASH).accountType(AccountType.CANDIDATE)
                .status(status).emailVerifiedAt(verified ? LocalDateTime.now() : null).build();
    }

    // ── Đăng ký / xác thực ──────────────────────────────

    @Test
    void registerCreatesUnverifiedUserAndSendsLinkWithoutSession() {
        when(repo.saveAndFlush(any(User.class))).thenAnswer(i -> { User u = i.getArgument(0); u.setId(9); return u; });
        when(tokens.issue(eq(Purpose.VERIFY), eq(9), any())).thenReturn("tok");

        RegisterResponse res = service.register(new RegisterRequest("  A@X.test ", "abc12345", null));

        assertEquals("a@x.test", res.getEmail());
        verify(repo).saveAndFlush(argThat(u -> u.getEmailVerifiedAt() == null && u.getEmail().equals("a@x.test")));
        verify(mail).sendVerification("a@x.test", "a", "tok");
        verifyNoInteractions(sessionTokens);
    }

    @Test
    void registerRejectsDuplicateEmail() {
        when(repo.existsByEmailIgnoreCase("a@x.test")).thenReturn(true);
        BusinessException ex = assertThrows(BusinessException.class,
                () -> service.register(new RegisterRequest("a@x.test", "abc12345", null)));
        assertEquals(2002L, ex.getCode());
    }

    @Test
    void verifyEmailMarksVerifiedAndLogsIn() {
        User u = user(false, UserStatus.ACTIVE);
        when(tokens.consume(Purpose.VERIFY, "tok")).thenReturn(Optional.of(9));
        when(repo.findById(9)).thenReturn(Optional.of(u));

        AuthResponse res = service.verifyEmail(new TokenRequest("tok"));

        assertEquals("jwt", res.getToken());
        assertNotNull(u.getEmailVerifiedAt());
    }

    @Test
    void verifyEmailRejectsUsedOrExpiredLink() {
        when(tokens.consume(Purpose.VERIFY, "tok")).thenReturn(Optional.empty());
        BusinessException ex = assertThrows(BusinessException.class, () -> service.verifyEmail(new TokenRequest("tok")));
        assertEquals(2006L, ex.getCode());
    }

    @Test
    void resendSkipsVerifiedAndUnknownEmailsWithSameMessage() {
        when(repo.findByEmailIgnoreCase("v@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        when(repo.findByEmailIgnoreCase("n@x.test")).thenReturn(Optional.empty());

        String m1 = service.resendVerification(new EmailRequest("v@x.test")).getMessage();
        String m2 = service.resendVerification(new EmailRequest("n@x.test")).getMessage();

        assertEquals(m1, m2);
        verifyNoInteractions(mail);
    }

    // ── Đăng nhập ───────────────────────────────────────

    @Test
    void loginSuccessResetsFailures() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        AuthResponse res = service.login(new LoginRequest("A@x.test", "abc12345"));
        assertEquals("jwt", res.getToken());
        assertEquals(List.of("CAN_CV:VIEW", "CAN_INTERVIEW:VIEW"), res.getUser().getPermissions());
        verify(attempts).reset("a@x.test");
    }

    @Test
    void wrongPasswordAndUnknownEmailLookIdentical() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        when(repo.findByEmailIgnoreCase("n@x.test")).thenReturn(Optional.empty());

        BusinessException wrong = assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "wrong999")));
        BusinessException unknown = assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("n@x.test", "wrong999")));

        assertEquals(wrong.getCode(), unknown.getCode());
        assertEquals(wrong.getMessage(), unknown.getMessage());
        assertEquals(2001L, wrong.getCode());
        verify(attempts).recordFailure("a@x.test");
        verify(attempts).recordFailure("n@x.test");
    }

    @Test
    void failureThatReachesThresholdReturnsTemporaryLock() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        when(attempts.recordFailure("a@x.test")).thenReturn(true);
        BusinessException ex = assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "wrong999")));
        assertEquals(2004L, ex.getCode());
    }

    @Test
    void temporaryLockRejectsEvenCorrectPasswordWithoutCounting() {
        when(attempts.lockedForSeconds("a@x.test")).thenReturn(Optional.of(600L));
        BusinessException ex = assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "abc12345")));
        assertEquals(2004L, ex.getCode());
        verify(attempts, never()).recordFailure(anyString());
        verifyNoInteractions(repo);
    }

    @Test
    void unverifiedEmailIsReportedOnlyWithCorrectPassword() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(false, UserStatus.ACTIVE)));
        assertEquals(2003L, assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "abc12345"))).getCode());
        assertEquals(2001L, assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "wrong999"))).getCode());
    }

    @Test
    void bannedAccountIsReportedOnlyWithCorrectPassword() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.BANNED)));
        assertEquals(2005L, assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "abc12345"))).getCode());
        assertEquals(2001L, assertThrows(BusinessException.class,
                () -> service.login(new LoginRequest("a@x.test", "wrong999"))).getCode());
    }

    // ── Quên / đặt lại mật khẩu ─────────────────────────

    @Test
    void forgotPasswordSendsOnlyToActiveAccounts() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        when(repo.findByEmailIgnoreCase("b@x.test")).thenReturn(Optional.of(user(true, UserStatus.BANNED)));
        when(tokens.tryAcquireCooldown(eq(Purpose.RESET), anyString(), any())).thenReturn(true);
        when(tokens.issue(eq(Purpose.RESET), eq(9), any())).thenReturn("tok");

        String m1 = service.forgotPassword(new EmailRequest("a@x.test")).getMessage();
        String m2 = service.forgotPassword(new EmailRequest("b@x.test")).getMessage();
        String m3 = service.forgotPassword(new EmailRequest("nobody@x.test")).getMessage();

        assertEquals(m1, m2);
        assertEquals(m1, m3);
        verify(mail, times(1)).sendPasswordReset(anyString(), anyString(), anyString());
    }

    @Test
    void forgotPasswordRespectsCooldown() {
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.ACTIVE)));
        when(tokens.tryAcquireCooldown(eq(Purpose.RESET), anyString(), any())).thenReturn(false);
        service.forgotPassword(new EmailRequest("a@x.test"));
        verifyNoInteractions(mail);
        verify(tokens, never()).issue(any(), any(), any());
    }

    @Test
    void resetPasswordChangesHashRevokesSessionsAndClearsLock() {
        User u = user(false, UserStatus.ACTIVE);
        when(tokens.consume(Purpose.RESET, "tok")).thenReturn(Optional.of(9));
        when(repo.findById(9)).thenReturn(Optional.of(u));

        service.resetPassword(new ResetPasswordRequest("tok", "newpass99"));

        assertTrue(ENCODER.matches("newpass99", u.getPasswordHash()));
        assertNotNull(u.getSessionsValidAfter());
        assertNotNull(u.getEmailVerifiedAt());
        verify(attempts).clear("a@x.test");
        verify(cache).evictAfterCommit(9);
    }

    @Test
    void resetPasswordRejectsInvalidLink() {
        when(tokens.consume(Purpose.RESET, "tok")).thenReturn(Optional.empty());
        assertEquals(2006L, assertThrows(BusinessException.class,
                () -> service.resetPassword(new ResetPasswordRequest("tok", "newpass99"))).getCode());
    }

    // ── Đăng nhập Google (specs/005-google-login) ───────

    private void googleSays(String sub, String email, boolean verified) {
        when(google.verify("cred")).thenReturn(new GoogleTokenVerifier.GoogleIdentity(sub, email, verified, "An Nguyen"));
    }

    @Test
    void googleCreatesVerifiedUserWithoutRole() {
        googleSays("g-1", "New@Gmail.com", true);
        when(repo.save(any(User.class))).thenAnswer(i -> { User u = i.getArgument(0); u.setId(42); return u; });

        AuthResponse res = service.googleLogin(new GoogleLoginRequest("cred"));

        assertEquals("jwt", res.getToken());
        assertFalse(res.getUser().isRoleChosen());
        verify(repo).save(argThat(u -> u.getEmail().equals("new@gmail.com") && "g-1".equals(u.getGoogleSub())
                && u.getEmailVerifiedAt() != null && u.getAccountType() == AccountType.CANDIDATE && "An Nguyen".equals(u.getFullName())
                && u.getPasswordHash() != null && !u.isRoleChosen() && !u.isPasswordSet()));
    }

    @Test
    void googleLinksExistingPasswordAccountByEmail() {
        User existing = user(false, UserStatus.ACTIVE);
        googleSays("g-1", "a@x.test", true);
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(existing));

        assertEquals("jwt", service.googleLogin(new GoogleLoginRequest("cred")).getToken());
        assertEquals("g-1", existing.getGoogleSub());
        assertNotNull(existing.getEmailVerifiedAt());
        assertEquals(HASH, existing.getPasswordHash(), "password login keeps working");
    }

    @Test
    void googleUsesLinkedAccountEvenIfEmailChanged() {
        User linked = user(true, UserStatus.ACTIVE);
        linked.setGoogleSub("g-1");
        googleSays("g-1", "renamed@gmail.com", true);
        when(repo.findByGoogleSub("g-1")).thenReturn(Optional.of(linked));
        assertEquals("jwt", service.googleLogin(new GoogleLoginRequest("cred")).getToken());
        verify(repo, never()).save(any());
        verify(repo, never()).saveAndFlush(any());
    }

    @Test
    void googleRejectsLockedUnverifiedOrOtherLinkedAccount() {
        googleSays("g-1", "a@x.test", true);
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(user(true, UserStatus.BANNED)));
        assertEquals(2005L, assertThrows(BusinessException.class,
                () -> service.googleLogin(new GoogleLoginRequest("cred"))).getCode());

        User other = user(true, UserStatus.ACTIVE);
        other.setGoogleSub("g-other");
        when(repo.findByEmailIgnoreCase("a@x.test")).thenReturn(Optional.of(other));
        assertEquals(2008L, assertThrows(BusinessException.class,
                () -> service.googleLogin(new GoogleLoginRequest("cred"))).getCode());

        googleSays("g-2", "b@x.test", false);
        assertEquals(2008L, assertThrows(BusinessException.class,
                () -> service.googleLogin(new GoogleLoginRequest("cred"))).getCode());
        verifyNoInteractions(sessionTokens);
    }

    /** Hai lượt đăng ký cùng email cùng lúc: lượt sau bị UNIQUE chặn phải nhận lỗi email đã đăng ký, không phải 500. */
    @Test
    void concurrentRegistrationReportsEmailTaken() {
        when(repo.saveAndFlush(any(User.class))).thenThrow(new org.springframework.dao.DataIntegrityViolationException("x",
                new java.sql.SQLIntegrityConstraintViolationException("Duplicate entry 'a@x.test' for key 'users.uq_users_email'")));
        var ex = assertThrows(BusinessException.class,
                () -> service.register(new RegisterRequest("a@x.test", "Abc12345", null)));
        assertEquals(ErrorCode.EMAIL_ALREADY_EXISTS.getCode(), ex.getCode());
    }
}
