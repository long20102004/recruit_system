package recruit.demo.cvimport;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.SimpleTransactionStatus;
import recruit.demo.client.CvMatchApi;
import recruit.demo.entity.Company;
import recruit.demo.exception.ApiException;
import recruit.demo.service.impl.CompanyScope;
import recruit.demo.storage.StorageService;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CvImportCleanupTest {
    private final CvImportBatchRepository batches = mock(CvImportBatchRepository.class);
    private final CvImportItemRepository items = mock(CvImportItemRepository.class);
    private final CvImportRunRepository runs = mock(CvImportRunRepository.class);
    private final CvImportMatchRepository matches = mock(CvImportMatchRepository.class);
    private final CvMatchApi api = mock(CvMatchApi.class);
    private final StorageService storage = mock(StorageService.class);
    private final CompanyScope scope = mock(CompanyScope.class);
    private final PlatformTransactionManager tm = mock(PlatformTransactionManager.class);
    private final CvImportBatch batch = CvImportBatch.builder().id(10).companyId(1).build();
    private CvImportCleanup cleanup;

    @BeforeEach void setup() {
        Company company = new Company(); company.setId(1);
        when(scope.require()).thenReturn(company);
        when(tm.getTransaction(any())).thenAnswer(inv -> new SimpleTransactionStatus());
        when(batches.findByIdForUpdate(10, 1)).thenReturn(Optional.of(batch));
        cleanup = new CvImportCleanup(batches, items, runs, matches, api, storage, scope, tm, true);
    }

    private CvImportItem item(int id, LocalDateTime expires) {
        return CvImportItem.builder().id(id).batch(batch).companyId(1).status(CvImportItemStatus.READY)
                .expiresAt(expires).cvmatchCvId("cv-" + id).fileKey("key-" + id).build();
    }

    private void present(CvImportItem item) {
        when(items.findForCleanup(item.getId(), 10, 1)).thenReturn(Optional.of(item));
    }

    @Test void commitsMarkBeforeRemoteCallsAndDeletesMatchesBeforeItem() {
        CvImportItem item = item(1, LocalDateTime.now()); present(item);
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(404, null));
        cleanup.deleteItem(10, 1);
        InOrder order = inOrder(items, tm, api, storage, matches, runs, batches);
        order.verify(items).saveAndFlush(item);
        order.verify(tm).commit(any());
        order.verify(api).deleteCv("cv-1");
        order.verify(storage).deletePrivate("key-1");
        order.verify(matches).deleteForItem(1, 1);
        order.verify(items).delete(item);
        order.verify(items).flush();
        verify(runs, never()).deleteForBatch(anyInt(), anyInt());
        verify(batches, never()).delete(any());
    }

    @Test void deletingLastItemKeepsBatch() {
        CvImportItem item = item(1, LocalDateTime.now()); present(item);
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(204, null));
        cleanup.deleteItem(10, 1);
        verify(items).delete(item);
        verify(batches, never()).delete(any());
        verify(runs, never()).deleteForBatch(anyInt(), anyInt());
    }

    @Test void deletingBatchRemovesItAfterLastItem() {
        CvImportItem item = item(1, LocalDateTime.now()); present(item);
        when(items.findByBatchIdAndCompanyIdOrderByIdAsc(10, 1)).thenReturn(List.of(item));
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(204, null));
        cleanup.deleteBatch(10);
        verify(items).delete(item);
        verify(runs).deleteForBatch(10, 1);
        verify(batches).delete(batch);
    }

    @Test void cvmatchFailureKeepsDeletingForRetry() {
        CvImportItem item = item(1, LocalDateTime.now()); present(item);
        when(api.deleteCv("cv-1")).thenThrow(new CvMatchApi.CvMatchUnavailableException("secret", null));
        cleanup.deleteItem(10, 1);
        assertEquals(CvImportItemStatus.DELETING, item.getStatus());
        verifyNoInteractions(storage, matches);
        verify(items, never()).delete(any());
    }

    @Test void scheduledRetryFinishesAfterHttpFailure() {
        CvImportItem item = item(1, LocalDateTime.now().plusDays(30)); present(item);
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(503, null), new CvMatchApi.Response(204, null));
        cleanup.deleteItem(10, 1);
        assertEquals(CvImportItemStatus.DELETING, item.getStatus());
        when(items.findCleanupCandidates(any())).thenReturn(List.of(item));
        cleanup.schedule();
        verify(api, times(2)).deleteCv("cv-1");
        verify(items).delete(item);
    }

    @Test void scheduledRetryFinishesAfterR2Failure() {
        CvImportItem item = item(1, LocalDateTime.now().plusDays(30)); present(item);
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(204, null), new CvMatchApi.Response(404, null));
        doThrow(new IllegalStateException("R2 unavailable")).doNothing().when(storage).deletePrivate("key-1");

        cleanup.deleteItem(10, 1);
        assertEquals(CvImportItemStatus.DELETING, item.getStatus());
        verify(items, never()).delete(any());
        verifyNoInteractions(matches);

        when(items.findCleanupCandidates(any())).thenReturn(List.of(item));
        cleanup.schedule();
        verify(storage, times(2)).deletePrivate("key-1");
        verify(matches).deleteForItem(1, 1);
        verify(items).delete(item);
    }

    @Test void disabledSchedulerDoesNotQuery() {
        cleanup = new CvImportCleanup(batches, items, runs, matches, api, storage, scope, tm, false);
        cleanup.schedule();
        verifyNoInteractions(items, batches, api, storage);
    }

    @Test void runningBatchRejectsBothDeletesAndSchedulerSkips() {
        CvImportItem item = item(1, LocalDateTime.now().minusDays(1)); present(item);
        when(runs.existsByBatchIdAndBatchCompanyIdAndStatus(10, 1, CvImportRunStatus.RUNNING)).thenReturn(true);
        assertEquals(HttpStatus.CONFLICT, assertThrows(ApiException.class, () -> cleanup.deleteItem(10, 1)).getStatus());
        assertEquals(HttpStatus.CONFLICT, assertThrows(ApiException.class, () -> cleanup.deleteBatch(10)).getStatus());
        when(items.findCleanupCandidates(any())).thenReturn(List.of(item));
        cleanup.schedule();
        verify(items, never()).saveAndFlush(any());
        verifyNoInteractions(api, storage);
    }

    @Test void perFileExpiryRemovesOnlyExpiredAndDoesNotRemoveNonemptyBatch() {
        CvImportItem old = item(1, LocalDateTime.now().minusDays(1));
        CvImportItem recent = item(2, LocalDateTime.now().plusDays(79));
        present(old); present(recent);
        // Include a stale query result to exercise the in-transaction expiry recheck.
        when(items.findCleanupCandidates(any())).thenReturn(List.of(old, recent));
        when(items.countByBatchIdAndCompanyId(10, 1)).thenReturn(1L);
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(204, null));
        cleanup.schedule();
        verify(items).delete(old);
        verify(items, never()).delete(recent);
        verify(batches, never()).delete(any());
    }

    @Test void schedulerDeletesBatchOnlyAfterRemovingItsLastItem() {
        CvImportItem old = item(1, LocalDateTime.now().minusDays(1)); present(old);
        when(items.findCleanupCandidates(any())).thenReturn(List.of(old), List.of());
        when(api.deleteCv("cv-1")).thenReturn(new CvMatchApi.Response(200, null));
        cleanup.schedule();
        cleanup.schedule(); // a new empty batch is never selected
        verify(batches, times(1)).delete(batch);
    }

    @Test void otherCompanyGets404() {
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> cleanup.deleteBatch(99)).getStatus());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> cleanup.deleteItem(99, 1)).getStatus());
    }
}
