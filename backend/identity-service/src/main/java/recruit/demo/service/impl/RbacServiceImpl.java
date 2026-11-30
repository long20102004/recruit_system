package recruit.demo.service.impl;

import org.springframework.transaction.annotation.Propagation;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.enums.AccountType;
import recruit.demo.exception.ApiException;
import recruit.demo.service.RbacService;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Đọc quyền thẳng từ DB; các service khác đã có cache tóm tắt người dùng ở Redis.
 * Vai trò khác khu tài khoản hoặc khác công ty bị bỏ qua dù đã gán.
 */
@Service
@RequiredArgsConstructor
public class RbacServiceImpl implements RbacService {

    private static final String ACTIVE_ROLES = """
            FROM user_roles ur
            JOIN users u ON u.id = ur.user_id
            JOIN roles r ON r.id = ur.role_id AND r.status = 'ACTIVE' AND r.portal = u.account_type
                        AND (r.company_id IS NULL OR r.company_id = u.company_id)
            """;

    private static final String PERMISSIONS = """
            SELECT DISTINCT CONCAT(s.code, ':', sa.action_code) AS cell
            """ + ACTIVE_ROLES + """
            JOIN screens s ON s.portal = r.portal AND s.active = 1
            JOIN screen_actions sa ON sa.screen_id = s.id
            JOIN role_screen_actions rsa
              ON rsa.role_id = r.id AND rsa.screen_id = s.id AND rsa.action_code = sa.action_code
            WHERE ur.user_id = ?
            ORDER BY cell
            """;

    private static final String ROLE_CODES = "SELECT r.code " + ACTIVE_ROLES + "WHERE ur.user_id = ? ORDER BY r.code";

    private static final String ROLE_NAMES = "SELECT ur.user_id, r.name " + ACTIVE_ROLES + "WHERE ur.user_id IN (%s) ORDER BY r.name";

    private static final String SUPER_ADMINS = """
            SELECT u.id FROM users u JOIN user_roles ur ON ur.user_id = u.id JOIN roles r ON r.id = ur.role_id
            WHERE r.code = 'SUPER_ADMIN' AND r.company_id IS NULL AND u.account_type = 'SYSTEM' AND u.status = 'ACTIVE'
            ORDER BY u.id FOR UPDATE
            """;
    private static final String DEFAULT_ROLE = "SELECT id FROM roles WHERE scope = 'DEFAULT' AND portal = ?";
    private static final String ASSIGN = "INSERT IGNORE INTO user_roles (user_id, role_id) VALUES (?, ?)";

    private final JdbcTemplate jdbc;

    @Override
    @Transactional(readOnly = true)
    public List<String> permissionsOf(Integer userId) {
        return jdbc.queryForList(PERMISSIONS, String.class, userId);
    }

    @Override
    @Transactional(readOnly = true)
    public List<String> roleCodesOf(Integer userId) {
        return jdbc.queryForList(ROLE_CODES, String.class, userId);
    }

    @Override
    @Transactional(readOnly = true)
    public Map<Integer, List<String>> roleNamesOf(Collection<Integer> userIds) {
        Map<Integer, List<String>> out = new HashMap<>();
        if (userIds.isEmpty()) return out;
        String marks = String.join(",", Collections.nCopies(userIds.size(), "?"));
        jdbc.query(ROLE_NAMES.formatted(marks), rs -> {
            out.computeIfAbsent(rs.getInt(1), k -> new ArrayList<>()).add(rs.getString(2));
        }, userIds.toArray());
        return out;
    }

    @Override
    @Transactional(propagation = Propagation.MANDATORY)
    public List<Integer> lockActiveSuperAdmins() {
        return jdbc.queryForList(SUPER_ADMINS, Integer.class);
    }

    @Override
    @Transactional
    public void assignDefaultRole(Integer userId, AccountType accountType) {
        List<Integer> roleIds = jdbc.queryForList(DEFAULT_ROLE, Integer.class, accountType.name());
        if (roleIds.isEmpty()) {
            throw new ApiException(HttpStatus.CONFLICT, "Chưa cấu hình vai trò mặc định cho loại tài khoản này. Vui lòng liên hệ quản trị viên.");
        }
        roleIds.forEach(roleId -> jdbc.update(ASSIGN, userId, roleId));
    }
}
