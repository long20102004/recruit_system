package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.IdentityServiceClient;
import recruit.demo.dto.ServiceDtos.CompanyLink;
import recruit.demo.dto.ServiceDtos.CompanyRegistration;
import recruit.demo.entity.Company;
import recruit.demo.entity.RecruiterProfile;
import recruit.demo.enums.AccountType;
import recruit.demo.repository.CandidateProfileRepository;
import recruit.demo.repository.CompanyRepository;
import recruit.demo.repository.RecruiterProfileRepository;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.ProfileProvisioningService;

@Service
@RequiredArgsConstructor
public class ProfileProvisioningServiceImpl implements ProfileProvisioningService {

    private static final String OWNER_ROLE = "ADMIN";

    private final CandidateProfileRepository candidates;
    private final RecruiterProfileRepository recruiters;
    private final CompanyRepository companies;
    private final IdentityServiceClient identity;

    /**
     * Ứng viên: tạo hồ sơ. Người tự đăng ký công ty (có vai trò ADMIN, chưa thuộc công ty nào): tạo công ty riêng rồi
     * báo identity-service. Người vào bằng lời mời hoặc đã bị gỡ không được tạo công ty.
     */
    @Override
    @Transactional
    public Integer ensureProfile(UserPrincipal user) {
        if (user.getAccountType() == AccountType.CANDIDATE) {
            candidates.insertIfAbsent(user.getId());
            return null;
        }
        if (user.getAccountType() != AccountType.COMPANY || user.getCompanyId() != null) return user.getCompanyId();

        RecruiterProfile profile = recruiters.findFirstByUserIdOrderByCreatedAtAsc(user.getId()).orElse(null);
        if (profile == null) {
            if (!user.getRoles().contains(OWNER_ROLE)) return null;
            CompanyRegistration info = identity.companyRegistration(user.getId());
            Company company = create(info.companyName(), user);
            // Request khác vừa tạo xong (câu lệnh chèn chờ nó commit): lấy công ty đã gắn.
            if (company == null) return identity.getUser(user.getId()).companyId();
            fill(company, info);
            recruiters.insertIfAbsent(user.getId(), company.getId());
            profile = recruiters.findFirstByUserIdOrderByCreatedAtAsc(user.getId()).orElseThrow();
        }
        return profile.isLinked() ? identity.getUser(user.getId()).companyId() : link(profile);
    }

    /** Công ty mới ở trạng thái DRAFT; tên đã có người khác lấy trước thì thêm số tài khoản. */
    private Company create(String registeredName, UserPrincipal user) {
        String fallback = (registeredName == null ? user.getFullName() : registeredName) + " #" + user.getId();
        if (registeredName != null && companies.insertIfAbsent(registeredName) > 0) return companies.findByNameIgnoreCase(registeredName).orElseThrow();
        if (registeredName != null && identity.getUser(user.getId()).companyId() != null) return null;
        return companies.insertIfAbsent(fallback) > 0 ? companies.findByNameIgnoreCase(fallback).orElseThrow() : null;
    }

    private static void fill(Company company, CompanyRegistration info) {
        if (info.companyName() == null) return;
        company.setDisplayName(company.getName());
        company.setBusinessModel(info.businessModel());
        company.setCompanySize(info.companySize());
        company.setIndustry(info.industry());
        company.setWebsite(info.website());
        company.setDescription(info.description());
        company.setContactEmail(info.contactEmail());
        company.setContactPhone(info.contactPhone());
    }

    /** Dữ liệu trước specs/012: chép công ty của người dùng sang identity-service khi khởi động. */
    @Override
    @Transactional
    public void linkExisting(Integer userId) {
        recruiters.findFirstByUserIdOrderByCreatedAtAsc(userId).filter(p -> !p.isLinked()).ifPresent(this::link);
    }

    /** Mỗi dòng chỉ báo một lần: nếu báo lại, người đã bị gỡ khỏi công ty sẽ tự vào lại. */
    private Integer link(RecruiterProfile profile) {
        CompanyLink result = identity.linkCompany(profile.getUserId(), new CompanyLink(profile.getCompany().getId()));
        profile.setLinked(true);
        return result.companyId();
    }
}
