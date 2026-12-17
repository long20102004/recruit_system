package recruit.demo.controller;

import recruit.demo.dto.FileLinkDto;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.ApplicationDtos.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.service.ApplicationService;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/applications")
@RequiredArgsConstructor
public class ApplicationsController {

    private final ApplicationService applicationService;

    @PostMapping("/jobs/{jobId}")
    @PreAuthorize("hasAuthority('CAN_APPLICATIONS:EDIT')")
    public ApplicationResponse apply(@PathVariable Integer jobId,
                                     @RequestBody(required = false) ApplyRequest request) {
        return applicationService.apply(jobId, request);
    }

    @GetMapping("/mine")
    @PreAuthorize("hasAnyAuthority('CAN_APPLICATIONS:VIEW', 'CAN_HOME:VIEW')")
    public BaseResponse<PageResponse<ApplicationResponse>> myApplications(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String sort,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return BaseResponse.success(applicationService.myApplications(status, sort, Paging.of(page, size)));
    }

    @GetMapping("/mine/counts")
    @PreAuthorize("hasAnyAuthority('CAN_APPLICATIONS:VIEW', 'CAN_HOME:VIEW')")
    public BaseResponse<Map<String, Long>> myCounts() {
        return BaseResponse.success(applicationService.myApplicationCounts());
    }

    @GetMapping("/recruiter")
    @PreAuthorize("hasAnyAuthority('COM_APPLICATIONS:VIEW', 'COM_HOME:VIEW', 'COM_JOBS:VIEW', 'COM_INTERVIEW_RESULTS:VIEW')")
    public BaseResponse<PageResponse<ApplicationResponse>> recruiterApplications(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) Integer jobId,
            @RequestParam(required = false) Integer minMatchScore,
            @RequestParam(defaultValue = "false") boolean rank,
            @RequestParam(defaultValue = "false") boolean resultsOnly,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        return BaseResponse.success(applicationService.recruiterApplications(
                status, jobId, minMatchScore, Paging.of(page, size), rank, resultsOnly));
    }

    @GetMapping("/recruiter/{id}")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:VIEW')")
    public ApplicationResponse recruiterApplication(@PathVariable Integer id) {
        return applicationService.recruiterApplication(id);
    }

    @GetMapping("/recruiter/{id}/review")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:VIEW')")
    public ReviewDetails review(@PathVariable Integer id) {
        return applicationService.review(id);
    }

    @PutMapping("/recruiter/{id}/review")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
    @ResponseStatus(org.springframework.http.HttpStatus.NO_CONTENT)
    public void updateReview(@PathVariable Integer id, @Valid @RequestBody ReviewRequest request) {
        applicationService.updateReview(id, request);
    }

    @GetMapping("/recruiter/{id}/interview")
    @PreAuthorize("hasAnyAuthority('COM_APPLICATIONS:VIEW', 'COM_INTERVIEW_RESULTS:VIEW')")
    public BaseResponse<recruit.demo.dto.ServiceDtos.InterviewResult> latestInterview(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.latestInterview(id));
    }

    @GetMapping("/recruiter/{id}/matching")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:VIEW')")
    public BaseResponse<ApplicationMatch> applicationMatch(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.applicationMatch(id));
    }

    @PatchMapping("/recruiter/{id}/status")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
    public ApplicationResponse updateRecruiterStatus(@PathVariable Integer id,
                                                      @Valid @RequestBody UpdateStatusRequest request) {
        return applicationService.updateRecruiterStatus(id, request.status());
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAnyAuthority('COM_APPLICATIONS:VIEW', 'CAN_APPLICATIONS:VIEW')")
    public BaseResponse<ApplicationDetailResponse> detail(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.getDetail(id));
    }

    @PatchMapping("/{id}/status")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
    public BaseResponse<ApplicationDetailResponse> updateStatus(@PathVariable Integer id,
                                                                @Valid @RequestBody UpdateApplicationStatusRequest request) {
        return BaseResponse.success(applicationService.updateStatus(id, request.status(), request.note()));
    }

    @PatchMapping("/bulk-status")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
    public BaseResponse<List<ApplicationResponse>> bulkUpdateStatus(@Valid @RequestBody BulkUpdateStatusRequest request) {
        return BaseResponse.success(applicationService.bulkUpdateStatus(request.applicationIds(), request.status(), request.note()));
    }

    @PostMapping("/{id}/withdraw")
    @PreAuthorize("hasAuthority('CAN_APPLICATIONS:DELETE')")
    public BaseResponse<ApplicationDetailResponse> withdraw(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.withdraw(id));
    }

    @PutMapping("/{id}/note")
    @PreAuthorize("hasAuthority('COM_APPLICATIONS:EDIT')")
    public BaseResponse<ApplicationDetailResponse> saveNote(@PathVariable Integer id,
                                                            @Valid @RequestBody UpdateApplicationNoteRequest request) {
        return BaseResponse.success(applicationService.saveNote(id, request.rating(), request.internalNote()));
    }

    @GetMapping("/{id}/history")
    @PreAuthorize("hasAnyAuthority('COM_APPLICATIONS:VIEW', 'CAN_APPLICATIONS:VIEW')")
    public BaseResponse<List<ApplicationHistoryDto>> history(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.history(id));
    }

    @GetMapping("/{id}/cv-file")
    @PreAuthorize("hasAnyAuthority('COM_APPLICATIONS:VIEW', 'CAN_APPLICATIONS:VIEW')")
    public BaseResponse<FileLinkDto> downloadCvFile(@PathVariable Integer id) {
        return BaseResponse.success(applicationService.loadCvFile(id));
    }
}
