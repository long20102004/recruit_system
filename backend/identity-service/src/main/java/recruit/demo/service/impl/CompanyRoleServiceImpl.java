package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;
import recruit.demo.entity.AuditLog;
import recruit.demo.enums.AccountType;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.AuditLogRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.CompanyRoleService;
import recruit.demo.service.RbacAdminService;
import recruit.demo.service.UserCacheInvalidator;

import java.util.List;
import java.util.Set;

@Service
@RequiredArgsConstructor
public class CompanyRoleServiceImpl implements CompanyRoleService {

    private static final String OWN = "COMPANY";
    /** Giữ chỗ kể cả khi vai trò mặc định bị xoá. */
    private static final Set<String> RESERVED = Set.of("SUPER_ADMIN", "ADMIN", "CANDIDATE");

    /** Số tài khoản chỉ đếm trong công ty, không lộ số liệu công ty khác. */
    private static final String SELECT = """
            SELECT r.*, (SELECT COUNT(*) FROM user_roles ur JOIN users u ON u.id = ur.user_id
                         WHERE ur.role_id = r.id AND u.company_id = ?) AS user_count
            FROM roles r
            WHERE r.portal = 'COMPANY' AND (r.company_id = ? OR (r.company_id IS NULL AND r.status = 'ACTIVE'))
            """;
    private static final RowMapper<RoleDto> ROLE = (rs, n) -> RoleDto.builder()
            .id(rs.getInt("id")).code(rs.getString("code")).name(rs.getString("name"))
            .description(rs.getString("description")).scope(rs.getString("scope"))
            .portal(AccountType.valueOf(rs.getString("portal"))).status(rs.getString("status"))
            .userCount(rs.getLong("user_count")).deletable(OWN.equals(rs.getString("scope"))).build();

    private final JdbcTemplate jdbc;
    private final CompanyAccess access;
    private final RbacAdminService rbac;
    private final UserCacheInvalidator userCache;
    private final AuditLogRepository auditLogs;

    @Override
    @Transactional(readOnly = true)
    public List<RoleDto> roles() {
        Integer companyId = access.companyId();
        return jdbc.query(SELECT + " ORDER BY FIELD(r.scope, 'DEFAULT', 'SYSTEM', 'COMPANY'), r.code", ROLE, companyId, companyId);
    }

    @Override
    @Transactional(readOnly = true)
    public MatrixDto matrix(Integer roleId) {
        return rbac.matrixOf(require(roleId));
    }

    @Override
    @Transactional(readOnly = true)
    public MatrixDto template() {
        access.companyId();
        return rbac.matrixTemplate();
    }

    @Override
    @Transactional
    public RoleDto create(RoleRequest request) {
        Integer companyId = access.companyId();
        Long taken = jdbc.queryForObject("SELECT COUNT(*) FROM roles WHERE code = ? AND company_id IS NULL", Long.class, request.getCode());
        if (RESERVED.contains(request.getCode()) || (taken != null && taken > 0)) {
            throw new ApiException(HttpStatus.CONFLICT, "Mã vai trò đã được hệ thống dùng");
        }
        try {
            jdbc.update("INSERT INTO roles (code, name, description, scope, portal, company_id, status) VALUES (?, ?, ?, 'COMPANY', 'COMPANY', ?, ?)",
                    request.getCode(), request.getName().trim(), request.getDescription(), companyId, request.getStatus());
        } catch (DuplicateKeyException ex) {
            throw new ApiException(HttpStatus.CONFLICT, "Mã vai trò đã tồn tại");
        }
        Integer id = jdbc.queryForObject("SELECT LAST_INSERT_ID()", Integer.class);
        saveMatrix(require(id), request);
        changed("CREATE_COMPANY_ROLE", "Tạo vai trò công ty", request.getCode());
        return require(id);
    }

    @Override
    @Transactional
    public RoleDto update(Integer roleId, RoleRequest request) {
        RoleDto role = requireOwn(roleId);
        if (!role.getCode().equals(request.getCode())) throw new ApiException(HttpStatus.BAD_REQUEST, "Không đổi được mã vai trò");
        // Mở lại vai trò đang ẩn là cấp lại toàn bộ quyền của nó.
        if ("HIDDEN".equals(role.getStatus()) && "ACTIVE".equals(request.getStatus())) access.requireOwned(access.cellsOf(roleId));
        jdbc.update("UPDATE roles SET name = ?, description = ?, status = ? WHERE id = ?",
                request.getName().trim(), request.getDescription(), request.getStatus(), roleId);
        saveMatrix(role, request);
        changed("UPDATE_COMPANY_ROLE", "Sửa vai trò công ty", role.getCode());
        return require(roleId);
    }

    @Override
    @Transactional
    public void delete(Integer roleId) {
        RoleDto role = requireOwn(roleId);
        if (role.getUserCount() > 0) {
            throw new ApiException(HttpStatus.CONFLICT, "Vai trò đang gán cho " + role.getUserCount() + " thành viên");
        }
        Long invited = jdbc.queryForObject("SELECT COUNT(*) FROM company_invitation_roles ir JOIN company_invitations i ON i.id = ir.invitation_id "
                + "WHERE ir.role_id = ? AND i.status = 'PENDING'", Long.class, roleId);
        if (invited != null && invited > 0) throw new ApiException(HttpStatus.CONFLICT, "Vai trò đang có trong lời mời chờ phản hồi");
        jdbc.update("DELETE FROM roles WHERE id = ?", roleId);
        changed("DELETE_COMPANY_ROLE", "Xoá vai trò công ty", role.getCode());
    }

    /** Ô mới thêm phải là quyền người sửa đang có, trừ khi là ADMIN. */
    private void saveMatrix(RoleDto role, RoleRequest request) {
        Set<String> before = access.cellsOf(role.getId());
        rbac.saveMatrix(role, request.getRows());
        Set<String> added = access.cellsOf(role.getId());
        added.removeAll(before);
        access.requireOwned(added);
    }

    private RoleDto require(Integer roleId) {
        Integer companyId = access.companyId();
        return jdbc.query(SELECT + " AND r.id = ?", ROLE, companyId, companyId, roleId).stream().findFirst()
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy vai trò"));
    }

    private RoleDto requireOwn(Integer roleId) {
        RoleDto role = require(roleId);
        if (!OWN.equals(role.getScope())) throw new ApiException(HttpStatus.FORBIDDEN, "Công ty không sửa được vai trò mặc định và vai trò hệ thống");
        return role;
    }

    private void changed(String type, String label, String target) {
        UserPrincipal actor = SecurityUtils.currentUser();
        auditLogs.save(AuditLog.builder().eventType(type).eventLabel(label).target(target)
                .actorUserId(actor.getId()).actorEmail(actor.getEmail()).build());
        userCache.evictAllAfterCommit();
    }
}
