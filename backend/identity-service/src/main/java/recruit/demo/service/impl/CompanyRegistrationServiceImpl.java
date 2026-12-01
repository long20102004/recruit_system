package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.RecruitmentServiceClient;
import recruit.demo.dto.ServiceDtos.CompanyRegistration;
import recruit.demo.dto.auth.CompanyInfoRequest;
import recruit.demo.exception.ApiException;
import recruit.demo.service.CompanyRegistrationService;

import java.sql.Timestamp;
import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class CompanyRegistrationServiceImpl implements CompanyRegistrationService {

    private final JdbcTemplate jdbc;
    private final RecruitmentServiceClient recruitment;

    @Override
    public void requireNameAvailable(String companyName) {
        if (recruitment.companyNameTaken(clean(companyName)).taken()) {
            throw new ApiException(HttpStatus.CONFLICT,
                    "Công ty này đã có trên HireLens. Hãy nhờ quản trị viên công ty mời bạn vào, hoặc dùng tên khác.");
        }
    }

    @Override
    @Transactional
    public void save(Integer userId, CompanyInfoRequest info) {
        jdbc.update("INSERT INTO company_registrations (user_id, company_name, business_model, company_size, industry, website, description, terms_accepted_at) "
                        + "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                userId, clean(info.getCompanyName()), info.getBusinessModel(), blankToNull(info.getCompanySize()), blankToNull(info.getIndustry()),
                blankToNull(info.getWebsite()), blankToNull(info.getDescription()), Timestamp.valueOf(LocalDateTime.now().withNano(0)));
    }

    @Override
    @Transactional(readOnly = true)
    public CompanyRegistration find(Integer userId) {
        return jdbc.query("SELECT cr.*, u.email, u.phone FROM company_registrations cr JOIN users u ON u.id = cr.user_id WHERE cr.user_id = ?",
                (rs, n) -> new CompanyRegistration(rs.getString("company_name"), rs.getString("business_model"), rs.getString("company_size"),
                        rs.getString("industry"), rs.getString("website"), rs.getString("description"), rs.getString("email"), rs.getString("phone")),
                userId).stream().findFirst().orElseGet(() -> new CompanyRegistration(null, null, null, null, null, null, null, null));
    }

    private static String clean(String name) {
        return name.trim().replaceAll("\\s+", " ");
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s.trim();
    }
}
