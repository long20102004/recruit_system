package recruit.demo.service.impl;

import recruit.demo.dto.ServiceDtos.CompanyRegistration;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import recruit.demo.client.IdentityServiceClient;
import recruit.demo.dto.ServiceDtos.CompanyLink;
import recruit.demo.dto.ServiceDtos.UserSnapshot;
import recruit.demo.entity.Company;
import recruit.demo.entity.RecruiterProfile;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.repository.CandidateProfileRepository;
import recruit.demo.repository.CompanyRepository;
import recruit.demo.repository.RecruiterProfileRepository;
import recruit.demo.security.UserPrincipal;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

/** specs/012: chỉ người tự đăng ký công ty mới được tạo công ty riêng. */
class ProfileProvisioningServiceImplTest {

    private final RecruiterProfileRepository recruiters = mock(RecruiterProfileRepository.class);
    private final CompanyRepository companies = mock(CompanyRepository.class);
    private final IdentityServiceClient identity = mock(IdentityServiceClient.class);
    private final ProfileProvisioningServiceImpl service =
            new ProfileProvisioningServiceImpl(mock(CandidateProfileRepository.class), recruiters, companies, identity);
    private final Company company = Company.builder().id(3).name("U #7").build();

    @BeforeEach
    void setUp() {
        when(recruiters.findFirstByUserIdOrderByCreatedAtAsc(7)).thenReturn(Optional.empty());
        when(identity.getUser(7)).thenReturn(new UserSnapshot(7, "U", "u@x.test", null, AccountType.COMPANY, UserStatus.ACTIVE));
    }

    private static UserPrincipal user(Integer companyId, List<String> roles) {
        return new UserPrincipal(7, "u@x.test", "", "U", AccountType.COMPANY, UserStatus.ACTIVE, null, List.of(), companyId, roles);
    }

    @Test
    void ownerGetsNewCompanyLinkedToIdentity() {
        RecruiterProfile row = RecruiterProfile.builder().userId(7).company(company).build();
        when(recruiters.findFirstByUserIdOrderByCreatedAtAsc(7)).thenReturn(Optional.empty(), Optional.of(row));
        when(identity.companyRegistration(7)).thenReturn(new CompanyRegistration(null, null, null, null, null, null, null, null));
        when(companies.insertIfAbsent("U #7")).thenReturn(1);
        when(companies.findByNameIgnoreCase("U #7")).thenReturn(Optional.of(company));
        when(identity.linkCompany(7, new CompanyLink(3))).thenReturn(new CompanyLink(3));
        assertEquals(3, service.ensureProfile(user(null, List.of("ADMIN"))));
        assertTrue(row.isLinked());
    }

    @Test
    void ownerCompanyUsesRegisteredInfo() {
        RecruiterProfile row = RecruiterProfile.builder().userId(7).company(company).build();
        when(recruiters.findFirstByUserIdOrderByCreatedAtAsc(7)).thenReturn(Optional.empty(), Optional.of(row));
        when(identity.companyRegistration(7)).thenReturn(
                new CompanyRegistration("Công ty X", "AGENCY", "50 – 100", null, "https://x.test", "Mô tả", "u@x.test", "0901"));
        when(companies.insertIfAbsent("Công ty X")).thenReturn(1);
        when(companies.findByNameIgnoreCase("Công ty X")).thenReturn(Optional.of(company));
        when(identity.linkCompany(7, new CompanyLink(3))).thenReturn(new CompanyLink(3));
        assertEquals(3, service.ensureProfile(user(null, List.of("ADMIN"))));
        assertEquals("AGENCY", company.getBusinessModel());
        assertEquals("0901", company.getContactPhone());
    }

    /** Tên bị người khác lấy giữa lúc đăng ký và xác thực email. */
    @Test
    void takenNameFallsBackToSuffix() {
        RecruiterProfile row = RecruiterProfile.builder().userId(7).company(company).build();
        when(recruiters.findFirstByUserIdOrderByCreatedAtAsc(7)).thenReturn(Optional.empty(), Optional.of(row));
        when(identity.companyRegistration(7)).thenReturn(new CompanyRegistration("Công ty X", "IN_HOUSE", null, null, null, null, null, null));
        when(companies.insertIfAbsent("Công ty X")).thenReturn(0);
        when(companies.insertIfAbsent("Công ty X #7")).thenReturn(1);
        when(companies.findByNameIgnoreCase("Công ty X #7")).thenReturn(Optional.of(company));
        when(identity.linkCompany(7, new CompanyLink(3))).thenReturn(new CompanyLink(3));
        assertEquals(3, service.ensureProfile(user(null, List.of("ADMIN"))));
    }

    @Test
    void memberWithCompanyTouchesNothing() {
        assertEquals(5, service.ensureProfile(user(5, List.of("HR"))));
        verifyNoInteractions(companies, identity);
    }

    @Test
    void removedMemberGetsNoCompany() {
        assertNull(service.ensureProfile(user(null, List.of())));
        verify(companies, never()).insertIfAbsent(any());
    }

    @Test
    void removedOwnerIsNotLinkedAgain() {
        when(recruiters.findFirstByUserIdOrderByCreatedAtAsc(7))
                .thenReturn(Optional.of(RecruiterProfile.builder().userId(7).company(company).linked(true).build()));
        assertNull(service.ensureProfile(user(null, List.of())));
        service.linkExisting(7);
        verify(identity, never()).linkCompany(any(), any());
    }
}
