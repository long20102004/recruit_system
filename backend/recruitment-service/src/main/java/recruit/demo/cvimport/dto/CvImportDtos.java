package recruit.demo.cvimport.dto;

import java.time.LocalDateTime;
import java.util.List;
import recruit.demo.cvimport.*;

public final class CvImportDtos {
    private CvImportDtos() {}

    public record CreateRequest(String name, Boolean consent) {}
    public record RunDto(Integer id, CvImportRunStatus status, int totalJobs, int doneJobs, int skippedItems,
                         LocalDateTime startedAt, LocalDateTime finishedAt) {}
    public record BatchDto(Integer id, String name, Integer createdById, String createdByName, LocalDateTime createdAt,
                           long itemCount, long readyCount, long failedCount, long processingCount,
                           long unmatchedReadyCount, RunDto latestRun) {}
    public record ItemDto(Integer id, Integer batchId, String fileName, long fileSize, CvImportItemStatus status,
                          CvImportErrorCode errorCode, int attempts, String fullName, String email, String phone,
                          LocalDateTime createdAt, LocalDateTime expiresAt, boolean inLatestRun,
                          Integer duplicateOfBatchId, String duplicateOfBatchName) {}
    public record BatchDetailDto(Integer id, String name, Integer createdById, String createdByName, LocalDateTime createdAt,
                                 long itemCount, long readyCount, long failedCount, long processingCount,
                                 long unmatchedReadyCount, RunDto latestRun, List<ItemDto> items) {}
    public record UploadResult(ItemDto item, boolean duplicate) {}
    public record JobSummaryDto(Integer jobId, String jobTitle, Long high, Long mid, Long low, Long total,
                                boolean stale) {}
    public record MatchDto(Integer id, Integer itemId, String fileName, String fullName, Integer jobId,
                           String jobTitle, int score, String band, boolean capApplied, List<String> met,
                           List<String> partial, List<String> missing, boolean stale) {}
}
