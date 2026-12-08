package recruit.demo.cvimport;

import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import recruit.demo.cvimport.dto.CvImportDtos.RunDto;
import recruit.demo.entity.Job;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.JobRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.service.impl.CompanyScope;

@Service
@RequiredArgsConstructor
public class CvImportMatchService {
    private final CvImportBatchRepository batches;
    private final CvImportItemRepository items;
    private final CvImportRunRepository runs;
    private final JobRepository jobs;
    private final CompanyScope companyScope;
    private final CvImportMatchWorker worker;

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public RunDto start(Integer batchId) {
        Integer companyId = companyScope.require().getId();
        CvImportBatch batch = batches.findByIdForUpdate(batchId, companyId)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy dữ liệu"));
        // Read the current run after taking the batch lock, not from a snapshot opened by CompanyScope.
        if (runs.findFirstByBatchIdAndStatus(batchId, CvImportRunStatus.RUNNING).isPresent()) {
            throw new ApiException(HttpStatus.CONFLICT, "Đợt này đang có lượt ghép chạy");
        }
        var jobIds = jobs.openJobsOfCompany(companyId).stream().map(Job::getId).toList();
        if (jobIds.isEmpty()) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "Công ty chưa có tin đang mở");
        }
        var ready = items.findByBatchIdAndStatusOrderByIdAsc(batchId, CvImportItemStatus.READY);
        if (ready.isEmpty()) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "Đợt chưa có CV sẵn sàng để ghép");
        }
        CvImportRun run = runs.save(CvImportRun.builder().batch(batch).status(CvImportRunStatus.RUNNING)
                .totalJobs(jobIds.size()).createdBy(SecurityUtils.currentUser().getId()).build());
        ready.forEach(item -> item.setMatchedRun(run));
        Integer runId = run.getId();
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override public void afterCommit() { worker.enqueue(runId, jobIds); }
        });
        return new RunDto(runId, run.getStatus(), run.getTotalJobs(), run.getDoneJobs(), run.getSkippedItems(),
                run.getStartedAt(), run.getFinishedAt());
    }
}
