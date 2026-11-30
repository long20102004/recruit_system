package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;
import recruit.demo.exception.ApiException;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.RbacService;

import java.util.Collection;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Công ty của người gọi và các giới hạn khi cấp quyền trong công ty (specs/012 FR-006 → FR-008). */
@Component
@RequiredArgsConstructor
public class CompanyAccess {

    static final String ADMIN = "ADMIN";

    private static final String ADMIN_ROLE_ID = "SELECT id FROM roles WHERE code = 'ADMIN' AND company_id IS NULL";
    /** Đọc có khoá: hai người cùng gỡ ADMIN thì người sau thấy kết quả của người trước. */
    private static final String LOCK_ACTIVE_ADMINS = """
            SELECT u.id FROM users u JOIN user_roles ur ON ur.user_id = u.id JOIN roles r ON r.id = ur.role_id
            WHERE u.company_id = ? AND u.status = 'ACTIVE' AND r.code = 'ADMIN' AND r.company_id IS NULL
            ORDER BY u.id FOR UPDATE OF u, ur
            """;
    private static final String CELLS = """
            SELECT CONCAT(s.code, ':', rsa.action_code) FROM role_screen_actions rsa
            JOIN screens s ON s.id = rsa.screen_id WHERE rsa.role_id = ?
            """;

    private final JdbcTemplate jdbc;
    private final RbacService rbac;

    Integer companyId() {
        Integer id = SecurityUtils.currentUser().getCompanyId();
        if (id == null) throw new ApiException(HttpStatus.FORBIDDEN, "Bạn chưa thuộc công ty nào");
        return id;
    }

    boolean callerIsAdmin() {
        return rbac.roleCodesOf(SecurityUtils.currentUser().getId()).contains(ADMIN);
    }

    boolean isAdmin(Integer userId) {
        Long n = jdbc.queryForObject("SELECT COUNT(*) FROM user_roles WHERE user_id = ? AND role_id = (" + ADMIN_ROLE_ID + ")", Long.class, userId);
        return n != null && n > 0;
    }

    Set<String> cellsOf(Integer roleId) {
        return new HashSet<>(jdbc.queryForList(CELLS, String.class, roleId));
    }

    /** Người không phải ADMIN không gán được vai trò ADMIN và vai trò có quyền mình không có. */
    void requireGrantable(Collection<Integer> roleIds) {
        if (roleIds.isEmpty() || callerIsAdmin()) return;
        List<Integer> adminRole = jdbc.queryForList(ADMIN_ROLE_ID, Integer.class);
        for (Integer roleId : roleIds) {
            if (adminRole.contains(roleId)) throw forbidden("Chỉ ADMIN công ty gán được vai trò ADMIN");
            requireOwned(cellsOf(roleId));
        }
    }

    void requireOwned(Collection<String> cells) {
        UserPrincipal actor = SecurityUtils.currentUser();
        if (!actor.getPermissions().containsAll(cells) && !callerIsAdmin()) {
            throw forbidden("Không cấp được quyền mà bạn không có");
        }
    }

    /** Người không phải ADMIN không thao tác được trên ADMIN. */
    void requireCanManage(Integer userId) {
        if (isAdmin(userId) && !callerIsAdmin()) throw forbidden("Chỉ ADMIN công ty thao tác được trên ADMIN khác");
    }

    /** Công ty luôn còn ít nhất một ADMIN đang hoạt động sau khi người này chỉ còn các vai trò newRoleIds. */
    void requireAdminLeft(Integer companyId, Integer userId, Collection<Integer> newRoleIds) {
        List<Integer> admins = jdbc.queryForList(LOCK_ACTIVE_ADMINS, Integer.class, companyId);
        if (!admins.contains(userId) || admins.size() > 1) return;
        if (jdbc.queryForList(ADMIN_ROLE_ID, Integer.class).stream().noneMatch(newRoleIds::contains)) {
            throw new ApiException(HttpStatus.CONFLICT, "Công ty phải còn ít nhất một ADMIN");
        }
    }

    private static ApiException forbidden(String message) {
        return new ApiException(HttpStatus.FORBIDDEN, message);
    }
}
