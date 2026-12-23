package recruit.demo.controller;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.JobDtos;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.service.JobService;

import java.math.BigDecimal;

@RestController
@RequestMapping("/api/jobs")
@RequiredArgsConstructor
public class JobsController {

    private final JobService jobService;

    @GetMapping
    public BaseResponse<PageResponse<JobDtos.JobResponse>> list(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String location,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) BigDecimal minSalary,
            @RequestParam(required = false) String level,
            @RequestParam(required = false) String workType,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        String cityOrLocation = city != null ? city : location;
        return BaseResponse.success(jobService.list(keyword, cityOrLocation, status, minSalary, level, workType,
                Paging.of(page, size)));
    }

    @GetMapping("/filters")
    public BaseResponse<JobDtos.JobFilters> filters() {
        return BaseResponse.success(jobService.filters());
    }

    @GetMapping("/moderation")
    @PreAuthorize("hasAuthority('SYS_JOBS:VIEW')")
    public BaseResponse<PageResponse<JobDtos.ModeratedJob>> moderation(
            @RequestParam(defaultValue = "0") int page, @RequestParam(defaultValue = "20") int size) {
        return BaseResponse.success(jobService.moderationJobs(Paging.of(page, size)));
    }

    @PutMapping("/moderation/{id}/lock")
    @PreAuthorize("hasAuthority('SYS_JOBS:EDIT')")
    public JobDtos.ModeratedJob lock(@PathVariable Integer id, @Valid @RequestBody JobDtos.LockRequest request) {
        return jobService.moderate(id, request);
    }

    @DeleteMapping("/moderation/{id}/lock")
    @PreAuthorize("hasAuthority('SYS_JOBS:EDIT')")
    public JobDtos.ModeratedJob unlock(@PathVariable Integer id) {
        return jobService.moderate(id, null);
    }

    @GetMapping("/mine")
    @PreAuthorize("hasAnyAuthority('COM_JOBS:VIEW', 'COM_HOME:VIEW', 'COM_MATCHING:VIEW')")
    public BaseResponse<PageResponse<JobDtos.JobResponse>> myJobs(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String keyword,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return BaseResponse.success(jobService.myJobs(status, keyword, Paging.of(page, size)));
    }

    @GetMapping("/mine/counts")
    @PreAuthorize("hasAnyAuthority('COM_JOBS:VIEW', 'COM_HOME:VIEW', 'COM_MATCHING:VIEW')")
    public BaseResponse<java.util.Map<String, Long>> myJobCounts(@RequestParam(required = false) String keyword) {
        return BaseResponse.success(jobService.myJobCounts(keyword));
    }

    @GetMapping("/{id}/similar")
    @PreAuthorize("isAuthenticated()")
    public java.util.List<JobDtos.JobResponse> similar(@PathVariable Integer id) {
        return jobService.similar(id);
    }

    @GetMapping("/{id}")
    public JobDtos.JobResponse get(@PathVariable Integer id) {
        return jobService.getById(id);
    }

    @GetMapping("/mine/{id}")
    @PreAuthorize("hasAuthority('COM_JOBS:VIEW')")
    public JobDtos.JobResponse getOwn(@PathVariable Integer id) {
        return jobService.getOwn(id);
    }

    @PostMapping
    @PreAuthorize("hasAuthority('COM_JOBS:EDIT')")
    public JobDtos.JobResponse create(@Valid @RequestBody JobDtos.CreateJobRequest request) {
        return jobService.create(request);
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_JOBS:EDIT')")
    public JobDtos.JobResponse update(@PathVariable Integer id,
                                      @Valid @RequestBody JobDtos.UpdateJobRequest request) {
        return jobService.update(id, request);
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_JOBS:DELETE')")
    public ResponseEntity<Void> delete(@PathVariable Integer id) {
        jobService.delete(id);
        return ResponseEntity.noContent().build();
    }

    @PatchMapping("/{id}/status")
    @PreAuthorize("hasAuthority('COM_JOBS:EDIT')")
    public JobDtos.JobResponse updateStatus(@PathVariable Integer id,
                                            @Valid @RequestBody JobDtos.UpdateJobStatusRequest request) {
        return jobService.updateStatus(id, request.status());
    }

    @PostMapping("/{id}/renew")
    @PreAuthorize("hasAuthority('COM_JOBS:EDIT')")
    public JobDtos.JobResponse renew(@PathVariable Integer id,
                                     @RequestBody(required = false) JobDtos.RenewJobRequest request) {
        return jobService.renew(id, request != null ? request.deadline() : null);
    }
}
