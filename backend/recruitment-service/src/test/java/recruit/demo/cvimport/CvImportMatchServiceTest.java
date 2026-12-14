package recruit.demo.cvimport;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import recruit.demo.entity.Company;
import recruit.demo.entity.Job;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.JobRepository;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.impl.CompanyScope;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class CvImportMatchServiceTest {
    private final CvImportBatchRepository batches = mock(CvImportBatchRepository.class);
    private final CvImportItemRepository items = mock(CvImportItemRepository.class);
    private final CvImportRunRepository runs = mock(CvImportRunRepository.class);
    private final JobRepository jobs = mock(JobRepository.class);
    private final CompanyScope scope = mock(CompanyScope.class);
    private final CvImportMatchWorker worker = mock(CvImportMatchWorker.class);
    private final CvImportMatchService service = new CvImportMatchService(batches, items, runs, jobs, scope, worker);

    @BeforeEach void setup() {
        Company company = new Company();
        company.setId(1);
        when(scope.require()).thenReturn(company);
        when(batches.findByIdForUpdate(10, 1)).thenReturn(Optional.of(CvImportBatch.builder().id(10).companyId(1).build()));
        UserPrincipal hr = mock(UserPrincipal.class);
        when(hr.getId()).thenReturn(8);
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(hr, null));
        TransactionSynchronizationManager.initSynchronization();
    }

    @AfterEach void close() {
        TransactionSynchronizationManager.clearSynchronization();
        SecurityContextHolder.clearContext();
    }

    @Test void runningBatchIsRejectedBeforeLookingForJobs() {
        when(runs.findFirstByBatchIdAndStatus(10, CvImportRunStatus.RUNNING)).thenReturn(Optional.of(new CvImportRun()));
        assertEquals(HttpStatus.CONFLICT, assertThrows(ApiException.class, () -> service.start(10)).getStatus());
        var order = inOrder(batches, runs);
        order.verify(batches).findByIdForUpdate(10, 1);
        order.verify(runs).findFirstByBatchIdAndStatus(10, CvImportRunStatus.RUNNING);
        verifyNoInteractions(jobs, items, worker);
    }

    @Test void otherCompanyBatchReturns404() {
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.start(11)).getStatus());
        verifyNoInteractions(runs, jobs, items, worker);
    }

    @Test void noOpenJobsReturns422WithReason() {
        ApiException ex = assertThrows(ApiException.class, () -> service.start(10));
        assertEquals(HttpStatus.UNPROCESSABLE_ENTITY, ex.getStatus());
        assertEquals("Công ty chưa có tin đang mở", ex.getMessage());
        verifyNoInteractions(items, worker);
    }

    @Test void noReadyItemsReturns422WithReason() {
        openJob();
        ApiException ex = assertThrows(ApiException.class, () -> service.start(10));
        assertEquals(HttpStatus.UNPROCESSABLE_ENTITY, ex.getStatus());
        assertEquals("Đợt chưa có CV sẵn sàng để ghép", ex.getMessage());
        verify(runs, never()).save(any());
        verifyNoInteractions(worker);
    }

    @Test void onlyItemsReadyAtStartAreCapturedAndWorkerIsEnqueuedAfterCommit() {
        openJob();
        CvImportItem ready = CvImportItem.builder().id(1).status(CvImportItemStatus.READY).build();
        CvImportItem late = CvImportItem.builder().id(2).status(CvImportItemStatus.EXTRACTING).build();
        var batchItems = List.of(ready, late);
        when(items.findByBatchIdAndStatusOrderByIdAsc(10, CvImportItemStatus.READY)).thenAnswer(inv ->
                batchItems.stream().filter(item -> item.getStatus() == CvImportItemStatus.READY).toList());
        when(runs.save(any())).thenAnswer(inv -> {
            CvImportRun run = inv.getArgument(0);
            run.setId(22);
            return run;
        });

        var dto = service.start(10);
        late.setStatus(CvImportItemStatus.READY);
        assertEquals(CvImportRunStatus.RUNNING, dto.status());
        assertEquals(1, dto.totalJobs());
        assertEquals(22, ready.getMatchedRun().getId());
        assertEquals(8, ready.getMatchedRun().getCreatedBy());
        verifyNoInteractions(worker);
        var callbacks = TransactionSynchronizationManager.getSynchronizations();
        assertEquals(1, callbacks.size());
        callbacks.get(0).afterCommit();
        verify(worker).enqueue(22, List.of(3));
        assertNull(late.getMatchedRun());
    }

    private void openJob() {
        Job job = new Job();
        job.setId(3);
        when(jobs.openJobsOfCompany(1)).thenReturn(List.of(job));
    }
}
