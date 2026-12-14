package recruit.demo.cvimport;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.SimpleTransactionStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.service.cv.CvExtractionModule;
import recruit.demo.storage.StorageService;
import tools.jackson.databind.ObjectMapper;

import java.time.LocalDateTime;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class CvImportExtractionWorkerTest {
    private final CvImportItemRepository items = mock(CvImportItemRepository.class);
    private final StorageService storage = mock(StorageService.class);
    private final CvExtractionModule extraction = mock(CvExtractionModule.class);
    private final PlatformTransactionManager manager = mock(PlatformTransactionManager.class);
    private final CvImportProperties properties = new CvImportProperties();
    private final ObjectMapper mapper = new ObjectMapper();
    private CvImportExtractionWorker worker;
    private CvImportItem item;

    @BeforeEach void setup() {
        when(manager.getTransaction(any())).thenAnswer(inv -> new SimpleTransactionStatus());
        worker = new CvImportExtractionWorker(items, storage, extraction, mapper, properties, manager);
        item = CvImportItem.builder().id(7).fileKey("private-key").status(CvImportItemStatus.EXTRACTING).build();
        when(items.findNextQueued(any())).thenReturn(Optional.of(item));
        when(items.claim(eq(7), any())).thenReturn(1);
        when(items.findClaimedForUpdate(eq(7), any())).thenReturn(Optional.of(item));
        when(storage.getPrivate(anyString())).thenReturn(new byte[]{1});
    }

    @AfterEach void close() { worker.shutdown(); }

    @Test void releasesStaleLocksAndSkipsLostClaim() {
        when(items.claim(eq(7), any())).thenReturn(0);
        LocalDateTime before = LocalDateTime.now().minusMinutes(10).minusSeconds(1);
        worker.processOne();
        verify(items).releaseStaleLocks(argThat(cutoff -> cutoff.isAfter(before) && cutoff.isBefore(LocalDateTime.now().minusMinutes(9))));
        verifyNoInteractions(storage, extraction);
    }

    @Test void savesProfileAndClearsLockAndError() {
        item.setErrorCode(CvImportErrorCode.AI_BUSY);
        item.setLockedAt(LocalDateTime.now());
        when(extraction.extractBackground(any())).thenReturn(mapper.valueToTree(Map.of("personal_info", Map.of("full_name", "Test", "email", "test@example.com", "phone", "123"), "skills", java.util.List.of("Java"))));
        worker.processOne();
        assertEquals(CvImportItemStatus.READY, item.getStatus());
        assertEquals(CvImportSyncStatus.PENDING, item.getSyncStatus());
        assertEquals("Test", item.getFullName());
        assertEquals("test@example.com", item.getEmail());
        assertEquals("123", item.getPhone());
        assertTrue(item.getProfileJson().containsKey("skills"));
        assertNull(item.getErrorCode());
        assertNull(item.getLockedAt());
    }

    @Test void classifiesPermanentErrorsWithoutLeakingExceptionMessage() {
        Logger logger = (Logger) LoggerFactory.getLogger(CvImportExtractionWorker.class);
        ListAppender<ILoggingEvent> logs = new ListAppender<>();
        logs.start(); logger.addAppender(logs);
        try {
            Map<HttpStatus, CvImportErrorCode> cases = Map.of(HttpStatus.UNPROCESSABLE_ENTITY, CvImportErrorCode.NO_TEXT,
                    HttpStatus.PAYLOAD_TOO_LARGE, CvImportErrorCode.TOO_LONG, HttpStatus.BAD_REQUEST, CvImportErrorCode.NOT_PDF,
                    HttpStatus.BAD_GATEWAY, CvImportErrorCode.AI_ERROR, HttpStatus.INTERNAL_SERVER_ERROR, CvImportErrorCode.AI_ERROR);
            cases.forEach((status, expected) -> {
                doThrow(new ApiException(status, "secret@example.com")).when(extraction).extractBackground(any());
                worker.processOne();
                assertEquals(expected, item.getErrorCode());
                assertEquals(CvImportItemStatus.FAILED, item.getStatus());
            });
            assertFalse(logs.list.isEmpty());
            assertTrue(logs.list.stream().noneMatch(e -> e.getFormattedMessage().contains("secret@example.com") || e.getThrowableProxy() != null));
        } finally { logger.detachAppender(logs); }
    }

    @Test void retriesBusyWithExponentialBackoffAndStopsAtLimit() {
        when(extraction.extractBackground(any())).thenThrow(new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "busy"));
        worker.processOne();
        assertEquals(CvImportErrorCode.AI_BUSY, item.getErrorCode());
        assertEquals(CvImportItemStatus.QUEUED, item.getStatus());
        assertEquals(1, item.getAttempts());
        assertTrue(item.getNextAttemptAt().isAfter(LocalDateTime.now().plusSeconds(28)));
        worker.processOne();
        assertEquals(2, item.getAttempts());
        assertTrue(item.getNextAttemptAt().isAfter(LocalDateTime.now().plusSeconds(58)));
        worker.processOne();
        assertEquals(3, item.getAttempts());
        assertEquals(CvImportItemStatus.FAILED, item.getStatus());
        assertNull(item.getNextAttemptAt());
    }

    @Test void retriesStorageErrors() {
        when(storage.getPrivate(anyString())).thenThrow(new RuntimeException("private@example.com"));
        worker.processOne();
        assertEquals(CvImportErrorCode.STORAGE_ERROR, item.getErrorCode());
        assertEquals(CvImportItemStatus.QUEUED, item.getStatus());
        assertEquals(1, item.getAttempts());
        verifyNoInteractions(extraction);
    }
}
