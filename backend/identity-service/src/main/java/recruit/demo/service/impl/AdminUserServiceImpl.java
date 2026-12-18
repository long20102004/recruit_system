package recruit.demo.service.impl;

import java.util.UUID;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.beans.factory.ObjectProvider;
import recruit.demo.dto.admin.CreateAdminRequest;
import recruit.demo.service.AuthMailService;
import recruit.demo.service.OneTimeTokenService;
import java.util.Locale;
import java.util.Map;
import java.util.List;
import org.springframework.data.domain.Page;
import recruit.demo.service.RbacService;
import recruit.demo.config.AuthProperties;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.admin.AdminUserDto;
import recruit.demo.entity.AuditLog;
import recruit.demo.entity.User;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.repository.UserRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.AdminUserService;
import recruit.demo.service.UserCacheInvalidator;
import recruit.demo.service.SessionTokenService;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.enums.NotificationType;

import java.time.LocalDateTime;

/** Admin xem danh sách, khoá / mở khoá tài khoản. Khoá vô hiệu mọi phiên và xoá cache để có hiệu lực ngay. */
@Service
@RequiredArgsConstructor
public class AdminUserServiceImpl implements AdminUserService {

    private static final int MAX_PAGE_SIZE = 100;

    private final UserRepository users;
    private final UserCacheInvalidator userCache;
    private final AuditLogRepository auditLogs;
    private final RbacService rbac;
    private final OneTimeTokenService tokens;
    private final AuthMailService mail;
    private final AuthProperties props;
    private final PasswordEncoder passwordEncoder;
    private final SessionTokenService sessionTokens;
    private final ObjectProvider<OutboxWriter> outbox;

    @Transactional(readOnly = true)
    public PageResponse<AdminUserDto> list(String q, UserStatus status, int page, int size) {
        String keyword = q == null || q.isBlank() ? null : q.trim();
        var pageable = PageRequest.of(Math.max(page, 0), Math.min(Math.max(size, 1), MAX_PAGE_SIZE),
                Sort.by(Sort.Direction.DESC, "id"));
        Page<User> found = users.search(keyword, status, pageable);
        Map<Integer, List<String>> roles = rbac.roleNamesOf(found.getContent().stream().map(User::getId).toList());
        return PageResponse.toPageResponse(found.map(u -> toDto(u, roles.getOrDefault(u.getId(), List.of()))));
    }

    @Transactional
    public AdminUserDto lock(Integer id, String reason) {
        User user = require(id);
        UserPrincipal actor = SecurityUtils.currentUser();
        if (user.getId().equals(actor.getId())) {
            throw new BusinessException(ErrorCode.CANNOT_LOCK_USER, "Không thể khoá tài khoản của chính bạn", null);
        }
        // Người gọi là SUPER_ADMIN đang hoạt động (đã khoá dòng) và không tự khoá mình nên luôn còn ít nhất một người.
        if (user.getAccountType() == AccountType.SYSTEM) requireSuperAdmin(actor);
        user.setStatus(UserStatus.BANNED);
        user.setLockedReason(reason.trim());
        user.setLockedAt(LocalDateTime.now());
        user.invalidateSessions();
        users.save(user);
        OutboxWriter writer = outbox.getIfAvailable();
        if (writer != null) {
            writer.add(NotificationConstants.RK_ACCOUNT_LOCKED, NotificationEvent.builder()
                    .type(NotificationType.ACCOUNT_LOCKED).recipientUserIds(List.of(user.getId())).build());
        }
        userCache.evictAfterCommit(user.getId());
        sessionTokens.revokeAllAfterCommit(user.getId());
        auditLogs.save(AuditLog.builder()
                .eventType("LOCK_USER")
                .eventLabel("Khoá tài khoản")
                .badgeClass("badge b-danger")
                .target(user.getEmail())
                .actorUserId(actor.getId())
                .actorEmail(actor.getEmail())
                .build());
        return toDto(user, rbac.roleNamesOf(List.of(user.getId())).getOrDefault(user.getId(), List.of()));
    }

    @Transactional
    public AdminUserDto unlock(Integer id) {
        User user = require(id);
        UserPrincipal actor = SecurityUtils.currentUser();
        if (user.getAccountType() == AccountType.SYSTEM) requireSuperAdmin(actor);
        if (user.getStatus() == UserStatus.BANNED) {
            user.setStatus(UserStatus.ACTIVE);
            user.setLockedReason(null);
            user.setLockedAt(null);
            users.save(user);
            userCache.evictAfterCommit(user.getId());
            auditLogs.save(AuditLog.builder()
                    .eventType("UNLOCK_USER")
                    .eventLabel("Mở khoá tài khoản")
                    .badgeClass("badge b-ok")
                    .target(user.getEmail())
                    .actorUserId(actor.getId())
                    .actorEmail(actor.getEmail())
                    .build());
        }
        return toDto(user, rbac.roleNamesOf(List.of(user.getId())).getOrDefault(user.getId(), List.of()));
    }

    /** Gửi liên kết đặt lại mật khẩu tới email của người dùng; mật khẩu cũ vẫn dùng được cho tới khi họ đặt mật khẩu mới. */
    @Transactional
    public void sendPasswordReset(Integer id) {
        User user = require(id);
        if (user.getStatus() != UserStatus.ACTIVE) {
            throw new ApiException(HttpStatus.CONFLICT, "Tài khoản đang bị khoá hoặc không hoạt động");
        }
        String email = user.getEmail();
        if (!tokens.tryAcquireCooldown(OneTimeTokenService.Purpose.RESET, email.toLowerCase(Locale.ROOT), props.getResendCooldown())) {
            throw new ApiException(HttpStatus.TOO_MANY_REQUESTS, "Vừa gửi liên kết cho tài khoản này, vui lòng thử lại sau ít phút");
        }
        UserPrincipal actor = SecurityUtils.currentUser();
        auditLogs.save(AuditLog.builder().eventType("RESET_PASSWORD").eventLabel("Gửi liên kết đặt lại mật khẩu").target(email)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
        mail.sendPasswordReset(email, user.getFullName(),
                tokens.issue(OneTimeTokenService.Purpose.RESET, user.getId(), props.getResetTokenTtl()));
    }

    /** Tạo tài khoản quản trị nền tảng và gửi liên kết đặt mật khẩu (cũng là bước xác thực email). */
    @Transactional
    public AdminUserDto createAdmin(CreateAdminRequest request) {
        UserPrincipal actor = SecurityUtils.currentUser();
        requireSuperAdmin(actor);
        String email = request.getEmail().trim().toLowerCase(Locale.ROOT);
        if (users.existsByEmailIgnoreCase(email)) {
            throw new BusinessException(ErrorCode.EMAIL_ALREADY_EXISTS,
                    "Email đã có tài khoản. Hãy dùng email riêng cho quản trị viên.", null);
        }
        User user = users.saveAndFlush(User.builder()
                .email(email)
                .fullName(request.getFullName().trim())
                // Mật khẩu ngẫu nhiên không ai biết; chưa xác thực email nên chưa đăng nhập được.
                .passwordHash(passwordEncoder.encode(UUID.randomUUID().toString()))
                .accountType(AccountType.SYSTEM)
                .roleChosen(true)
                .status(UserStatus.ACTIVE)
                .build());
        rbac.assignDefaultRole(user.getId(), AccountType.SYSTEM);
        auditLogs.save(AuditLog.builder().eventType("CREATE_ADMIN").eventLabel("Thêm quản trị viên").target(email)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
        mail.sendAdminInvitation(email, user.getFullName(),
                tokens.issue(OneTimeTokenService.Purpose.RESET, user.getId(), props.getVerifyTokenTtl()));
        return toDto(user, rbac.roleNamesOf(List.of(user.getId())).getOrDefault(user.getId(), List.of()));
    }

    private void requireSuperAdmin(UserPrincipal actor) {
        if (!rbac.lockActiveSuperAdmins().contains(actor.getId())) {
            throw new ApiException(HttpStatus.FORBIDDEN, "Chỉ quản trị nền tảng (SUPER_ADMIN) được thực hiện thao tác này");
        }
    }

    private User require(Integer id) {
        return users.findById(id).orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "User not found"));
    }

    static AdminUserDto toDto(User u, List<String> roles) {
        return new AdminUserDto(u.getId(), u.getFullName(), u.getEmail(), u.getAccountType(), roles, u.getStatus(),
                u.emailVerified(), u.getLockedReason(), u.getLockedAt(), u.getCreatedAt());
    }
}
