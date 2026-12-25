package recruit.demo.cvimport;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import recruit.demo.client.CvMatchApi;
import recruit.demo.cvimport.dto.CvImportDtos.JobSummaryDto;
import recruit.demo.entity.Company;
import recruit.demo.entity.Job;
import recruit.demo.entity.MatchJdLink;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.MatchJdLinkRepository;
import recruit.demo.service.impl.CompanyScope;
import tools.jackson.databind.ObjectMapper;

class CvImportResultServiceTest {
    CompanyScope scope = mock(CompanyScope.class);
    CvImportBatchRepository batches = mock(CvImportBatchRepository.class);
    CvImportMatchRepository matches = mock(CvImportMatchRepository.class);
    MatchJdLinkRepository links = mock(MatchJdLinkRepository.class);
    CvMatchApi api = mock(CvMatchApi.class);
    ObjectMapper mapper = new ObjectMapper();
    CvImportResultService service = new CvImportResultService(scope, batches, matches, links, api, mapper);
    CvImportMatch match;

    @BeforeEach void setup() {
        when(scope.require()).thenReturn(Company.builder().id(1).build());
        var item = CvImportItem.builder().id(2).fileName("cv.pdf").cvmatchCvId("cv-2").build();
        match = CvImportMatch.builder().id(3).item(item).job(Job.builder().id(4).title("Dev").build())
                .score(new BigDecimal("83.00")).band("high").jdHash("old").cvmatchRunId("run").build();
    }

    @Test void resultsPassFiltersAndMarkStale() {
        var pageable = PageRequest.of(0, 10);
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(CvImportBatch.builder().id(10).build()));
        when(matches.findResults(eq(1), eq(10), eq(4), eq(2), eq(true), eq(List.of("high", "mid")), any(), eq(pageable)))
                .thenReturn(new PageImpl<>(List.of(match), pageable, 1));
        when(links.findAllById(any())).thenReturn(List.of(MatchJdLink.builder().jobId(4).contentHash("new").build()));
        var result = service.matches(10, 4, 2, List.of("high", "mid"), pageable).getContent().get(0);
        assertTrue(result.stale());
        assertEquals(83, result.score());
        assertEquals(List.of(), result.met());
        when(links.findAllById(any())).thenReturn(List.of(MatchJdLink.builder().jobId(4).contentHash("old").build()), List.of());
        assertFalse(service.matches(10, 4, 2, List.of("high", "mid"), pageable).getContent().get(0).stale());
        assertTrue(service.matches(10, 4, 2, List.of("high", "mid"), pageable).getContent().get(0).stale());
    }

    @Test void summaryChecksCompanyAndReturnsAggregatesWithoutAdditionalLookups() {
        var summaries = List.of(new JobSummaryDto(4, "Dev", 2L, 1L, 3L, 6L, true),
                new JobSummaryDto(5, "QA", 1L, 0L, 0L, 1L, false));
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(CvImportBatch.builder().id(10).build()));
        when(matches.summarizeResults(eq(1), eq(10), any())).thenReturn(summaries);
        assertEquals(summaries, service.matchSummary(10));
        verify(matches).summarizeResults(eq(1), eq(10), any());
        verifyNoInteractions(links);
    }

    @Test void summaryRejectsInaccessibleBatch() {
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.matchSummary(10)).getStatus());
        verifyNoInteractions(matches, links);
    }

    @Test void explanationIsRefreshedAndFallsBackToTheStoredCopy() {
        when(matches.findByIdAndItemCompanyIdAndItemStatusNot(3, 1, CvImportItemStatus.DELETING)).thenReturn(Optional.of(match));
        when(api.explainForHr("run", "cv-2")).thenReturn(new CvMatchApi.Response(200,
                mapper.readTree("{\"score\":83,\"band\":\"high\",\"band_label\":\"Cao\",\"cap_applied\":false,\"text\":\"ok\"}")));
        var result = service.explanation(3);
        assertEquals(3, result.matchId());
        assertEquals("hr", result.audience());
        assertEquals(83, result.score());
        assertEquals("Cao", result.bandLabel());
        assertEquals(result, service.explanation(3));
        verify(api, times(2)).explainForHr("run", "cv-2");           // hoi lai de thay ban moi
        when(api.explainForHr("run", "cv-2")).thenReturn(new CvMatchApi.Response(500, null));
        assertEquals(result, service.explanation(3));                // cvmatch loi: ban da luu
        verify(matches, times(1)).save(match);
    }

    @Test void inaccessibleOrDeletingMatchesReturn404() {
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.explanation(3)).getStatus());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class,
                () -> service.matches(10, null, null, null, PageRequest.of(0, 10))).getStatus());
        verifyNoInteractions(api);
    }

    @Test void missingCvmatchRunReturnsConflictWithoutCaching() {
        when(matches.findByIdAndItemCompanyIdAndItemStatusNot(3, 1, CvImportItemStatus.DELETING)).thenReturn(Optional.of(match));
        when(api.explainForHr("run", "cv-2")).thenReturn(new CvMatchApi.Response(404, null));
        var error = assertThrows(ApiException.class, () -> service.explanation(3));
        assertEquals(HttpStatus.CONFLICT, error.getStatus());
        assertEquals("Kết quả ghép đã cũ (dữ liệu AI đã dựng lại); hãy chạy lại ghép hồ sơ", error.getMessage());
        assertNull(match.getExplanationJson());
        verify(matches, never()).save(any());
    }

    @Test void cvmatchErrorsReturn503WithoutCaching() {
        when(matches.findByIdAndItemCompanyIdAndItemStatusNot(3, 1, CvImportItemStatus.DELETING)).thenReturn(Optional.of(match));
        when(api.explainForHr("run", "cv-2")).thenReturn(new CvMatchApi.Response(500, null));
        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, assertThrows(ApiException.class, () -> service.explanation(3)).getStatus());
        assertNull(match.getExplanationJson());
        verify(matches, never()).save(any());
    }
}
