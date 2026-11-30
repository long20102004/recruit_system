package recruit.demo.service.impl;

import java.util.List;
import org.springframework.security.crypto.password.PasswordEncoder;
import recruit.demo.dto.admin.CreateAdminRequest;
import recruit.demo.config.AuthProperties;
import recruit.demo.exception.ApiException;
import recruit.demo.service.AuthMailService;
import recruit.demo.service.OneTimeTokenService;
import recruit.demo.service.RbacService;
import recruit.demo.service.*;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.enums.AccountType;
import recruit.demo.entity.User;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.BusinessException;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.repository.UserRepository;
import recruit.demo.security.UserPrincipal;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

/** specs/003-auth-flow US4. */
class AdminUserServiceTest {

    private UserRepository repo;
    private UserCacheInvalidator cache;
    private AuditLogRepository auditLogs;
    private OneTimeTokenService tokens;
    private RbacService rbac;
    private PasswordEncoder encoder;
    private AuthMailService mail;
    private AdminUserService service;

    @BeforeEach
    void setUp() {
        repo = mock(UserRepository.class);
        cache = mock(UserCacheInvalidator.class);
        auditLogs = mock(AuditLogRepository.class);
        tokens = mock(OneTimeTokenService.class);
        rbac = mock(RbacService.class);
        encoder = mock(PasswordEncoder.class);
        when(repo.saveAndFlush(any(User.class))).thenAnswer(i -> i.getArgument(0));
        mail = mock(AuthMailService.class);
        when(repo.save(any(User.class))).thenAnswer(i -> i.getArgument(0));
        service = new AdminUserServiceImpl(repo, cache, auditLogs, rbac, tokens, mail, new AuthProperties(), encoder);
        loginAs(1, AccountType.SYSTEM);
    }

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    private static void loginAs(int id, AccountType role) {
        var p = new UserPrincipal(id, "u" + id + "@x.test", "", "U", role, UserStatus.ACTIVE);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
    }

    private void stubUser(int id, AccountType role, UserStatus status) {
        when(repo.findById(id)).thenReturn(Optional.of(
                User.builder().id(id).email("t@x.test").fullName("T").passwordHash("h").accountType(role).status(status).build()));
    }

    @Test
    void lockBansRevokesSessionsAndEvictsCache() {
        stubUser(5, AccountType.CANDIDATE, UserStatus.ACTIVE);
        var dto = service.lock(5, "  spam  ");
        assertEquals(UserStatus.BANNED, dto.getStatus());
        assertEquals("spam", dto.getLockedReason());
        assertNotNull(dto.getLockedAt());
        verify(repo).save(argThat(u -> u.getSessionsValidAfter() != null));
        verify(cache).evictAfterCommit(5);
    }

    @Test
    void cannotLockSelf() {
        stubUser(1, AccountType.SYSTEM, UserStatus.ACTIVE);
        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(1, 2));
        assertEquals(2007L, assertThrows(BusinessException.class, () -> service.lock(1, "x")).getCode());
        verify(repo, never()).save(any());
    }

    @Test
    void onlyActiveSuperAdminLocksOrUnlocksAnotherAdmin() {
        stubUser(2, AccountType.SYSTEM, UserStatus.ACTIVE);
        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(2, 3));
        assertThrows(ApiException.class, () -> service.lock(2, "x"));
        assertThrows(ApiException.class, () -> service.unlock(2));
        verify(repo, never()).save(any());

        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(1, 2));
        assertEquals(UserStatus.BANNED, service.lock(2, "x").getStatus());
    }

    @Test
    void createAdminSendsInvitationAndGivesDefaultSystemRole() {
        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(1));
        when(tokens.issue(any(), any(), any())).thenReturn("tok");
        when(encoder.encode(any())).thenReturn("hash");
        when(repo.saveAndFlush(any(User.class))).thenAnswer(i -> {
            User u = i.getArgument(0);
            u.setId(9);
            return u;
        });
        var dto = service.createAdmin(new CreateAdminRequest(" Quản Trị ", " New@X.Test "));
        assertEquals("new@x.test", dto.getEmail());
        assertEquals(AccountType.SYSTEM, dto.getAccountType());
        assertFalse(dto.isEmailVerified());
        verify(rbac).assignDefaultRole(9, AccountType.SYSTEM);
        verify(mail).sendAdminInvitation("new@x.test", "Quản Trị", "tok");
    }

    @Test
    void createAdminRejectsNonSuperAdminAndExistingEmail() {
        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(2));
        assertThrows(ApiException.class, () -> service.createAdmin(new CreateAdminRequest("A", "a@x.test")));
        when(rbac.lockActiveSuperAdmins()).thenReturn(List.of(1));
        when(repo.existsByEmailIgnoreCase("a@x.test")).thenReturn(true);
        assertThrows(BusinessException.class, () -> service.createAdmin(new CreateAdminRequest("A", "a@x.test")));
        verify(repo, never()).saveAndFlush(any());
    }

    @Test
    void unlockRestoresActiveAndKeepsRevocationMark() {
        when(repo.findById(5)).thenReturn(Optional.of(User.builder().id(5).email("t@x.test").fullName("T")
                .passwordHash("h").accountType(AccountType.CANDIDATE).status(UserStatus.BANNED).lockedReason("spam")
                .sessionsValidAfter(java.time.LocalDateTime.now()).build()));
        var dto = service.unlock(5);
        assertEquals(UserStatus.ACTIVE, dto.getStatus());
        assertNull(dto.getLockedReason());
        verify(repo).save(argThat(u -> u.getSessionsValidAfter() != null));
        verify(cache).evictAfterCommit(5);
    }

    @Test
    void resetPasswordSendsLinkWithoutChangingPassword() {
        stubUser(5, AccountType.COMPANY, UserStatus.ACTIVE);
        when(tokens.tryAcquireCooldown(any(), any(), any())).thenReturn(true);
        when(tokens.issue(any(), any(), any())).thenReturn("tok");
        service.sendPasswordReset(5);
        verify(mail).sendPasswordReset("t@x.test", "T", "tok");
        verify(repo, never()).save(any(User.class));
    }

    @Test
    void resetPasswordRejectsLockedAccountAndCooldown() {
        stubUser(5, AccountType.COMPANY, UserStatus.BANNED);
        assertThrows(ApiException.class, () -> service.sendPasswordReset(5));
        stubUser(6, AccountType.COMPANY, UserStatus.ACTIVE);
        assertThrows(ApiException.class, () -> service.sendPasswordReset(6));
        verify(mail, never()).sendPasswordReset(any(), any(), any());
    }
}
