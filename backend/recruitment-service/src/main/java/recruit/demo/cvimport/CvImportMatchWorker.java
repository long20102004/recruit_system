package recruit.demo.cvimport;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import recruit.demo.client.CvMatchApi;
import recruit.demo.entity.Job;
import recruit.demo.entity.MatchJdLink;
import recruit.demo.enums.NotificationType;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.JobRepository;
import recruit.demo.repository.MatchJdLinkRepository;
import recruit.demo.service.cvmatch.CvMatchMatching;
import recruit.demo.service.cvmatch.CvMatchPayloads;
import tools.jackson.databind.JsonNode;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

import static recruit.demo.messaging.NotificationConstants.RK_CV_IMPORT_MATCHED;

@Component
public class CvImportMatchWorker {
    private static final Logger log = LoggerFactory.getLogger(CvImportMatchWorker.class);
    private static final Pattern EMAIL = Pattern.compile("[\\w.!#$%&'*+/=?^`{|}~-]+@[\\w-]+(?:\\.[\\w-]+)+");
    private static final Pattern PHONE = Pattern.compile("(?<![\\d.])\\+?\\d(?:[ .()\\p{Zs}-]*\\d){8,14}(?!\\d)");
    private static final Set<String> CONTACT_FIELDS = Set.of("email", "phone", "address", "location");

    private final CvImportItemRepository items;
    private final CvImportRunRepository runs;
    private final CvImportMatchRepository matches;
    private final JobRepository jobs;
    private final MatchJdLinkRepository jdLinks;
    private final CvMatchMatching matching;
    private final CvMatchApi api;
    private final ObjectProvider<OutboxWriter> outbox;
    private final int chunkSize;
    private final TransactionTemplate tx;
    private final ExecutorService executor = Executors.newSingleThreadExecutor(r -> new Thread(r, "cv-import-matching"));

    public CvImportMatchWorker(CvImportItemRepository items, CvImportRunRepository runs, CvImportMatchRepository matches,
                               JobRepository jobs, MatchJdLinkRepository jdLinks, CvMatchMatching matching,
                               CvMatchApi api, ObjectProvider<OutboxWriter> outbox, CvImportProperties properties,
                               PlatformTransactionManager transactionManager) {
        this.items = items;
        this.runs = runs;
        this.matches = matches;
        this.jobs = jobs;
        this.jdLinks = jdLinks;
        this.matching = matching;
        this.api = api;
        this.outbox = outbox;
        this.chunkSize = properties.getMatch().getChunkSize();
        if (chunkSize < 1 || chunkSize > 300) throw new IllegalArgumentException("CV import chunk-size must be 1–300");
        this.tx = new TransactionTemplate(transactionManager);
        this.tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    void enqueue(Integer runId, List<Integer> jobIds) {
        try {
            executor.execute(() -> process(runId, jobIds));
        } catch (RejectedExecutionException ex) {
            failRun(runId, "EXECUTOR_REJECTED");
        }
    }

    @EventListener(ApplicationReadyEvent.class)
    public void recoverInterruptedRuns() {
        tx.executeWithoutResult(s -> runs.failRunning(LocalDateTime.now()));
    }

    @PreDestroy
    public void shutdown() { executor.shutdown(); }

    void process(Integer runId, List<Integer> jobIds) {
        try {
            Snapshot snapshot = tx.execute(s -> runs.findById(runId)
                    .filter(run -> run.getStatus() == CvImportRunStatus.RUNNING)
                    .map(run -> new Snapshot(run.getBatch().getId(), run.getBatch().getCompanyId(),
                            items.findByMatchedRunIdOrderByIdAsc(runId))).orElse(null));
            if (snapshot == null) return;

            List<SyncedCv> synced = new ArrayList<>();
            for (CvImportItem item : snapshot.items()) {
                String cvId = syncCv(runId, item);
                if (cvId != null) synced.add(new SyncedCv(item.getId(), cvId));
            }

            int successfulJobs = 0;
            for (Integer jobId : jobIds) {
                JobResult result = synced.isEmpty() ? null : matchJob(runId, jobId, snapshot.companyId(), synced);
                tx.executeWithoutResult(s -> {
                    CvImportRun run = runs.findById(runId).orElseThrow();
                    if (result != null) saveMatches(run, snapshot.batchId(), jobId, result);
                    run.setDoneJobs(run.getDoneJobs() + 1);
                });
                if (result != null) successfulJobs++;
            }
            finish(runId, synced.size(), successfulJobs);
        } catch (RuntimeException ex) {
            failRun(runId, "WORKER_ERROR");
        }
    }

    private String syncCv(Integer runId, CvImportItem item) {
        if (item.getSyncStatus() == CvImportSyncStatus.SYNCED && item.getCvmatchCvId() != null) {
            return item.getCvmatchCvId();
        }
        String cvId = null;
        try {
            JsonNode body = checked(api.postCv(payload(item)));
            String status = body.path("status").asString("");
            if (!"ok".equals(status) && !"duplicate".equals(status)) throw new MatchFailure("INGEST_REJECTED");
            cvId = requiredText(body, "cv_id");
        } catch (CvMatchApi.CvMatchUnavailableException ex) {
            log.warn("CV import run={} item={} code=CVMATCH_UNAVAILABLE", runId, item.getId());
        } catch (MatchFailure ex) {
            log.warn("CV import run={} item={} code={}", runId, item.getId(), ex.getMessage());
        }
        String syncedId = cvId;
        tx.executeWithoutResult(s -> {
            CvImportItem current = items.findById(item.getId()).orElseThrow();
            current.setCvmatchCvId(syncedId);
            current.setSyncStatus(syncedId == null ? CvImportSyncStatus.FAILED : CvImportSyncStatus.SYNCED);
            if (syncedId == null) {
                CvImportRun run = runs.findById(runId).orElseThrow();
                run.setSkippedItems(run.getSkippedItems() + 1);
            }
        });
        return cvId;
    }

    private JobResult matchJob(Integer runId, Integer jobId, Integer companyId, List<SyncedCv> synced) {
        try {
            Job job = tx.execute(s -> jobs.findById(jobId)
                    .filter(j -> companyId.equals(j.getCompany().getId())).orElse(null));
            if (job == null) throw new MatchFailure("JOB_NOT_FOUND");
            String jdId = matching.requireJd(job);
            String jdHash = jdLinks.findById(jobId).map(MatchJdLink::getContentHash)
                    .orElseThrow(() -> new MatchFailure("JD_HASH_MISSING"));
            Map<Integer, ScoredCv> scores = new LinkedHashMap<>();
            for (int start = 0; start < synced.size(); start += chunkSize) {
                Map<String, Integer> chunk = new LinkedHashMap<>();
                synced.subList(start, Math.min(start + chunkSize, synced.size()))
                        .forEach(cv -> chunk.put(cv.cvId(), cv.itemId()));
                JsonNode body = checked(api.matchJd(jdId, Map.of("N", chunk.size(), "include_cv_ids", List.copyOf(chunk.keySet()))));
                String cvmatchRunId = requiredText(body, "run_id");
                if (!body.path("items").isArray()) throw new MatchFailure("INVALID_RESPONSE");
                for (JsonNode row : body.path("items")) {
                    Integer itemId = chunk.get(row.path("cv_id").asString(null));
                    if (itemId == null) continue;
                    JsonNode score = row.path("score");
                    if (!score.isNumber() || score.asDouble() < 0 || score.asDouble() > 100) {
                        throw new MatchFailure("INVALID_RESPONSE");
                    }
                    scores.put(itemId, new ScoredCv(score.decimalValue(), requiredText(row, "band"),
                            row.path("cap_applied").asBoolean(false), row.path("skills"), cvmatchRunId));
                }
            }
            if (scores.isEmpty()) throw new MatchFailure("NO_MATCH_RESULTS");
            return new JobResult(jdHash, scores);
        } catch (CvMatchApi.CvMatchUnavailableException ex) {
            log.warn("CV import run={} job={} code=CVMATCH_UNAVAILABLE", runId, jobId);
        } catch (ApiException ex) {
            log.warn("CV import run={} job={} code=JD_HTTP_{}", runId, jobId, ex.getStatus().value());
        } catch (MatchFailure ex) {
            log.warn("CV import run={} job={} code={}", runId, jobId, ex.getMessage());
        }
        return null;
    }

    private void saveMatches(CvImportRun run, Integer batchId, Integer jobId, JobResult result) {
        Map<Integer, CvImportMatch> existing = matches.findByJobIdAndItemBatchId(jobId, batchId).stream()
                .collect(Collectors.toMap(row -> row.getItem().getId(), row -> row));
        Job job = jobs.getReferenceById(jobId);
        List<CvImportMatch> updates = new ArrayList<>();
        result.scores().forEach((itemId, scored) -> {
            CvImportMatch row = existing.get(itemId);
            if (row == null) row = CvImportMatch.builder().item(items.getReferenceById(itemId)).job(job).build();
            row.setRun(run);
            row.setScore(scored.score());
            row.setBand(scored.band());
            row.setCapApplied(scored.capApplied());
            row.setMet(strings(scored.skills().path("met")));
            row.setPartial(strings(scored.skills().path("partial")));
            row.setMissing(strings(scored.skills().path("missing")));
            row.setJdHash(result.jdHash());
            row.setCvmatchRunId(scored.cvmatchRunId());
            row.setExplanationJson(null);
            updates.add(row);
        });
        matches.saveAll(updates);
    }

    private void finish(Integer runId, int syncedCount, int successfulJobs) {
        tx.executeWithoutResult(s -> {
            CvImportRun run = runs.findById(runId).orElseThrow();
            CvImportBatch batch = run.getBatch();
            matches.deletePreviousRuns(batch.getId(), runId);
            run.setStatus(successfulJobs == 0 ? CvImportRunStatus.FAILED
                    : successfulJobs < run.getTotalJobs() || run.getSkippedItems() > 0
                    ? CvImportRunStatus.PARTIAL : CvImportRunStatus.DONE);
            run.setFinishedAt(LocalDateTime.now());
            // NotificationOutbox is package-private in service.impl; use the same writer and event contract.
            OutboxWriter writer = outbox.getIfAvailable();
            if (writer != null) writer.add(RK_CV_IMPORT_MATCHED, NotificationEvent.builder()
                    .type(NotificationType.CV_IMPORT_MATCHED).recipientUserIds(List.of(run.getCreatedBy()))
                    .title("Đã ghép xong CV nhập").body(batch.getName() + ": " + syncedCount + " CV × " + run.getTotalJobs() + " tin")
                    .link("/recruiter/cv-imports/" + batch.getId()).data(Map.of("batchId", batch.getId())).build());
        });
    }

    private void failRun(Integer runId, String code) {
        log.error("CV import run={} code={}", runId, code);
        try {
            tx.executeWithoutResult(s -> runs.findById(runId).filter(run -> run.getStatus() == CvImportRunStatus.RUNNING)
                    .ifPresent(run -> {
                        run.setStatus(CvImportRunStatus.FAILED);
                        run.setFinishedAt(LocalDateTime.now());
                    }));
        } catch (RuntimeException ex) {
            log.error("CV import run={} code=FAIL_RUN_WRITE_ERROR", runId);
        }
    }

    static Map<String, Object> payload(CvImportItem item) {
        Map<String, Object> profile = scrubMap(item.getProfileJson() == null ? Map.of() : item.getProfileJson(), item.getPhone());
        Map<String, Object> payload = CvMatchPayloads.cvPayload(profile, Map.of(), "import-" + item.getId() + "@cv-import.local", null);
        @SuppressWarnings("unchecked")
        Map<String, Object> info = (Map<String, Object>) payload.get("personal_info");
        info.put("phone", null);
        info.put("address", null);
        payload.put("location", null);
        return payload;
    }

    private static Map<String, Object> scrubMap(Map<?, ?> source, String phone) {
        Map<String, Object> clean = new LinkedHashMap<>();
        source.forEach((key, value) -> {
            String name = (String) key;
            if (CONTACT_FIELDS.contains(name.toLowerCase(Locale.ROOT))) clean.put(name, null);
            else clean.put(name, scrub(value, phone));
        });
        return clean;
    }

    private static Object scrub(Object value, String phone) {
        if (value instanceof Map<?, ?> map) return scrubMap(map, phone);
        if (value instanceof List<?> list) return list.stream().map(v -> scrub(v, phone)).toList();
        if (value instanceof String text) {
            // Extraction can repeat contact details in free-text fields, not just personal_info.
            if (phone != null && !phone.isBlank()) text = text.replace(phone.trim(), "[redacted]");
            return PHONE.matcher(EMAIL.matcher(text).replaceAll("[redacted]")).replaceAll("[redacted]");
        }
        return value;
    }

    private static JsonNode checked(CvMatchApi.Response response) {
        if (!response.ok()) throw new MatchFailure("HTTP_" + response.status());
        if (response.body() == null) throw new MatchFailure("INVALID_RESPONSE");
        return response.body();
    }

    private static String requiredText(JsonNode node, String field) {
        String value = node.path(field).asString("");
        if (value.isBlank()) throw new MatchFailure("INVALID_RESPONSE");
        return value;
    }

    private static List<String> strings(JsonNode array) {
        List<String> values = new ArrayList<>();
        if (array.isArray()) array.forEach(v -> { if (!v.asString("").isBlank()) values.add(v.asString()); });
        return values;
    }

    private static final class MatchFailure extends RuntimeException {
        private MatchFailure(String code) { super(code); }
    }

    private record Snapshot(Integer batchId, Integer companyId, List<CvImportItem> items) {}
    private record SyncedCv(Integer itemId, String cvId) {}
    private record ScoredCv(BigDecimal score, String band, boolean capApplied, JsonNode skills, String cvmatchRunId) {}
    private record JobResult(String jdHash, Map<Integer, ScoredCv> scores) {}
}
