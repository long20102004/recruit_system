package recruit.demo.service.cvmatch;

import recruit.demo.enums.JobStatus;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.SyncStatus;
import recruit.demo.enums.UserStatus;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import recruit.demo.client.IdentityClient;
import recruit.demo.cvimport.CvImportItemRepository;
import recruit.demo.dto.ServiceDtos;
import recruit.demo.entity.*;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.*;
import recruit.demo.service.WorkLocation;
import tools.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.*;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CvMatchMatchingTest {
    final ObjectMapper mapper = new ObjectMapper();
    CvMatchSyncTest.FakeApi api;
    CvMatchSync sync;
    MatchingResultRepository results;
    MatchCvLinkRepository cvLinks;
    MatchJdLinkRepository jdLinks;
    JobApplicationRepository applications;
    List<MatchingResult> store;
    CvMatchMatching matching;
    CvImportItemRepository importItems;
    Job java, closed;
    CandidateProfile cand, other;

    static final String HEALTH = "{\"status\":\"ok\",\"config_hash\":\"abcdef1234567\",\"versions\":"
            + "{\"ontology_version\":\"kb-2026-11-24\",\"rerank_config_version\":\"rr-1.0\"}}";

    @BeforeEach
    void setUp() {
        api = new CvMatchSyncTest.FakeApi();
        sync = mock(CvMatchSync.class);
        store = new ArrayList<>();
        results = mock(MatchingResultRepository.class);
        when(results.save(any())).thenAnswer(i -> {
            MatchingResult m = i.getArgument(0);
            if (m.getId() == null) {
                m.setId(store.size() + 1);
                store.add(m);
            }
            return m;
        });
        doAnswer(i -> store.remove(i.<MatchingResult>getArgument(0))).when(results).delete(any());
        when(results.findFirstByJobIdAndCandidateIdAndEngineAndDirection(any(), any(), any(), any())).thenAnswer(i ->
                store.stream().filter(m -> m.getJob().getId().equals(i.getArgument(0))
                        && m.getCandidate().getId().equals(i.getArgument(1)) && m.getDirection().equals(i.getArgument(3)))
                        .findFirst());
        when(results.findByCandidateAndEngine(any(), any(), any())).thenAnswer(i -> store.stream()
                .filter(m -> m.getCandidate().getId().equals(i.getArgument(0)) && m.getDirection().equals(i.getArgument(2)))
                .toList());
        when(results.findByJobAndEngine(any(), any(), any())).thenAnswer(i -> store.stream()
                .filter(m -> m.getJob().getId().equals(i.getArgument(0)) && m.getDirection().equals(i.getArgument(2)))
                .toList());

        cand = CandidateProfile.builder().id(5).userId(50).build();
        other = CandidateProfile.builder().id(6).userId(60).build();
        cvLinks = mock(MatchCvLinkRepository.class);
        Map<Integer, MatchCvLink> cl = new HashMap<>(Map.of(
                5, MatchCvLink.builder().candidateId(5).cvId("cv-5").status(SyncStatus.SYNCED).build(),
                6, MatchCvLink.builder().candidateId(6).cvId("cv-6").status(SyncStatus.SYNCED).build()));
        when(cvLinks.findById(any())).thenAnswer(i -> Optional.ofNullable(cl.get(i.<Integer>getArgument(0))));
        when(cvLinks.findByCvId(any())).thenAnswer(i -> cl.values().stream()
                .filter(l -> l.getCvId().equals(i.getArgument(0))).findFirst());
        when(cvLinks.findByCandidateIdIn(any())).thenAnswer(i -> i.<Collection<Integer>>getArgument(0).stream()
                .map(cl::get).filter(Objects::nonNull).toList());

        var company = Company.builder().id(1).name("C").build();
        java = Job.builder().id(7).title("Java Dev").company(company).status(JobStatus.PUBLISHED).build();
        closed = Job.builder().id(8).title("Old").company(company).status(JobStatus.CLOSED).build();
        var jobs = mock(JobRepository.class);
        when(jobs.findById(7)).thenReturn(Optional.of(java));
        when(jobs.findById(8)).thenReturn(Optional.of(closed));
        jdLinks = mock(MatchJdLinkRepository.class);
        when(jdLinks.findById(7)).thenReturn(Optional.of(MatchJdLink.builder().jobId(7).jdId("job-7")
                .jdStatus("open").status(SyncStatus.SYNCED).build()));
        var candidates = mock(CandidateProfileRepository.class);
        when(candidates.findById(5)).thenReturn(Optional.of(cand));
        when(candidates.findById(6)).thenReturn(Optional.of(other));
        applications = mock(JobApplicationRepository.class);
        var identity = mock(IdentityClient.class);
        when(identity.get(anyInt())).thenAnswer(i -> new ServiceDtos.UserSnapshot(i.getArgument(0), "U" + i.getArgument(0),
                null, null, AccountType.CANDIDATE, UserStatus.ACTIVE));

        importItems = mock(CvImportItemRepository.class);
        matching = new CvMatchMatching(api, sync, mapper, results, cvLinks, jdLinks, jobs, candidates, applications,
                identity, importItems, 20, 50);
    }

    @Test
    void candidateRefreshMapsScoresSkipsClosedJobsAndDropsStaleRows() {
        api.reply(200, """
            {"run_id":"r1","items":[
              {"jd_id":"job-7","jd_version":1,"rank":1,"score":83,"band":"high","cap_applied":false,"flags":["x"],
               "blocked_by":["Tối thiểu 2 năm Java"],
               "features":{"required_skill_coverage":0.875,"responsibility_coverage":0.6,"relevant_experience":0.5,"relevant_experience_kb":0.8,"preferred_skill_coverage":null},
               "skills":{"met":["Java","Spring Boot"],"partial":["SQL"],"missing":["Docker"]}},
              {"jd_id":"job-8","jd_version":1,"rank":2,"score":40,"band":"low","cap_applied":true,"flags":[],
               "features":{},"skills":{"met":[],"partial":[],"missing":[]}},
              {"jd_id":"E2E-X","rank":3,"score":10,"band":"low","cap_applied":false,"flags":[],"features":{},"skills":{}}]}
            """);
        api.reply(200, HEALTH);
        var out = matching.refreshForCandidate(cand);
        assertEquals(1, out.size());
        var r = out.get(0);
        assertEquals(new BigDecimal("0.8300"), r.overallScore());
        assertEquals(new BigDecimal("0.8750"), r.skillOverlap());
        assertEquals(new BigDecimal("0.6000"), r.semanticSimilarity());
        assertEquals(List.of("Java", "Spring Boot"), r.matchedSkills());
        assertEquals(List.of("Docker"), r.missingSkills());
        assertEquals(List.of("SQL"), r.partialSkills());
        assertEquals(List.of("Tối thiểu 2 năm Java"), r.blockedBy());
        assertEquals("high", r.band());
        assertEquals("cvmatch-kb-2026-11-24/rr-1.0/abcdef12", r.modelVersion());
        assertEquals(1, r.rankPosition());
        MatchingResult row = store.get(0);
        assertEquals("cv_to_jd", row.getDirection());
        assertEquals("cv-5", row.getCvmatchCvId());
        assertEquals(new BigDecimal("0.5000"), row.getExperienceScore());
        assertEquals("{N=20}", api.lastBody.toString());

        // lan sau khong con job-7 -> dong cu bi xoa
        api.reply(200, "{\"run_id\":\"r2\",\"items\":[]}");
        assertEquals(List.of(), matching.refreshForCandidate(cand));
        assertTrue(store.isEmpty());
    }

    @Test
    void applicationMatchKeepsStoredSkillsWhenExplanationHasExpired() {
        var result = new MatchingResult();
        result.setRunId("old-run");
        result.setCvmatchCvId("cv-5");
        result.setDirection(CvMatchMatching.TO_CV);
        result.setOverallScore(new BigDecimal("0.83"));
        result.setMatchedSkills(List.of("Java"));
        result.setMissingSkills(List.of("Docker"));
        api.reply(404, "{}");

        var summary = matching.applicationMatch(result);

        assertEquals(new BigDecimal("0.83"), summary.score());
        assertEquals(List.of("Java"), summary.matchedSkills());
        assertEquals(List.of("Docker"), summary.missingSkills());
        assertNull(summary.explanation());
    }

    @Test
    void locationCatalogRoundTripsAndMatchesOnlyTheSelectedCity() {
        var all = List.of(WorkLocation.values());
        String stored = WorkLocation.encode(all);
        assertTrue(stored.length() <= 1024);
        assertEquals(all, WorkLocation.decode(stored));
        for (var option : WorkLocation.OPTIONS) {
            assertEquals(option.code(), WorkLocation.of(option.label(), null, null).name(), option.label());
        }
        assertEquals("Hải Phòng", WorkLocation.deriveCity("Quận Lê Chân, TP. Hai Phong"));
        assertEquals("Nha Trang", WorkLocation.deriveCity("TP Nha Trang, Khánh Hòa"));
        assertEquals("Thủ Đức", WorkLocation.deriveCity("TP. Thu Duc, TP.HCM"));
        assertEquals("Hoa Lư", WorkLocation.deriveCity("Hoa Lu, Ninh Binh"));
        assertEquals("Buôn Ma Thuột", WorkLocation.deriveCity("Buon Ma Thuot"));
        assertEquals("Đà Lạt", WorkLocation.deriveCity("Da Lat"));
        assertEquals("Huế", WorkLocation.deriveCity("Thừa Thiên Huế"));
        assertEquals("Vĩnh Long", WorkLocation.deriveCity("Vinh Long"));
        assertNull(WorkLocation.of(null, "12 đường Hải Phòng", null));
        java.setCity("TP. Biên Hòa");
        assertTrue(WorkLocation.accepts("CT,BH", java));
        assertFalse(WorkLocation.accepts("VT,HP", java));
    }

    @Test
    void locationSettingsUseJobCityBeforeAddressAndSeparateRemote() {
        assertNull(WorkLocation.encode(List.of()));
        assertThrows(tools.jackson.core.JacksonException.class, () -> mapper.readValue("0", WorkLocation.class));
        assertEquals(WorkLocation.HN, mapper.readValue("\"HN\"", WorkLocation.class));
        assertEquals("HN,REMOTE", WorkLocation.encode(List.of(WorkLocation.REMOTE, WorkLocation.HN, WorkLocation.HN)));
        assertEquals(WorkLocation.HCM, WorkLocation.of(null, "Quận 1, TP.HCM", "Hybrid"));
        assertEquals(WorkLocation.HN, WorkLocation.of("Hà Nội", "Đường Đà Nẵng", "Hybrid"));
        assertEquals(WorkLocation.REMOTE, WorkLocation.of("Hà Nội", null, "REMOTE"));
        assertTrue(WorkLocation.accepts(null, java));
        assertFalse(WorkLocation.accepts("HN", java));
    }

    @Test
    void selectedLocationsRestrictRankingAndEmptyScopeDropsPreviousSuggestions() {
        java.setWorkLocation("Cầu Giấy, Hà Nội");
        cand.setAddress("TP. Hồ Chí Minh");
        cand.setPreferredWorkLocations("HN,REMOTE");
        when(jdLinks.openLocations(SyncStatus.SYNCED, JobStatus.PUBLISHED)).thenReturn(List.of(
                new MatchJdLinkRepository.LocatedJob("job-7", null, java.getWorkLocation(), "Hybrid"),
                new MatchJdLinkRepository.LocatedJob("job-10", "TP. Hồ Chí Minh", null, "REMOTE"),
                new MatchJdLinkRepository.LocatedJob("job-11", "TP. Hồ Chí Minh", null, "Hybrid")));
        api.reply(200, """
                {"run_id":"r","items":[{"jd_id":"job-7","rank":1,"score":85,"band":"high"}]}
                """);
        api.reply(200, HEALTH);
        assertEquals(1, matching.refreshForCandidate(cand).size());
        assertEquals(List.of("job-7", "job-10"), api.lastBody.get("include_jd_ids"));
        cand.setPreferredWorkLocations("DN");
        assertTrue(matching.resultsForCandidate(cand).isEmpty());
        int calls = api.calls.size();
        assertTrue(matching.refreshForCandidate(cand).isEmpty());
        assertEquals(calls, api.calls.size());
        assertTrue(store.isEmpty());
    }

    @Test
    void poolCombinesLocationAndImportExclusionsAndChecksCachedResults() {
        java.setCity("Hà Nội");
        when(cvLinks.excludedByLocation(7, "HN")).thenReturn(List.of("cv-6"));
        when(importItems.findAllCvmatchCvIds()).thenReturn(List.of("external"));
        api.reply(200, """
                {"run_id":"r","items":[{"cv_id":"cv-5","rank":1,"score":75,"band":"high"}]}
                """);
        api.reply(200, HEALTH);
        assertEquals(1, matching.refreshForJob(java, true).size());
        assertEquals(List.of("external", "cv-6"), api.lastBody.get("exclude_cv_ids"));
        cand.setPreferredWorkLocations("DN");
        assertTrue(matching.resultsForJob(java).isEmpty());
        assertThrows(ApiException.class, () -> matching.runForRecruiter(java, cand));
        when(applications.applicantIds(7)).thenReturn(Set.of(cand.getId()));
        assertEquals(1, matching.resultsForJob(java).size());
    }

    @Test
    void recruiterRefreshUsesApplicantsOnly() {
        other.setPreferredWorkLocations("DN");
        java.setCity("Hà Nội");
        when(applications.applicantIds(7)).thenReturn(Set.of(other.getId()));
        api.reply(200, """
            {"run_id":"r9","items":[{"cv_id":"cv-6","rank":1,"score":70,"band":"mid","cap_applied":false,"flags":[],
              "features":{"required_skill_coverage":0.5,"responsibility_coverage":null,"relevant_experience":null,"relevant_experience_kb":0.75},"skills":{"met":["Java"],"partial":[],"missing":[]}}]}
            """);
        api.reply(200, HEALTH);
        var out = matching.refreshForJob(java, false);
        assertEquals(List.of("cv-6"), api.lastBody.get("include_cv_ids"));
        assertFalse(api.lastBody.containsKey("exclude_cv_ids"));
        verifyNoInteractions(importItems);
        assertEquals(6, out.get(0).candidateId());
        assertEquals("U60", out.get(0).candidateName());
        assertEquals("jd_to_cv", store.get(0).getDirection());
        assertEquals(new BigDecimal("0.7500"), store.get(0).getExperienceScore());
        assertNull(store.get(0).getSemanticScore());
    }

    @Test
    void poolExcludesImportedCvsOnlyWhenPresent() {
        when(importItems.findAllCvmatchCvIds()).thenReturn(List.of("import-1", "import-2"), List.of());
        api.reply(200, "{\"run_id\":\"r\",\"items\":[]}");
        api.reply(200, HEALTH);
        matching.refreshForJob(java, true);
        assertEquals(List.of("import-1", "import-2"), api.lastBody.get("exclude_cv_ids"));
        api.reply(200, "{\"run_id\":\"r\",\"items\":[]}");
        matching.refreshForJob(java, true);
        assertFalse(api.lastBody.containsKey("exclude_cv_ids"));
    }

    @Test
    void recruiterRefreshWithoutApplicantsDoesNotCall() {
        when(applications.applicantIds(7)).thenReturn(Set.of());
        assertEquals(List.of(), matching.refreshForJob(java, false));
        assertTrue(api.calls.isEmpty());
    }

    @Test
    void notSyncedCvTriesSyncThenReportsClearly() {
        CandidateProfile fresh = CandidateProfile.builder().id(9).userId(90).build();
        var ex = assertThrows(ApiException.class, () -> matching.refreshForCandidate(fresh));
        assertEquals(503, ex.getStatus().value());
        verify(sync).syncCandidate(9);

        when(cvLinks.findById(9)).thenReturn(Optional.of(MatchCvLink.builder().candidateId(9)
                .status(SyncStatus.INVALID).lastError("thieu extracted_profile").build()));
        var ex2 = assertThrows(ApiException.class, () -> matching.refreshForCandidate(fresh));
        assertEquals(422, ex2.getStatus().value());
    }

    @Test
    void cvmatchErrorsMapToClearStatuses() {
        api.reply(409, "{\"detail\":\"CV chua nap theo bo khoa hien tai\"}");
        assertEquals(409, assertThrows(ApiException.class, () -> matching.refreshForCandidate(cand)).getStatus().value());
        api.reply(500, "{\"detail\":\"boom\"}");
        assertEquals(502, assertThrows(ApiException.class, () -> matching.refreshForCandidate(cand)).getStatus().value());
    }

    @Test
    void explanationIsRefreshedAndCandidateNeverSeesScore() {
        api.reply(200, "{\"run_id\":\"r1\",\"items\":[{\"jd_id\":\"job-7\",\"rank\":1,\"score\":83,\"band\":\"high\","
                + "\"cap_applied\":false,\"flags\":[],\"features\":{},\"skills\":{}}]}");
        api.reply(200, HEALTH);
        matching.refreshForCandidate(cand);
        MatchingResult m = store.get(0);
        api.reply(200, "{\"mode\":\"template\",\"score\":83,\"band\":\"high\",\"band_label\":\"phù hợp cao\","
                + "\"cap_applied\":false,\"text\":\"Dong 1\\n• Dong 2\",\"sections\":{\"skills\":{}}}");
        var e = matching.explanation(m);
        assertEquals("candidate", e.audience());
        assertNull(e.score());
        assertEquals("phù hợp cao", e.bandLabel());
        assertEquals("explain cand", api.calls.get(api.calls.size() - 1));
        assertEquals(List.of("Dong 1", "Dong 2"), matching.toResponse(m).reasons());
        api.reply(200, "{\"text\":\"Dong moi\"}");                       // cvmatch da len mau moi
        assertEquals("Dong moi", matching.explanation(m).text());
        api.reply(500, "{\"detail\":\"boom\"}");                         // cvmatch loi: ban da luu
        assertEquals("Dong moi", matching.explanation(m).text());
    }

    @Test
    void staleRunGivesConflict() {
        MatchingResult m = MatchingResult.builder().id(1).job(java).candidate(cand).engine("cvmatch")
                .direction("jd_to_cv").runId("gone").cvmatchCvId("cv-5").overallScore(BigDecimal.ONE).build();
        api.reply(404, "{\"detail\":\"khong co run\"}");
        assertEquals(409, assertThrows(ApiException.class, () -> matching.explanation(m)).getStatus().value());
    }
}
