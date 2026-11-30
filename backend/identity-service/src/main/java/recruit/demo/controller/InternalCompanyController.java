package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.ServiceDtos.CompanyMember;

import java.util.List;

/** Thành viên đang hoạt động của một công ty, cho các dịch vụ khác gửi thông báo. */
@RestController
@RequestMapping("/internal/companies")
@RequiredArgsConstructor
public class InternalCompanyController {

    private static final String MEMBERS = """
            SELECT u.id, EXISTS (SELECT 1 FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                                 WHERE ur.user_id = u.id AND r.code = 'ADMIN' AND r.company_id IS NULL) AS is_admin
            FROM users u WHERE u.company_id = ? AND u.status = 'ACTIVE' ORDER BY u.id
            """;

    private final JdbcTemplate jdbc;

    @GetMapping("/{companyId}/members")
    public List<CompanyMember> members(@PathVariable Integer companyId) {
        return jdbc.query(MEMBERS, (rs, n) -> new CompanyMember(rs.getInt(1), rs.getBoolean(2)), companyId);
    }
}
