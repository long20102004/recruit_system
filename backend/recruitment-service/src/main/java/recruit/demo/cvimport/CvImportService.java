package recruit.demo.cvimport;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import lombok.RequiredArgsConstructor;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.multipart.MultipartFile;
import recruit.demo.client.IdentityClient;
import recruit.demo.cvimport.dto.CvImportDtos.*;
import recruit.demo.dto.FileLinkDto;
import recruit.demo.dto.PageResponse;
import recruit.demo.exception.ApiException;
import recruit.demo.security.SecurityUtils;
import recruit.demo.service.impl.CompanyScope;
import recruit.demo.storage.ObjectKeys;
import recruit.demo.storage.StorageService;

@Service
@RequiredArgsConstructor
public class CvImportService {
    private final CvImportBatchRepository batches;
    private final CvImportItemRepository items;
    private final CvImportRunRepository runs;
    private final CompanyScope companyScope;
    private final StorageService storage;
    private final CvImportProperties properties;
    private final IdentityClient identity;

    @Transactional
    public BatchDto create(CreateRequest request) {
        Integer companyId = companyScope.require().getId();
        if (request == null || !Boolean.TRUE.equals(request.consent()))
            throw new ApiException(HttpStatus.BAD_REQUEST, "Cần xác nhận sự đồng ý trước khi nhập CV");
        if (request.name() == null || request.name().isBlank() || request.name().length() > 255)
            throw new ApiException(HttpStatus.BAD_REQUEST, "Tên đợt không hợp lệ");
        var creator = SecurityUtils.currentUser();
        CvImportBatch batch = batches.save(CvImportBatch.builder().companyId(companyId).name(request.name().trim())
                .consentAt(LocalDateTime.now()).createdBy(creator.getId()).build());
        return new BatchDto(batch.getId(), batch.getName(), batch.getCreatedBy(), creator.getFullName(),
                batch.getCreatedAt(), 0, 0, 0, 0, 0, null);
    }

    @Transactional(readOnly = true)
    public PageResponse<BatchDto> list(Pageable page) {
        Integer companyId = companyScope.require().getId();
        var batchPage = batches.findByCompanyId(companyId, page);
        Map<Integer, String> names = new HashMap<>();
        batchPage.getContent().stream().map(CvImportBatch::getCreatedBy).distinct()
                .forEach(id -> names.put(id, creatorName(id)));
        return PageResponse.toPageResponse(batchPage, b -> summary(b, companyId, names.get(b.getCreatedBy())));
    }

    @Transactional(readOnly = true)
    public BatchDetailDto detail(Integer id) {
        Integer companyId = companyScope.require().getId();
        CvImportBatch batch = batch(id, companyId);
        CvImportRun latest = latest(id, companyId);
        List<CvImportItem> all = batchItems(id, companyId);
        BatchDto dto = summary(batch, latest, all, creatorName(batch.getCreatedBy()));
        return new BatchDetailDto(dto.id(), dto.name(), dto.createdById(), dto.createdByName(), dto.createdAt(), dto.itemCount(),
                dto.readyCount(), dto.failedCount(), dto.processingCount(), dto.unmatchedReadyCount(), dto.latestRun(),
                all.stream().map(i -> itemDto(i, latest, false)).toList());
    }

    @Transactional
    public UploadResult upload(Integer id, MultipartFile file) {
        Integer companyId = companyScope.require().getId();
        batch(id, companyId); // Do not disclose a duplicate for a batch the caller cannot access.
        byte[] bytes;
        try { bytes = file.getBytes(); }
        catch (IOException e) { throw new ApiException(HttpStatus.BAD_REQUEST, "Không đọc được file"); }
        String sha = sha256(bytes);
        CvImportItem duplicate = items.findByCompanyIdAndFileSha256AndStatusNot(companyId, sha, CvImportItemStatus.DELETING).orElse(null);
        if (duplicate != null) return duplicate(duplicate, companyId);
        CvImportBatch locked = batches.findByIdForUpdate(id, companyId).orElseThrow(CvImportService::notFound);
        // A locking read sees committed rows even under MySQL REPEATABLE READ.
        List<CvImportItem> active = items.findActiveForUpdate(id, companyId, CvImportItemStatus.DELETING);
        duplicate = active.stream().filter(i -> sha.equals(i.getFileSha256())).findFirst().orElse(null);
        if (duplicate != null) return duplicate(duplicate, companyId);
        if (active.size() >= properties.getMaxItemsPerBatch())
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "Đợt đã đủ " + properties.getMaxItemsPerBatch() + " CV, hãy tạo đợt mới");
        String name = file.getOriginalFilename();
        if (name == null || name.isBlank()) name = "file";
        name = name.replace('\\', '/');
        name = name.substring(name.lastIndexOf('/') + 1);
        if (name.length() > 255) name = name.substring(name.length() - 255);
        CvImportErrorCode error = pdfError(name, bytes);
        String key = null;
        if (error == null) {
            key = ObjectKeys.cvImportPdf(companyId, id);
            try { storage.putPrivate(key, bytes, "application/pdf"); }
            catch (RuntimeException e) { throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "Không thể lưu file"); }
            String storedKey = key;
            if (TransactionSynchronizationManager.isSynchronizationActive()) {
                TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                    @Override public void afterCompletion(int status) {
                        if (status != STATUS_COMMITTED) storage.deletePrivateQuietly(storedKey);
                    }
                });
            }
        }
        LocalDateTime now = LocalDateTime.now();
        CvImportItem item;
        try {
            item = items.saveAndFlush(CvImportItem.builder().batch(locked).companyId(companyId).fileName(name)
                    .fileSize(bytes.length).fileSha256(sha).fileKey(key).errorCode(error)
                    .status(error == null ? CvImportItemStatus.QUEUED : CvImportItemStatus.FAILED)
                    .expiresAt(now.plusDays(properties.getRetentionDays())).build());
        } catch (DataIntegrityViolationException e) {
            throw new ApiException(HttpStatus.CONFLICT, "File này đang được xử lý ở một đợt khác hoặc đang được xoá, hãy thử lại sau");
        }
        return new UploadResult(itemDto(item, latest(id, companyId), false), false);
    }

    @Transactional
    public ItemDto retry(Integer id, Integer itemId) {
        Integer companyId = companyScope.require().getId();
        batch(id, companyId);
        CvImportItem item = items.findByIdAndBatchIdAndCompanyIdAndStatusNot(itemId, id, companyId, CvImportItemStatus.DELETING)
                .orElseThrow(CvImportService::notFound);
        if (item.getStatus() != CvImportItemStatus.FAILED || item.getFileKey() == null || item.getFileKey().isBlank())
            throw new ApiException(HttpStatus.CONFLICT, "Không thể thử lại CV này");
        item.setStatus(CvImportItemStatus.QUEUED);
        item.setAttempts(0);
        item.setErrorCode(null);
        item.setNextAttemptAt(null);
        item.setLockedAt(null);
        return itemDto(items.save(item), latest(id, companyId), false);
    }

    @Transactional(readOnly = true)
    public FileLinkDto file(Integer itemId) {
        Integer companyId = companyScope.require().getId();
        CvImportItem item = items.findByIdAndCompanyIdAndStatusNot(itemId, companyId, CvImportItemStatus.DELETING)
                .orElseThrow(CvImportService::notFound);
        if (item.getFileKey() == null || item.getFileKey().isBlank()) throw notFound();
        return storage.presignGet(item.getFileKey(), item.getFileName(), true);
    }

    private CvImportBatch batch(Integer id, Integer companyId) {
        return batches.findByIdAndCompanyId(id, companyId).orElseThrow(CvImportService::notFound);
    }
    private static ApiException notFound() { return new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy dữ liệu"); }
    private CvImportRun latest(Integer batchId, Integer companyId) {
        return runs.findFirstByBatchIdAndBatchCompanyIdOrderByIdDesc(batchId, companyId).orElse(null);
    }
    private List<CvImportItem> batchItems(Integer batchId, Integer companyId) {
        return items.findByBatchIdAndCompanyIdAndStatusNotOrderByIdAsc(batchId, companyId, CvImportItemStatus.DELETING);
    }
    private String creatorName(Integer id) {
        if (id == null) return null;
        try {
            var user = identity.get(id);
            return user == null || user.fullName() == null || user.fullName().isBlank() ? null : user.fullName();
        } catch (RuntimeException ex) {
            return null;
        }
    }

    private BatchDto summary(CvImportBatch batch, Integer companyId, String createdByName) {
        return summary(batch, latest(batch.getId(), companyId), batchItems(batch.getId(), companyId), createdByName);
    }
    private BatchDto summary(CvImportBatch batch, CvImportRun run, List<CvImportItem> all, String createdByName) {
        long ready = all.stream().filter(i -> i.getStatus() == CvImportItemStatus.READY).count();
        long failed = all.stream().filter(i -> i.getStatus() == CvImportItemStatus.FAILED).count();
        long processing = all.stream().filter(i -> i.getStatus() == CvImportItemStatus.QUEUED || i.getStatus() == CvImportItemStatus.EXTRACTING).count();
        long unmatched = all.stream().filter(i -> i.getStatus() == CvImportItemStatus.READY && !inRun(i, run)).count();
        RunDto runDto = run == null ? null : new RunDto(run.getId(), run.getStatus(), run.getTotalJobs(), run.getDoneJobs(), run.getSkippedItems(), run.getStartedAt(), run.getFinishedAt());
        return new BatchDto(batch.getId(), batch.getName(), batch.getCreatedBy(), createdByName,
                batch.getCreatedAt(), all.size(), ready, failed, processing, unmatched, runDto);
    }
    private static boolean inRun(CvImportItem item, CvImportRun run) {
        return run != null && item.getMatchedRun() != null && Objects.equals(run.getId(), item.getMatchedRun().getId());
    }
    private ItemDto itemDto(CvImportItem item, CvImportRun run, boolean duplicate) {
        CvImportBatch batch = item.getBatch();
        return new ItemDto(item.getId(), batch.getId(), item.getFileName(), item.getFileSize(), item.getStatus(), item.getErrorCode(),
                item.getAttempts(), item.getFullName(), item.getEmail(), item.getPhone(), item.getCreatedAt(), item.getExpiresAt(),
                inRun(item, run), duplicate ? batch.getId() : null, duplicate ? batch.getName() : null);
    }
    private UploadResult duplicate(CvImportItem item, Integer companyId) {
        return new UploadResult(itemDto(item, latest(item.getBatch().getId(), companyId), true), true);
    }
    private CvImportErrorCode pdfError(String name, byte[] bytes) {
        if (!name.toLowerCase(Locale.ROOT).endsWith(".pdf") || bytes.length < 5 ||
                !new String(bytes, 0, 5, StandardCharsets.US_ASCII).equals("%PDF-")) return CvImportErrorCode.NOT_PDF;
        try (PDDocument doc = Loader.loadPDF(bytes)) {
            return doc.getNumberOfPages() > properties.getMaxPages() ? CvImportErrorCode.TOO_MANY_PAGES : null;
        } catch (IOException | RuntimeException e) { return CvImportErrorCode.NOT_PDF; }
    }
    private static String sha256(byte[] bytes) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)); }
        catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
}
