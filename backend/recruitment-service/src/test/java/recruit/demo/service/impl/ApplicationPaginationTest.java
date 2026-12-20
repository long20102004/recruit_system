package recruit.demo.service.impl;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.entity.CandidateProfile;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.ApplicationStatus;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.CandidateProfileRepository;
import recruit.demo.repository.JobApplicationRepository;
import recruit.demo.security.UserPrincipal;

import java.util.Arrays;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class ApplicationPaginationTest {
    private final JobApplicationRepository applications = mock(JobApplicationRepository.class);
    private final CandidateProfileRepository candidates = mock(CandidateProfileRepository.class);
    private final ApplicationServiceImpl service = new ApplicationServiceImpl(null, null, applications, null,
            candidates, null, null, null, null, null, null, null, null, null, null, null);

    @BeforeEach
    void setUp() {
        var principal = new UserPrincipal(70, "u@x.test", "", "User", AccountType.CANDIDATE, UserStatus.ACTIVE);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities()));
        when(candidates.findByUserId(70)).thenReturn(Optional.of(CandidateProfile.builder().id(7).userId(70).build()));
    }

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void filtersMultipleStatusesAndSortsOldFirst() {
        var pageable = PageRequest.of(0, 10);
        var statuses = List.of(ApplicationStatus.SUBMITTED, ApplicationStatus.INTERVIEW);
        when(applications.searchMine(7, statuses, true, pageable)).thenReturn(Page.empty(pageable));
        service.myApplications(" submitted,INTERVIEW ", "old", pageable);
        verify(applications).searchMine(7, statuses, true, pageable);
        when(applications.searchMine(7, Arrays.asList(ApplicationStatus.values()), false, pageable))
                .thenReturn(Page.empty(pageable));
        service.myApplications("ALL", null, pageable);
        assertThrows(ApiException.class, () -> service.myApplications("bad", null, pageable));
        assertThrows(ApiException.class, () -> service.myApplications(null, "bad", pageable));
    }

    @Test
    void countsAllStatusesForCurrentCandidate() {
        when(applications.countMine(7)).thenReturn(List.of(
                new Object[]{ApplicationStatus.SUBMITTED, 2L}, new Object[]{ApplicationStatus.HIRED, 1L}));
        var counts = service.myApplicationCounts();
        assertEquals(3L, counts.get("ALL"));
        assertEquals(2L, counts.get("SUBMITTED"));
        assertEquals(1L, counts.get("HIRED"));
        assertEquals(0L, counts.get("WITHDRAWN"));
    }
}
