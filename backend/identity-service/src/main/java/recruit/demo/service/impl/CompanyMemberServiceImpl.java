package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.dto.company.MemberDto;
import recruit.demo.dto.company.RoleRefDto;
import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.UserRolesDto;
import recruit.demo.entity.AuditLog;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.CompanyMemberService;
import recruit.demo.service.CompanyRoleService;
import recruit.demo.service.UserCacheInvalidator;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

@Service
@RequiredArgsConstructor
public class CompanyMemberServiceImpl implements CompanyMemberService {

    private final JdbcTemplate jdbc;
    private final CompanyAccess access;
    private final CompanyRoleService roles;
    private final UserCacheInvalidator userCache;
    private final AuditLogRepository auditLogs;

    @Override
    @Transactional(readOnly = true)
    public List<MemberDto> members() {
        Integer companyId = access.companyId();
        Integer me = SecurityUtils.currentUser().getId();
        Map<Integer, MemberDto> out = new LinkedHashMap<>();
        jdbc.query("SELECT id, full_name, email, status FROM users WHERE company_id = ? ORDER BY full_name, id", rs -> {
            out.put(rs.getInt("id"), MemberDto.builder().id(rs.getInt("id")).fullName(rs.getString("full_name")).email(rs.getString("email"))
                    .status(UserStatus.valueOf(rs.getString("status"))).self(me.equals(rs.getInt("id"))).roles(new ArrayList<>()).build());
        }, companyId);
        jdbc.query("SELECT ur.user_id, r.id, r.code, r.name, r.company_id IS NULL AS shared FROM user_roles ur JOIN roles r ON r.id = ur.role_id "
                + "JOIN users u ON u.id = ur.user_id WHERE u.company_id = ? ORDER BY r.name", rs -> {
            MemberDto member = out.get(rs.getInt("user_id"));
            member.getRoles().add(new RoleRefDto(rs.getInt("id"), rs.getString("code"), rs.getString("name")));
            if (rs.getBoolean("shared") && CompanyAccess.ADMIN.equals(rs.getString("code"))) member.setAdmin(true);
        }, companyId);
        return new ArrayList<>(out.values());
    }

    @Override
    @Transactional(readOnly = true)
    public UserRolesDto memberRoles(Integer userId) {
        requireMember(userId);
        return new UserRolesDto(roles.roles(), assignedIds(userId));
    }

    @Override
    @Transactional
    public UserRolesDto assignRoles(Integer userId, AssignRolesRequest request) {
        String email = requireMember(userId);
        access.requireCanManage(userId);
        Set<Integer> current = new HashSet<>(assignedIds(userId));
        Set<Integer> wanted = new TreeSet<>(request.getRoleIds());
        Set<Integer> added = new TreeSet<>(wanted);
        added.removeAll(current);
        if (!roles.roles().stream().map(RoleDto::getId).toList().containsAll(added)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Vai trò không dùng được trong công ty này");
        }
        access.requireGrantable(added);
        access.requireAdminLeft(access.companyId(), userId, wanted);
        jdbc.update("DELETE FROM user_roles WHERE user_id = ?", userId);
        wanted.forEach(roleId -> jdbc.update("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)", userId, roleId));
        changed("ASSIGN_MEMBER_ROLES", "Gán vai trò thành viên", email, userId);
        return memberRoles(userId);
    }

    @Override
    @Transactional
    public void remove(Integer userId) {
        if (SecurityUtils.currentUser().getId().equals(userId)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Dùng chức năng rời công ty cho chính bạn");
        }
        String email = requireMember(userId);
        access.requireCanManage(userId);
        detach(access.companyId(), userId);
        changed("REMOVE_MEMBER", "Gỡ thành viên", email, userId);
    }

    @Override
    @Transactional
    public void leave() {
        UserPrincipal me = SecurityUtils.currentUser();
        detach(access.companyId(), me.getId());
        changed("LEAVE_COMPANY", "Rời công ty", me.getEmail(), me.getId());
    }

    private void detach(Integer companyId, Integer userId) {
        access.requireAdminLeft(companyId, userId, List.of());
        jdbc.update("DELETE FROM user_roles WHERE user_id = ?", userId);
        jdbc.update("UPDATE users SET company_id = NULL WHERE id = ? AND company_id = ?", userId, companyId);
    }

    private List<Integer> assignedIds(Integer userId) {
        return jdbc.queryForList("SELECT role_id FROM user_roles WHERE user_id = ?", Integer.class, userId);
    }

    /** Trả email; người của công ty khác coi như không tồn tại. */
    private String requireMember(Integer userId) {
        return jdbc.queryForList("SELECT email FROM users WHERE id = ? AND company_id = ?", String.class, userId, access.companyId())
                .stream().findFirst().orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy thành viên"));
    }

    private void changed(String type, String label, String target, Integer userId) {
        UserPrincipal actor = SecurityUtils.currentUser();
        auditLogs.save(AuditLog.builder().eventType(type).eventLabel(label).target(target)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
        userCache.evictAfterCommit(userId);
    }
}
