package recruit.demo.service.impl;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.entity.CandidateProfile;
import recruit.demo.entity.CvData;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.CandidateProfileRepository;
import recruit.demo.repository.CvDataRepository;
import recruit.demo.repository.JobRepository;
import recruit.demo.repository.MatchingResultRepository;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.CvService;
import recruit.demo.service.cvmatch.CvMatchMatching;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class MatchingServiceImplTest {

    private final CandidateProfileRepository candidates = mock(CandidateProfileRepository.class);
    private final CvDataRepository cvData = mock(CvDataRepository.class);
    private final CvMatchMatching cvmatch = mock(CvMatchMatching.class);
    private final MatchingServiceImpl service = new MatchingServiceImpl(
            mock(MatchingResultRepository.class), mock(JobRepository.class), candidates, cvData, cvmatch);

    private CandidateProfile login() {
        var p = new UserPrincipal(70, "c@x.test", "", "C", AccountType.CANDIDATE, UserStatus.ACTIVE);
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
        CandidateProfile candidate = CandidateProfile.builder().id(7).userId(70).build();
        when(candidates.findByUserId(70)).thenReturn(Optional.of(candidate));
        return candidate;
    }

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    /** CV tạo từ mẫu: COMPLETED nhưng không có file_name. */
    @Test
    void templateCvWithoutFileCanBeMatched() {
        CandidateProfile candidate = login();
        when(cvData.findByCandidateIdAndFieldOrderByIdAsc(7, CvService.PARSING_STATUS))
                .thenReturn(List.of(CvData.builder().value("COMPLETED").build()));
        service.refreshMine();
        verify(cvmatch).refreshForCandidate(candidate);
    }

    @Test
    void unfinishedCvIsRejected() {
        login();
        assertEquals(HttpStatus.BAD_REQUEST, assertThrows(ApiException.class, service::refreshMine).getStatus());
        verify(cvmatch, never()).refreshForCandidate(any());
    }
}
