package recruit.demo.cvimport;

import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import recruit.demo.cvimport.dto.CvImportDtos.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.FileLinkDto;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.dto.MatchingDtos;
import java.util.List;

@RestController
@RequestMapping("/api/cv-imports")
@RequiredArgsConstructor
public class CvImportController {
    private final CvImportService service;
    private final CvImportMatchService matchService;
    private final CvImportResultService resultService;
    private final CvImportCleanup cleanup;

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:DELETE')")
    public ResponseEntity<Void> deleteBatch(@PathVariable Integer id) {
        cleanup.deleteBatch(id);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{id}/items/{itemId}")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:DELETE')")
    public ResponseEntity<Void> deleteItem(@PathVariable Integer id, @PathVariable Integer itemId) {
        cleanup.deleteItem(id, itemId);
        return ResponseEntity.noContent().build();
    }

    @PostMapping
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:EDIT')")
    public ResponseEntity<BaseResponse<BatchDto>> create(@RequestBody CreateRequest request) {
        return ResponseEntity.status(HttpStatus.CREATED).body(BaseResponse.success(service.create(request)));
    }

    @GetMapping
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<PageResponse<BatchDto>> list(@RequestParam(defaultValue = "0") int page,
                                                     @RequestParam(defaultValue = "20") int size) {
        return BaseResponse.success(service.list(Paging.of(page, size, Sort.by(Sort.Direction.DESC, "createdAt", "id"))));
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<BatchDetailDto> detail(@PathVariable Integer id) {
        return BaseResponse.success(service.detail(id));
    }

    @PostMapping("/{id}/files")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:EDIT')")
    public ResponseEntity<BaseResponse<ItemDto>> upload(@PathVariable Integer id, @RequestParam("file") MultipartFile file) {
        UploadResult result = service.upload(id, file);
        return ResponseEntity.status(result.duplicate() ? HttpStatus.OK : HttpStatus.CREATED).body(BaseResponse.success(result.item()));
    }

    @PostMapping("/{id}/items/{itemId}/retry")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:EDIT')")
    public BaseResponse<ItemDto> retry(@PathVariable Integer id, @PathVariable Integer itemId) {
        return BaseResponse.success(service.retry(id, itemId));
    }

    @PostMapping("/{id}/match")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:EDIT')")
    public ResponseEntity<BaseResponse<RunDto>> match(@PathVariable Integer id) {
        return ResponseEntity.accepted().body(BaseResponse.success(matchService.start(id)));
    }

    @GetMapping("/items/{itemId}/file")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<FileLinkDto> file(@PathVariable Integer itemId) {
        return BaseResponse.success(service.file(itemId));
    }

    @GetMapping("/{id}/matches")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<PageResponse<MatchDto>> matches(@PathVariable Integer id,
            @RequestParam(required = false) Integer jobId, @RequestParam(required = false) Integer itemId,
            @RequestParam(required = false) List<String> band, @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {
        return BaseResponse.success(resultService.matches(id, jobId, itemId, band, Paging.of(page, size, Sort.unsorted())));
    }

    @GetMapping("/{id}/matches/summary")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<List<JobSummaryDto>> matchSummary(@PathVariable Integer id) {
        return BaseResponse.success(resultService.matchSummary(id));
    }

    @GetMapping("/matches/{matchId}/explanation")
    @PreAuthorize("hasAuthority('COM_CV_IMPORT:VIEW')")
    public BaseResponse<MatchingDtos.ExplanationResponse> explanation(@PathVariable Integer matchId) {
        return BaseResponse.success(resultService.explanation(matchId));
    }
}
