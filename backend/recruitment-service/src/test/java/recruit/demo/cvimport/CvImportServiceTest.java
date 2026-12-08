package recruit.demo.cvimport;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.io.ByteArrayOutputStream;
import java.util.List;
import java.util.Optional;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import recruit.demo.client.IdentityClient;
import recruit.demo.cvimport.dto.CvImportDtos.CreateRequest;
import recruit.demo.dto.ServiceDtos.UserSnapshot;
import recruit.demo.entity.Company;
import recruit.demo.exception.ApiException;
import recruit.demo.service.impl.CompanyScope;
import recruit.demo.storage.StorageService;

@ExtendWith(MockitoExtension.class)
class CvImportServiceTest {
    @Mock CvImportBatchRepository batches;
    @Mock CvImportItemRepository items;
    @Mock CvImportRunRepository runs;
    @Mock CompanyScope scope;
    @Mock StorageService storage;
    @Mock IdentityClient identity;
    CvImportProperties properties;
    CvImportService service;
    CvImportBatch batch;

    @BeforeEach void setup() {
        properties = new CvImportProperties();
        service = new CvImportService(batches, items, runs, scope, storage, properties, identity);
        batch = CvImportBatch.builder().id(10).companyId(1).name("Đợt thử").createdBy(4).build();
        Company company = new Company();
        company.setId(1);
        when(scope.require()).thenReturn(company);
    }

    @Test void listsCreatorNamesWithOneIdentityCallPerDistinctId() {
        var page = PageRequest.of(0, 20);
        var second = CvImportBatch.builder().id(11).companyId(1).createdBy(5).build();
        var sameCreator = CvImportBatch.builder().id(12).companyId(1).createdBy(4).build();
        when(batches.findByCompanyId(1, page)).thenReturn(new PageImpl<>(List.of(batch, second, sameCreator)));
        when(identity.get(4)).thenReturn(new UserSnapshot(4, "Người A", null, null, null, null));
        when(identity.get(5)).thenReturn(new UserSnapshot(5, "Người B", null, null, null, null));

        var result = service.list(page).getContent();
        assertEquals("Người A", result.get(0).createdByName());
        assertEquals("Người B", result.get(1).createdByName());
        assertEquals("Người A", result.get(2).createdByName());
        verify(identity).get(4);
        verify(identity).get(5);
        verifyNoMoreInteractions(identity);
    }

    @Test void identityFailureStillReturnsOkWithNullCreatorName() throws Exception {
        var second = CvImportBatch.builder().id(11).companyId(1).createdBy(5).build();
        var sameCreator = CvImportBatch.builder().id(12).companyId(1).createdBy(4).build();
        when(batches.findByCompanyId(eq(1), any(Pageable.class)))
                .thenReturn(new PageImpl<>(List.of(batch, second, sameCreator)));
        when(identity.get(4)).thenThrow(new IllegalStateException("identity unavailable"));
        when(identity.get(5)).thenReturn(new UserSnapshot(5, "Người B", null, null, null, null));

        MockMvcBuilders.standaloneSetup(new CvImportController(service, null, null, null)).build()
                .perform(get("/api/cv-imports"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.content[0].createdById").value(4))
                .andExpect(jsonPath("$.data.content[0].createdByName").hasJsonPath())
                .andExpect(jsonPath("$.data.content[0].createdByName").doesNotExist())
                .andExpect(jsonPath("$.data.content[1].createdByName").value("Người B"))
                .andExpect(jsonPath("$.data.content[2].createdByName").hasJsonPath())
                .andExpect(jsonPath("$.data.content[2].createdByName").doesNotExist());
        verify(identity).get(4);
        verify(identity).get(5);
    }

    @Test void detailResolvesCreatorName() {
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(batch));
        when(identity.get(4)).thenReturn(new UserSnapshot(4, "Người A", null, null, null, null));

        assertEquals("Người A", service.detail(10).createdByName());
        verify(identity).get(4);
    }

    @Test void consentRequired() {
        assertEquals(HttpStatus.BAD_REQUEST, assertThrows(ApiException.class, () -> service.create(new CreateRequest("Thử", false))).getStatus());
        verifyNoInteractions(batches);
    }

    @Test void duplicateReturnsExistingWithoutConsumingSlot() {
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(batch));
        CvImportItem existing = CvImportItem.builder().id(2).batch(batch).status(CvImportItemStatus.READY).build();
        when(items.findByCompanyIdAndFileSha256AndStatusNot(eq(1), anyString(), eq(CvImportItemStatus.DELETING))).thenReturn(Optional.of(existing));
        var result = service.upload(10, file("test.pdf", new byte[]{1}));
        assertTrue(result.duplicate());
        assertEquals(10, result.item().duplicateOfBatchId());
        verify(batches, never()).findByIdForUpdate(anyInt(), anyInt());
        verify(items, never()).saveAndFlush(any());
    }

    @Test void fullBatchRejectedAndDeletingDoesNotConsumeSlot() {
        prepareUpload();
        when(items.findActiveForUpdate(10, 1, CvImportItemStatus.DELETING)).thenReturn(java.util.Collections.nCopies(50, CvImportItem.builder().build()));
        assertEquals(HttpStatus.UNPROCESSABLE_ENTITY, assertThrows(ApiException.class, () -> service.upload(10, file("x.pdf", new byte[]{1}))).getStatus());
        when(items.findActiveForUpdate(10, 1, CvImportItemStatus.DELETING)).thenReturn(java.util.Collections.nCopies(49, CvImportItem.builder().build()));
        when(items.saveAndFlush(any())).thenAnswer(inv -> inv.getArgument(0));
        assertEquals(CvImportErrorCode.NOT_PDF, service.upload(10, file("x.pdf", new byte[]{1})).item().errorCode());
    }

    @Test void invalidPdfIsFailedAndNotStored() {
        prepareUpload();
        when(items.saveAndFlush(any())).thenAnswer(inv -> inv.getArgument(0));
        var result = service.upload(10, file("x.pdf", "%PDF-broken".getBytes()));
        assertEquals(CvImportItemStatus.FAILED, result.item().status());
        assertEquals(CvImportErrorCode.NOT_PDF, result.item().errorCode());
        verifyNoInteractions(storage);
    }

    @Test void tooManyPagesIsFailedAndNotStored() throws Exception {
        prepareUpload();
        properties.setMaxPages(1);
        when(items.saveAndFlush(any())).thenAnswer(inv -> inv.getArgument(0));
        var result = service.upload(10, file("x.pdf", pdf(2)));
        assertEquals(CvImportErrorCode.TOO_MANY_PAGES, result.item().errorCode());
        verifyNoInteractions(storage);
    }

    @Test void validPdfIsQueuedAndStored() throws Exception {
        prepareUpload();
        when(items.saveAndFlush(any())).thenAnswer(inv -> inv.getArgument(0));
        var result = service.upload(10, file("x.pdf", pdf(1)));
        assertEquals(CvImportItemStatus.QUEUED, result.item().status());
        verify(storage).putPrivate(anyString(), any(), eq("application/pdf"));
    }

    @Test void otherCompanyCannotAccessBatchOrFile() {
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.detail(20)).getStatus());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.file(20)).getStatus());
        verify(batches).findByIdAndCompanyId(20, 1);
        verify(items).findByIdAndCompanyIdAndStatusNot(20, 1, CvImportItemStatus.DELETING);
    }

    @Test void retryResetsFailedItemWithFile() {
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(batch));
        CvImportItem item = CvImportItem.builder().id(7).batch(batch).status(CvImportItemStatus.FAILED)
                .fileKey("private/key").attempts(3).errorCode(CvImportErrorCode.AI_BUSY).build();
        when(items.findByIdAndBatchIdAndCompanyIdAndStatusNot(7, 10, 1, CvImportItemStatus.DELETING)).thenReturn(Optional.of(item));
        when(items.save(item)).thenReturn(item);
        var result = service.retry(10, 7);
        assertEquals(CvImportItemStatus.QUEUED, result.status());
        assertEquals(0, result.attempts());
        assertNull(result.errorCode());
    }

    @Test void storageFailureDoesNotCreateItem() throws Exception {
        prepareUpload();
        doThrow(new IllegalStateException()).when(storage).putPrivate(anyString(), any(), anyString());
        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, assertThrows(ApiException.class, () -> service.upload(10, file("x.pdf", pdf(1)))).getStatus());
        verify(items, never()).saveAndFlush(any());
    }

    @Test void conflictingUploadReturns409AndCleansStoredFileOnRollback() throws Exception {
        prepareUpload();
        when(items.saveAndFlush(any())).thenThrow(new DataIntegrityViolationException("duplicate"));
        TransactionSynchronizationManager.initSynchronization();
        try {
            ApiException exception = assertThrows(ApiException.class, () -> service.upload(10, file("x.pdf", pdf(1))));
            assertEquals(HttpStatus.CONFLICT, exception.getStatus());
            assertEquals("File này đang được xử lý ở một đợt khác hoặc đang được xoá, hãy thử lại sau", exception.getMessage());
            var synchronizations = TransactionSynchronizationManager.getSynchronizations();
            assertEquals(1, synchronizations.size());
            synchronizations.forEach(s -> s.afterCompletion(TransactionSynchronization.STATUS_ROLLED_BACK));
            var key = org.mockito.ArgumentCaptor.forClass(String.class);
            verify(storage).putPrivate(key.capture(), any(), eq("application/pdf"));
            verify(storage).deletePrivateQuietly(key.getValue());
        } finally {
            TransactionSynchronizationManager.clearSynchronization();
        }
    }

    private void prepareUpload() {
        when(batches.findByIdAndCompanyId(10, 1)).thenReturn(Optional.of(batch));
        when(batches.findByIdForUpdate(10, 1)).thenReturn(Optional.of(batch));
        when(items.findActiveForUpdate(10, 1, CvImportItemStatus.DELETING)).thenReturn(List.of());
    }
    private static MockMultipartFile file(String name, byte[] content) {
        return new MockMultipartFile("file", name, "application/pdf", content);
    }
    private static byte[] pdf(int pages) throws Exception {
        try (PDDocument document = new PDDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            for (int i = 0; i < pages; i++) document.addPage(new PDPage());
            document.save(out);
            return out.toByteArray();
        }
    }
}
