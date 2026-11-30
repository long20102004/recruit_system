package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import recruit.demo.client.IdentityServiceClient;
import recruit.demo.dto.ServiceDtos.CompanyMember;
import recruit.demo.entity.Company;
import recruit.demo.entity.Job;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.CompanyRepository;
import recruit.demo.security.SecurityUtils;

import java.util.List;

/** Công ty của người gọi và thành viên của nó; nguồn gốc là users.company_id ở identity-service (specs/012). */
@Component
@RequiredArgsConstructor
public class CompanyScope {

    private final CompanyRepository companies;
    private final IdentityServiceClient identity;

    public Company require() {
        Integer companyId = SecurityUtils.currentUser().getCompanyId();
        if (companyId == null) throw new ApiException(HttpStatus.FORBIDDEN, "Bạn chưa thuộc công ty nào");
        return companies.findById(companyId)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy công ty"));
    }

    public List<Integer> memberIds(Integer companyId) {
        return identity.companyMembers(companyId).stream().map(CompanyMember::userId).toList();
    }

    /** Người tạo tin; đã rời công ty thì báo cho các ADMIN của công ty. */
    public List<Integer> creatorOrAdmins(Job job) {
        List<CompanyMember> members = identity.companyMembers(job.getCompany().getId());
        if (members.stream().anyMatch(m -> m.userId().equals(job.getCreatedById()))) return List.of(job.getCreatedById());
        return members.stream().filter(CompanyMember::admin).map(CompanyMember::userId).toList();
    }
}
