package recruit.demo.cvimport;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.SimpleTransactionStatus;
import recruit.demo.client.CvMatchApi;
import recruit.demo.entity.Company;
import recruit.demo.entity.Job;
import recruit.demo.entity.MatchJdLink;
import recruit.demo.enums.NotificationType;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.JobRepository;
import recruit.demo.repository.MatchJdLinkRepository;
import recruit.demo.service.cvmatch.CvMatchMatching;
import tools.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.IntStream;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static recruit.demo.messaging.NotificationConstants.RK_CV_IMPORT_MATCHED;

class CvImportMatchWorkerTest {
    private final CvImportItemRepository items = mock(CvImportItemRepository.class);
    private final CvImportRunRepository runs = mock(CvImportRunRepository.class);
    private final CvImportMatchRepository matches = mock(CvImportMatchRepository.class);
    private final JobRepository jobs = mock(JobRepository.class);
    private final MatchJdLinkRepository jdLinks = mock(MatchJdLinkRepository.class);
    private final CvMatchMatching matching = mock(CvMatchMatching.class);
    private final CvMatchApi api = mock(CvMatchApi.class);
    private final OutboxWriter writer = mock(OutboxWriter.class);
    private final PlatformTransactionManager manager = mock(PlatformTransactionManager.class);
    private final CvImportProperties properties = new CvImportProperties();
    private final ObjectMapper mapper = new ObjectMapper();
    private final CvImportRun run = CvImportRun.builder().id(22).createdBy(8).totalJobs(1).status(CvImportRunStatus.RUNNING)
            .batch(CvImportBatch.builder().id(10).name("Đợt A").createdBy(9).companyId(1).build()).build();
    private CvImportMatchWorker worker;
    private boolean inTransaction;

    @BeforeEach void setup() {
        when(manager.getTransaction(any())).thenAnswer(inv -> {
            assertFalse(inTransaction);
            inTransaction = true;
            return new SimpleTransactionStatus();
        });
        doAnswer(inv -> { inTransaction = false; return null; }).when(manager).commit(any());
        doAnswer(inv -> { inTransaction = false; return null; }).when(manager).rollback(any());
        when(runs.findById(22)).thenReturn(Optional.of(run));
    }

    @AfterEach void close() { if (worker != null) worker.shutdown(); }

    @Test void onlySnapshotIsSyncedAndPayloadContainsNoRealContactDetails() {
        String email = "candidate@example.com";
        String phone = "0912345678";
        String address = "15 Đường thử";
        CvImportItem cv = CvImportItem.builder().id(7).status(CvImportItemStatus.READY).matchedRun(run).email(email).phone(phone)
                .profileJson(Map.of("personal_info", Map.of("email", email, "phone", phone, "address", address),
                        "location", address, "objective", "Java developer " + email + " / 0912 345 678")).build();
        CvImportItem late = CvImportItem.builder().id(8).status(CvImportItemStatus.READY).build();
        List<CvImportItem> batchItems = List.of(cv, late);
        when(items.findByMatchedRunIdOrderByIdAsc(22)).thenAnswer(inv -> batchItems.stream().filter(i -> i.getMatchedRun() == run).toList());
        when(items.findById(7)).thenReturn(Optional.of(cv));
        when(api.postCv(anyMap())).thenAnswer(inv -> {
            assertFalse(inTransaction);
            Map<String, Object> payload = inv.getArgument(0);
            Map<?, ?> info = (Map<?, ?>) payload.get("personal_info");
            assertEquals("import-7@cv-import.local", info.get("email"));
            assertTrue(info.containsKey("phone"));
            assertNull(info.get("phone"));
            assertNull(info.get("address"));
            assertNull(payload.get("location"));
            String json = mapper.writeValueAsString(payload);
            for (String secret : List.of(email, phone, "0912 345 678", address)) assertFalse(json.contains(secret));
            assertTrue(json.contains("Java developer"));
            return response(200, Map.of("status", "duplicate", "cv_id", "cv-7"));
        });
        readyJob(1);
        List<List<String>> chunks = matchResponses("jd-1");

        worker().process(22, List.of(1));

        assertEquals(List.of(List.of("cv-7")), chunks);
        assertEquals(CvImportSyncStatus.SYNCED, cv.getSyncStatus());
        assertEquals("cv-7", cv.getCvmatchCvId());
        assertEquals(email, ((Map<?, ?>) cv.getProfileJson().get("personal_info")).get("email"));
        assertEquals(CvImportSyncStatus.PENDING, late.getSyncStatus());
        verify(api, times(1)).postCv(anyMap());
    }

    @Test void chunks25UpsertScoresAndOnlyDeleteOldResultsAtFinish() {
        var cvs = IntStream.rangeClosed(1, 26).mapToObj(this::syncedCv).toList();
        when(items.findByMatchedRunIdOrderByIdAsc(22)).thenReturn(cvs);
        readyJob(1);
        List<List<String>> chunks = matchResponses("jd-1");
        CvImportMatch old = CvImportMatch.builder().id(80).item(cvs.get(0)).explanationJson(Map.of("text", "old")).build();
        when(matches.findByJobIdAndItemBatchId(1, 10)).thenReturn(List.of(old));

        worker().process(22, List.of(1));

        assertEquals(List.of(25, 1), chunks.stream().map(List::size).toList());
        assertEquals(List.of("cv-26"), chunks.get(1));
        var order = inOrder(api, matches, writer);
        order.verify(api, times(2)).matchJd(eq("jd-1"), anyMap());
        order.verify(matches).saveAll(argThat(rows -> {
            assertEquals(26, ((Collection<?>) rows).size());
            assertSame(old, rows.iterator().next());
            return true;
        }));
        order.verify(matches).deletePreviousRuns(10, 22);
        order.verify(writer).add(eq(RK_CV_IMPORT_MATCHED), argThat(this::assertNotification));
        assertEquals(CvImportRunStatus.DONE, run.getStatus());
        assertEquals(1, run.getDoneJobs());
        assertNotNull(run.getFinishedAt());
        assertEquals(new BigDecimal("92"), old.getScore());
        assertEquals("high", old.getBand());
        assertTrue(old.isCapApplied());
        assertEquals(List.of("Java"), old.getMet());
        assertEquals(List.of("Spring"), old.getPartial());
        assertEquals(List.of("Linux"), old.getMissing());
        assertEquals("hash-1", old.getJdHash());
        assertEquals("remote-1", old.getCvmatchRunId());
        assertSame(run, old.getRun());
        assertNull(old.getExplanationJson());
        verify(api, never()).postCv(anyMap());
    }

    @Test void skippedCvAndJobErrorsDoNotBlockAnotherJob() {
        run.setTotalJobs(3);
        CvImportItem unSynced = CvImportItem.builder().id(2).build();
        List<CvImportItem> snapshot = List.of(syncedCv(1), unSynced);
        when(items.findByMatchedRunIdOrderByIdAsc(22)).thenReturn(snapshot);
        when(items.findById(2)).thenReturn(Optional.of(unSynced));
        when(api.postCv(anyMap())).thenThrow(new CvMatchApi.CvMatchUnavailableException("private@example.com", null));
        readyJob(1);
        Job incomplete = readyJob(2);
        when(matching.requireJd(incomplete)).thenThrow(new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "missing description"));
        readyJob(3);
        when(api.matchJd(eq("jd-1"), anyMap())).thenReturn(response(503, Map.of("detail", "private@example.com")));
        List<List<String>> chunks = matchResponses("jd-3");

        worker().process(22, List.of(1, 2, 3));

        assertEquals(CvImportRunStatus.PARTIAL, run.getStatus());
        assertEquals(3, run.getDoneJobs());
        assertEquals(1, run.getSkippedItems());
        assertEquals(CvImportSyncStatus.FAILED, unSynced.getSyncStatus());
        assertEquals(List.of(List.of("cv-1")), chunks);
        verify(api, never()).matchJd(eq("jd-2"), anyMap());
        verify(matches, times(1)).saveAll(anyList());
        verify(matches).deletePreviousRuns(10, 22);
    }

    @Test void noSuccessfulJobMeansFailedAndCustomChunkSizeIsUsed() {
        properties.getMatch().setChunkSize(1);
        List<CvImportItem> snapshot = List.of(syncedCv(1), syncedCv(2));
        when(items.findByMatchedRunIdOrderByIdAsc(22)).thenReturn(snapshot);
        readyJob(1);
        List<List<String>> chunks = matchResponses("jd-1");
        doThrow(new CvMatchApi.CvMatchUnavailableException("private@example.com", null)).when(api)
                .matchJd("jd-1", Map.of("N", 1, "include_cv_ids", List.of("cv-2")));

        worker().process(22, List.of(1));

        assertEquals(List.of(List.of("cv-1")), chunks);
        assertEquals(CvImportRunStatus.FAILED, run.getStatus());
        verify(matches, never()).saveAll(anyList());
        verify(matches).deletePreviousRuns(10, 22);
    }

    @Test void recoversRunningRunsAtStartup() {
        worker().recoverInterruptedRuns();
        verify(runs).failRunning(any(LocalDateTime.class));
        verifyNoInteractions(api, matches);
    }

    private boolean assertNotification(NotificationEvent event) {
        assertEquals(NotificationType.CV_IMPORT_MATCHED, event.getType());
        assertEquals(List.of(8), event.getRecipientUserIds());
        assertEquals("Đã ghép xong CV nhập", event.getTitle());
        assertEquals("Đợt A: 26 CV × 1 tin", event.getBody());
        assertEquals("/recruiter/cv-imports/10", event.getLink());
        assertEquals(Map.of("batchId", 10), event.getData());
        return true;
    }

    private CvImportMatchWorker worker() {
        @SuppressWarnings("unchecked")
        ObjectProvider<OutboxWriter> outbox = mock(ObjectProvider.class);
        when(outbox.getIfAvailable()).thenReturn(writer);
        doAnswer(inv -> { assertTrue(inTransaction); return null; }).when(writer).add(anyString(), any());
        doAnswer(inv -> { assertTrue(inTransaction); return inv.getArgument(0); }).when(matches).saveAll(anyList());
        when(matches.deletePreviousRuns(10, 22)).thenAnswer(inv -> {
            assertTrue(inTransaction);
            assertEquals(CvImportRunStatus.RUNNING, run.getStatus());
            assertEquals(run.getTotalJobs(), run.getDoneJobs());
            return 0;
        });
        return worker = new CvImportMatchWorker(items, runs, matches, jobs, jdLinks, matching, api, outbox, properties, manager);
    }

    private CvImportItem syncedCv(int id) {
        CvImportItem item = CvImportItem.builder().id(id).syncStatus(CvImportSyncStatus.SYNCED).cvmatchCvId("cv-" + id).build();
        when(items.getReferenceById(id)).thenReturn(item);
        return item;
    }

    private Job readyJob(int id) {
        Job job = new Job();
        job.setId(id);
        Company company = new Company();
        company.setId(1);
        job.setCompany(company);
        when(jobs.findById(id)).thenReturn(Optional.of(job));
        when(jobs.getReferenceById(id)).thenReturn(job);
        when(matching.requireJd(job)).thenAnswer(inv -> { assertFalse(inTransaction); return "jd-" + id; });
        when(jdLinks.findById(id)).thenReturn(Optional.of(MatchJdLink.builder().contentHash("hash-" + id).build()));
        return job;
    }

    private List<List<String>> matchResponses(String jdId) {
        List<List<String>> chunks = new ArrayList<>();
        doAnswer(inv -> {
            assertFalse(inTransaction);
            Map<String, Object> body = inv.getArgument(1);
            @SuppressWarnings("unchecked")
            List<String> ids = (List<String>) body.get("include_cv_ids");
            assertEquals(ids.size(), body.get("N"));
            chunks.add(ids);
            var rows = ids.stream().map(id -> Map.of("cv_id", id, "score", 92, "band", "high", "cap_applied", true,
                    "skills", Map.of("met", List.of("Java"), "partial", List.of("Spring"), "missing", List.of("Linux")))).toList();
            return response(200, Map.of("run_id", "remote-" + chunks.size(), "items", rows));
        }).when(api).matchJd(eq(jdId), anyMap());
        return chunks;
    }

    private CvMatchApi.Response response(int status, Map<String, Object> body) {
        return new CvMatchApi.Response(status, mapper.valueToTree(body));
    }
}
