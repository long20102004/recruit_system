package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.RecruitmentServiceClient;
import recruit.demo.config.AuthProperties;
import recruit.demo.dto.company.InvitationDto;
import recruit.demo.dto.company.InvitationInfoDto;
import recruit.demo.dto.company.InviteRequest;
import recruit.demo.dto.company.RoleRefDto;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.entity.AuditLog;
import recruit.demo.entity.User;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.NotificationType;
import recruit.demo.exception.ApiException;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.repository.UserRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.AuthMailService;
import recruit.demo.service.CompanyRoleService;
import recruit.demo.service.InvitationService;
import recruit.demo.service.OneTimeTokenService;
import recruit.demo.service.UserCacheInvalidator;
import recruit.demo.util.TokenUtils;
import recruit.demo.util.TransactionUtils;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class InvitationServiceImpl implements InvitationService {

    private static final int MAX_PENDING = 50;
    private static final String PENDING = "PENDING";
    private static final String SELECT = """
            SELECT i.*, u.full_name AS inviter FROM company_invitations i JOIN users u ON u.id = i.invited_by
            """;

    private final JdbcTemplate jdbc;
    private final CompanyAccess access;
    private final CompanyRoleService roles;
    private final UserRepository users;
    private final RecruitmentServiceClient recruitment;
    private final OneTimeTokenService tokens;
    private final AuthMailService mail;
    private final AuthProperties props;
    private final UserCacheInvalidator userCache;
    private final AuditLogRepository auditLogs;
    private final ObjectProvider<OutboxWriter> outbox;

    // ── Phía công ty ────────────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public List<InvitationDto> listOfCompany() {
        return query(SELECT + "WHERE i.company_id = ? ORDER BY FIELD(i.status, 'PENDING') DESC, i.id DESC LIMIT 200", access.companyId());
    }

    @Override
    @Transactional
    public InvitationDto invite(InviteRequest request) {
        Integer companyId = access.companyId();
        String email = request.getEmail().trim().toLowerCase(Locale.ROOT);
        Set<Integer> roleIds = new TreeSet<>(request.getRoleIds());
        List<RoleDto> usable = roles.roles().stream().filter(r -> "ACTIVE".equals(r.getStatus())).toList();
        if (!usable.stream().map(RoleDto::getId).toList().containsAll(roleIds)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Vai trò không dùng được trong công ty này");
        }
        access.requireGrantable(roleIds);
        User existing = users.findByEmailIgnoreCase(email).orElse(null);
        if (existing != null) requireInvitable(existing, companyId);

        LocalDateTime now = LocalDateTime.now().withNano(0);
        // Lời mời cũ đã quá hạn không chặn lời mời mới.
        jdbc.update("UPDATE company_invitations SET status = 'REVOKED' WHERE company_id = ? AND email = ? AND status = 'PENDING' AND expires_at <= ?",
                companyId, email, Timestamp.valueOf(now));
        Long waiting = jdbc.queryForObject("SELECT COUNT(*) FROM company_invitations WHERE company_id = ? AND status = 'PENDING'", Long.class, companyId);
        if (waiting != null && waiting >= MAX_PENDING) {
            throw new ApiException(HttpStatus.CONFLICT, "Công ty đã có " + MAX_PENDING + " lời mời đang chờ, hãy huỷ bớt");
        }
        String companyName = recruitment.companyName(companyId).name();
        String token = TokenUtils.randomToken();
        try {
            jdbc.update("INSERT INTO company_invitations (company_id, company_name, email, token_hash, invited_by, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    companyId, companyName, email, TokenUtils.sha256(token), SecurityUtils.currentUser().getId(),
                    Timestamp.valueOf(now), Timestamp.valueOf(now.plus(props.getInvitationTtl())));
        } catch (DuplicateKeyException ex) {
            throw new ApiException(HttpStatus.CONFLICT, "Email này đang có lời mời chờ phản hồi, hãy dùng Gửi lại");
        }
        Integer id = jdbc.queryForObject("SELECT LAST_INSERT_ID()", Integer.class);
        roleIds.forEach(roleId -> jdbc.update("INSERT INTO company_invitation_roles (invitation_id, role_id) VALUES (?, ?)", id, roleId));
        tokens.tryAcquireCooldown(OneTimeTokenService.Purpose.INVITE, companyId + ":" + email, props.getResendCooldown());
        InvitationDto dto = require(id);
        audit("INVITE_MEMBER", "Mời thành viên", email);
        deliver(dto, token, existing);
        return dto;
    }

    @Override
    @Transactional
    public InvitationDto resend(Integer id) {
        Integer companyId = access.companyId();
        InvitationDto current = requireOfCompany(id);
        if (!PENDING.equals(current.getStatus()) && !"EXPIRED".equals(current.getStatus())) {
            throw new ApiException(HttpStatus.CONFLICT, "Lời mời đã được phản hồi hoặc đã huỷ");
        }
        User existing = users.findByEmailIgnoreCase(current.getEmail()).orElse(null);
        if (existing != null) requireInvitable(existing, companyId);
        if (!tokens.tryAcquireCooldown(OneTimeTokenService.Purpose.INVITE, companyId + ":" + current.getEmail(), props.getResendCooldown())) {
            throw new ApiException(HttpStatus.TOO_MANY_REQUESTS, "Vừa gửi, vui lòng chờ một phút rồi thử lại");
        }
        String token = TokenUtils.randomToken();
        int changed = jdbc.update("UPDATE company_invitations SET token_hash = ?, expires_at = ? WHERE id = ? AND status = 'PENDING'",
                TokenUtils.sha256(token), Timestamp.valueOf(LocalDateTime.now().withNano(0).plus(props.getInvitationTtl())), id);
        if (changed == 0) throw new ApiException(HttpStatus.CONFLICT, "Lời mời đã được phản hồi hoặc đã huỷ");
        InvitationDto dto = require(id);
        audit("RESEND_INVITATION", "Gửi lại lời mời", dto.getEmail());
        deliver(dto, token, existing);
        return dto;
    }

    @Override
    @Transactional
    public void revoke(Integer id) {
        InvitationDto dto = requireOfCompany(id);
        close(id, "REVOKED");
        audit("REVOKE_INVITATION", "Huỷ lời mời", dto.getEmail());
    }

    // ── Phía người được mời ─────────────────────────────

    @Override
    @Transactional(readOnly = true)
    public List<InvitationDto> mine() {
        UserPrincipal me = SecurityUtils.currentUser();
        if (me.getCompanyId() != null || me.getAccountType() == AccountType.SYSTEM) return List.of();
        return query(SELECT + "WHERE i.email = ? AND i.status = 'PENDING' AND i.expires_at > ? ORDER BY i.id DESC",
                me.getEmail().toLowerCase(Locale.ROOT), Timestamp.valueOf(LocalDateTime.now()));
    }

    @Override
    @Transactional
    public void accept(Integer id) {
        UserPrincipal me = SecurityUtils.currentUser();
        // Khoá tài khoản trước: hai lời mời được chấp nhận cùng lúc thì chỉ một cái thành công.
        jdbc.queryForList("SELECT id FROM users WHERE id = ? FOR UPDATE", Integer.class, me.getId());
        InvitationDto dto = requireMine(id);
        Integer companyId = jdbc.queryForObject("SELECT company_id FROM company_invitations WHERE id = ?", Integer.class, id);
        Integer inviter = jdbc.queryForObject("SELECT invited_by FROM company_invitations WHERE id = ?", Integer.class, id);
        requireInvitable(users.findForUpdate(me.getId()).orElseThrow(), companyId);
        List<Integer> roleIds = jdbc.queryForList("SELECT r.id FROM company_invitation_roles ir JOIN roles r ON r.id = ir.role_id "
                + "WHERE ir.invitation_id = ? AND r.portal = 'COMPANY' AND (r.company_id IS NULL OR r.company_id = ?)", Integer.class, id, companyId);
        if (roleIds.isEmpty()) throw new ApiException(HttpStatus.CONFLICT, "Vai trò trong lời mời không còn, hãy đề nghị công ty mời lại");
        close(id, "ACCEPTED");
        jdbc.update("UPDATE users SET account_type = 'COMPANY', role_chosen = 1, company_id = ? WHERE id = ?", companyId, me.getId());
        jdbc.update("DELETE FROM user_roles WHERE user_id = ?", me.getId());
        roleIds.forEach(roleId -> jdbc.update("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", me.getId(), roleId));
        audit("ACCEPT_INVITATION", "Vào công ty", dto.getCompanyName());
        userCache.evictAfterCommit(me.getId());
        notify(inviter, "Lời mời được chấp nhận", me.getFullName() + " (" + me.getEmail() + ") đã vào " + dto.getCompanyName(), "/recruiter/team");
    }

    @Override
    @Transactional
    public void decline(Integer id) {
        UserPrincipal me = SecurityUtils.currentUser();
        InvitationDto dto = requireMine(id);
        Integer inviter = jdbc.queryForObject("SELECT invited_by FROM company_invitations WHERE id = ?", Integer.class, id);
        close(id, "DECLINED");
        audit("DECLINE_INVITATION", "Từ chối lời mời", dto.getCompanyName());
        notify(inviter, "Lời mời bị từ chối", me.getEmail() + " đã từ chối vào " + dto.getCompanyName(), "/recruiter/team");
    }

    @Override
    @Transactional(readOnly = true)
    public InvitationInfoDto byToken(String token) {
        InvitationDto dto = findByToken(token).orElseThrow(() -> new BusinessException(ErrorCode.INVALID_LINK_TOKEN,
                "Lời mời không tồn tại, đã hết hạn, đã huỷ hoặc đã được phản hồi", null));
        return new InvitationInfoDto(dto.getCompanyName(), dto.getEmail(), dto.getExpiresAt(), users.existsByEmailIgnoreCase(dto.getEmail()));
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<String> emailOfToken(String token) {
        return findByToken(token).map(InvitationDto::getEmail);
    }

    // ── Chung ───────────────────────────────────────────

    /** Một người một công ty; ứng viên và quản trị nền tảng không vào được công ty. */
    private static void requireInvitable(User user, Integer companyId) {
        if (companyId.equals(user.getCompanyId())) throw new ApiException(HttpStatus.CONFLICT, "Tài khoản đã là thành viên công ty");
        if (user.getCompanyId() != null) throw new ApiException(HttpStatus.CONFLICT, "Tài khoản đang thuộc một công ty khác");
        if (user.getAccountType() == AccountType.SYSTEM || (user.isRoleChosen() && user.getAccountType() == AccountType.CANDIDATE)) {
            throw new ApiException(HttpStatus.CONFLICT, "Email này đang dùng cho loại tài khoản khác, hãy dùng email công ty");
        }
    }

    private Optional<InvitationDto> findByToken(String token) {
        if (token == null || token.isBlank() || token.length() > 200) return Optional.empty();
        return query(SELECT + "WHERE i.token_hash = ? AND i.status = 'PENDING' AND i.expires_at > ?",
                TokenUtils.sha256(token), Timestamp.valueOf(LocalDateTime.now())).stream().findFirst();
    }

    private InvitationDto require(Integer id) {
        return query(SELECT + "WHERE i.id = ?", id).stream().findFirst().orElseThrow(InvitationServiceImpl::notFound);
    }

    private InvitationDto requireOfCompany(Integer id) {
        return query(SELECT + "WHERE i.id = ? AND i.company_id = ?", id, access.companyId()).stream().findFirst()
                .orElseThrow(InvitationServiceImpl::notFound);
    }

    private InvitationDto requireMine(Integer id) {
        InvitationDto dto = query(SELECT + "WHERE i.id = ? AND i.email = ?", id, SecurityUtils.currentUser().getEmail().toLowerCase(Locale.ROOT))
                .stream().findFirst().orElseThrow(InvitationServiceImpl::notFound);
        if (!PENDING.equals(dto.getStatus())) throw new ApiException(HttpStatus.CONFLICT, "Lời mời đã hết hạn hoặc không còn hiệu lực");
        return dto;
    }

    /** Chỉ lời mời đang chờ đổi trạng thái được, nên mỗi lời mời dùng đúng một lần. */
    private void close(Integer id, String status) {
        int changed = jdbc.update("UPDATE company_invitations SET status = ?, responded_at = ? WHERE id = ? AND status = 'PENDING'",
                status, Timestamp.valueOf(LocalDateTime.now().withNano(0)), id);
        if (changed == 0) throw new ApiException(HttpStatus.CONFLICT, "Lời mời đã hết hạn hoặc không còn hiệu lực");
    }

    private List<InvitationDto> query(String sql, Object... args) {
        LocalDateTime now = LocalDateTime.now();
        List<InvitationDto> out = jdbc.query(sql, (rs, n) -> {
            LocalDateTime expires = rs.getTimestamp("expires_at").toLocalDateTime();
            String status = rs.getString("status");
            return InvitationDto.builder().id(rs.getInt("id")).companyName(rs.getString("company_name")).email(rs.getString("email"))
                    .status(PENDING.equals(status) && !expires.isAfter(now) ? "EXPIRED" : status)
                    .invitedByName(rs.getString("inviter")).createdAt(rs.getTimestamp("created_at").toLocalDateTime())
                    .expiresAt(expires).build();
        }, args);
        out.forEach(i -> i.setRoles(jdbc.query("SELECT r.id, r.code, r.name FROM company_invitation_roles ir JOIN roles r ON r.id = ir.role_id "
                + "WHERE ir.invitation_id = ? ORDER BY r.name", (rs, n) -> new RoleRefDto(rs.getInt(1), rs.getString(2), rs.getString(3)), i.getId())));
        return out;
    }

    /** Email gửi sau commit; email đã có tài khoản thì thêm thông báo trên hệ thống. */
    private void deliver(InvitationDto dto, String token, User existing) {
        TransactionUtils.afterCommit(() ->
                mail.sendCompanyInvitation(dto.getEmail(), dto.getCompanyName(), dto.getInvitedByName(), token, props.getInvitationTtl()));
        if (existing != null) {
            String roleNames = dto.getRoles().stream().map(RoleRefDto::getName).collect(Collectors.joining(", "));
            notify(existing.getId(), "Lời mời tham gia công ty", dto.getCompanyName() + " mời bạn tham gia với vai trò " + roleNames, "/invitations");
        }
    }

    private void notify(Integer userId, String title, String body, String link) {
        OutboxWriter writer = outbox.getIfAvailable();
        if (writer == null) return;
        writer.add(NotificationConstants.RK_COMPANY_MEMBER_INVITED, NotificationEvent.builder().type(NotificationType.COMPANY_INVITE)
                .recipientUserIds(List.of(userId)).title(title).body(body).link(link).data(Map.of()).build());
    }

    private void audit(String type, String label, String target) {
        UserPrincipal actor = SecurityUtils.currentUser();
        auditLogs.save(AuditLog.builder().eventType(type).eventLabel(label).target(target)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
    }

    private static ApiException notFound() {
        return new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy lời mời");
    }
}
