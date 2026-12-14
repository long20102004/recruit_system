package recruit.demo.cvimport;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import recruit.demo.exception.ApiException;
import recruit.demo.service.cv.CvExtractionModule;
import recruit.demo.storage.StorageService;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

@Component
@ConditionalOnProperty(prefix = "app.cv-import.extract", name = "enabled", havingValue = "true", matchIfMissing = true)
public class CvImportExtractionWorker {
    private static final Logger log = LoggerFactory.getLogger(CvImportExtractionWorker.class);
    private final CvImportItemRepository items;
    private final StorageService storage;
    private final CvExtractionModule extraction;
    private final ObjectMapper mapper;
    private final CvImportProperties.Extract config;
    private final TransactionTemplate tx;
    private final ExecutorService executor = Executors.newSingleThreadExecutor(r -> new Thread(r, "cv-import-extraction"));
    private final AtomicBoolean busy = new AtomicBoolean();

    public CvImportExtractionWorker(CvImportItemRepository items, StorageService storage, CvExtractionModule extraction,
                                    ObjectMapper mapper, CvImportProperties properties, PlatformTransactionManager transactionManager) {
        this.items = items;
        this.storage = storage;
        this.extraction = extraction;
        this.mapper = mapper;
        this.config = properties.getExtract();
        this.tx = new TransactionTemplate(transactionManager);
    }

    @Scheduled(fixedDelayString = "${app.cv-import.extract.poll-ms:3000}")
    public void schedule() {
        if (!busy.compareAndSet(false, true)) return;
        try {
            executor.execute(() -> {
                try { processOne(); }
                catch (Exception ex) { log.error("CV import worker error"); }
                finally { busy.set(false); }
            });
        } catch (RuntimeException ex) {
            busy.set(false);
            throw ex;
        }
    }

    void processOne() {
        LocalDateTime now = LocalDateTime.now().truncatedTo(ChronoUnit.MICROS);
        tx.executeWithoutResult(s -> items.releaseStaleLocks(now.minusMinutes(config.getStaleLockMinutes())));
        Claim claim = tx.execute(s -> items.findNextQueued(now).map(item -> {
            if (items.claim(item.getId(), now) == 0) return null;
            return new Claim(item.getId(), item.getFileKey(), now);
        }).orElse(null));
        if (claim == null) return;

        byte[] pdf;
        try {
            pdf = storage.getPrivate(claim.key());
        } catch (Exception ex) {
            fail(claim, CvImportErrorCode.STORAGE_ERROR, true);
            return;
        }
        Map<String, Object> data;
        try {
            JsonNode profile = extraction.extractBackground(pdf);
            @SuppressWarnings("unchecked")
            Map<String, Object> converted = mapper.convertValue(profile, Map.class);
            data = converted;
        } catch (ApiException ex) {
            HttpStatus status = ex.getStatus();
            CvImportErrorCode code = status == HttpStatus.UNPROCESSABLE_ENTITY ? CvImportErrorCode.NO_TEXT
                    : status == HttpStatus.PAYLOAD_TOO_LARGE ? CvImportErrorCode.TOO_LONG
                    : status == HttpStatus.BAD_REQUEST ? CvImportErrorCode.NOT_PDF
                    : status == HttpStatus.SERVICE_UNAVAILABLE ? CvImportErrorCode.AI_BUSY : CvImportErrorCode.AI_ERROR;
            fail(claim, code, status == HttpStatus.SERVICE_UNAVAILABLE);
            return;
        } catch (Exception ex) {
            fail(claim, CvImportErrorCode.AI_ERROR, false);
            return;
        }
        tx.executeWithoutResult(s -> items.findClaimedForUpdate(claim.id(), claim.lockedAt()).ifPresent(item -> {
            item.setProfileJson(data);
            Object personal = data.get("personal_info");
            Map<?, ?> info = personal instanceof Map<?, ?> map ? map : Map.of();
            item.setFullName(text(info.get("full_name")));
            item.setEmail(text(info.get("email")));
            item.setPhone(text(info.get("phone")));
            item.setStatus(CvImportItemStatus.READY);
            item.setSyncStatus(CvImportSyncStatus.PENDING);
            item.setErrorCode(null);
            item.setLockedAt(null);
            item.setNextAttemptAt(null);
        }));
    }

    private static String text(Object value) { return value instanceof String s ? s : null; }

    private void fail(Claim claim, CvImportErrorCode code, boolean retryable) {
        tx.executeWithoutResult(s -> items.findClaimedForUpdate(claim.id(), claim.lockedAt()).ifPresent(item -> {
            if (retryable) item.setAttempts(item.getAttempts() + 1);
            item.setErrorCode(code);
            item.setLockedAt(null);
            if (retryable && item.getAttempts() < config.getMaxAttempts()) {
                long multiplier = 1L << Math.min(30, Math.max(0, item.getAttempts() - 1));
                item.setNextAttemptAt(LocalDateTime.now().plusSeconds((long) config.getBackoffBaseSeconds() * multiplier));
                item.setStatus(CvImportItemStatus.QUEUED);
            } else {
                item.setNextAttemptAt(null);
                item.setStatus(CvImportItemStatus.FAILED);
            }
            log.warn("CV import item={} error={} attempts={}", item.getId(), code, item.getAttempts());
        }));
    }

    @PreDestroy
    public void shutdown() { executor.shutdown(); }

    private record Claim(Integer id, String key, LocalDateTime lockedAt) { }
}
