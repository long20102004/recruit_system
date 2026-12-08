package recruit.demo.cvimport;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;
import recruit.demo.client.CvMatchApi;
import recruit.demo.exception.ApiException;
import recruit.demo.service.impl.CompanyScope;
import recruit.demo.storage.StorageService;

import java.time.LocalDateTime;
import java.util.List;

@Service
public class CvImportCleanup {
    private static final Logger log = LoggerFactory.getLogger(CvImportCleanup.class);
    private final CvImportBatchRepository batches;
    private final CvImportItemRepository items;
    private final CvImportRunRepository runs;
    private final CvImportMatchRepository matches;
    private final CvMatchApi api;
    private final StorageService storage;
    private final CompanyScope scope;
    private final TransactionTemplate tx;
    private final boolean enabled;

    public CvImportCleanup(CvImportBatchRepository batches, CvImportItemRepository items, CvImportRunRepository runs,
                           CvImportMatchRepository matches, CvMatchApi api, StorageService storage, CompanyScope scope,
                           PlatformTransactionManager transactionManager,
                           @Value("${app.cv-import.cleanup.enabled:true}") boolean enabled) {
        this.batches = batches;
        this.items = items;
        this.runs = runs;
        this.matches = matches;
        this.api = api;
        this.storage = storage;
        this.scope = scope;
        this.enabled = enabled;
        this.tx = new TransactionTemplate(transactionManager);
        this.tx.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.tx.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);
    }

    public void deleteItem(Integer batchId, Integer itemId) {
        Integer companyId = scope.require().getId();
        Target target = tx.execute(s -> {
            lockBatch(batchId, companyId);
            CvImportItem item = items.findForCleanup(itemId, batchId, companyId).orElseThrow(CvImportCleanup::notFound);
            ensureNotRunning(batchId, companyId);
            return mark(item);
        });
        remove(target, false);
    }

    public void deleteBatch(Integer batchId) {
        Integer companyId = scope.require().getId();
        List<Target> targets = tx.execute(s -> {
            CvImportBatch batch = lockBatch(batchId, companyId);
            ensureNotRunning(batchId, companyId);
            List<CvImportItem> batchItems = items.findByBatchIdAndCompanyIdOrderByIdAsc(batchId, companyId);
            List<Target> marked = batchItems.stream().map(item -> mark(items.findForCleanup(item.getId(), batchId, companyId)
                    .orElseThrow(CvImportCleanup::notFound))).toList();
            if (marked.isEmpty()) deleteEmptyBatch(batch);
            return marked;
        });
        targets.forEach(target -> remove(target, true));
    }

    @Scheduled(fixedDelayString = "${app.cv-import.cleanup.interval-ms:3600000}")
    public void schedule() {
        if (!enabled) return;
        LocalDateTime now = LocalDateTime.now();
        for (CvImportItem candidate : items.findCleanupCandidates(now)) {
            int batchId = candidate.getBatch().getId();
            int companyId = candidate.getCompanyId();
            try {
                Target target = tx.execute(s -> {
                    if (batches.findByIdForUpdate(batchId, companyId).isEmpty() || running(batchId, companyId)) return null;
                    return items.findForCleanup(candidate.getId(), batchId, companyId)
                            .filter(i -> i.getStatus() == CvImportItemStatus.DELETING || i.getExpiresAt().isBefore(now))
                            .map(this::mark).orElse(null);
                });
                if (target != null) remove(target, true);
            } catch (RuntimeException ex) {
                log.warn("CV import cleanup item={} code=CLEANUP_FAILED", candidate.getId());
            }
        }
    }

    private Target mark(CvImportItem item) {
        item.setStatus(CvImportItemStatus.DELETING);
        items.saveAndFlush(item);
        return new Target(item.getId(), item.getBatch().getId(), item.getCompanyId(), item.getCvmatchCvId(), item.getFileKey());
    }

    private void remove(Target target, boolean deleteBatchIfEmpty) {
        if (target.cvId() != null && !target.cvId().isBlank()) {
            try {
                CvMatchApi.Response response = api.deleteCv(target.cvId());
                if (!response.ok() && response.status() != 404) {
                    log.warn("CV import cleanup item={} code=HTTP_{}", target.id(), response.status());
                    return;
                }
            } catch (RuntimeException ex) {
                log.warn("CV import cleanup item={} code=CVMATCH_ERROR", target.id());
                return;
            }
        }
        if (target.fileKey() != null) {
            try {
                storage.deletePrivate(target.fileKey());
            } catch (RuntimeException ex) {
                log.warn("CV import cleanup item={} code=R2_ERROR", target.id());
                return;
            }
        }
        tx.executeWithoutResult(s -> {
            CvImportBatch batch = batches.findByIdForUpdate(target.batchId(), target.companyId()).orElse(null);
            if (batch == null || running(target.batchId(), target.companyId())) return;
            items.findForCleanup(target.id(), target.batchId(), target.companyId()).ifPresent(item -> {
                if (item.getStatus() != CvImportItemStatus.DELETING) return;
                matches.deleteForItem(target.id(), target.companyId());
                items.delete(item);
                items.flush();
                if (deleteBatchIfEmpty && items.countByBatchIdAndCompanyId(target.batchId(), target.companyId()) == 0) deleteEmptyBatch(batch);
            });
        });
    }

    private void deleteEmptyBatch(CvImportBatch batch) {
        runs.deleteForBatch(batch.getId(), batch.getCompanyId());
        batches.delete(batch);
    }

    private CvImportBatch lockBatch(Integer batchId, Integer companyId) {
        return batches.findByIdForUpdate(batchId, companyId).orElseThrow(CvImportCleanup::notFound);
    }

    private boolean running(Integer batchId, Integer companyId) {
        return runs.existsByBatchIdAndBatchCompanyIdAndStatus(batchId, companyId, CvImportRunStatus.RUNNING);
    }

    private void ensureNotRunning(Integer batchId, Integer companyId) {
        if (running(batchId, companyId)) throw new ApiException(HttpStatus.CONFLICT, "Đợt đang chạy ghép, hãy thử lại sau khi xong");
    }

    private static ApiException notFound() { return new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy dữ liệu"); }
    private record Target(Integer id, Integer batchId, Integer companyId, String cvId, String fileKey) { }
}
