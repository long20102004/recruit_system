package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import recruit.demo.repository.CompanyRepository;
import recruit.demo.security.SecurityUtils;

import java.util.List;

@RestController
@RequestMapping("/api/recruiter/companies")
@RequiredArgsConstructor
public class RecruiterCompanyMembershipController {
    private final CompanyRepository companies;

    public record Membership(Integer id, String name) {}

    /** Công ty của mình. Rời công ty: POST /api/company/leave ở identity-service. */
    @GetMapping
    @PreAuthorize("isAuthenticated()")
    @Transactional(readOnly = true)
    public List<Membership> mine() {
        Integer companyId = SecurityUtils.currentUser().getCompanyId();
        return companyId == null ? List.of() : companies.findById(companyId)
            .map(c -> List.of(new Membership(c.getId(), c.getName()))).orElse(List.of());
    }
}
