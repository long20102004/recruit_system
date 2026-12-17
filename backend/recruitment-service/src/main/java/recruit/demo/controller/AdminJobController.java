package recruit.demo.controller;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.JobDtos;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.service.JobService;

import java.util.Map;
import java.util.List;

@RestController
@RequestMapping("/api/admin/jobs")
@RequiredArgsConstructor
public class AdminJobController {

    private final JobService jobService;

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_JOBS:VIEW')")
    public BaseResponse<PageResponse<JobDtos.JobResponse>> list(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) Integer companyId,
            @RequestParam(required = false) String keyword,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return BaseResponse.success(jobService.adminList(status, companyId, keyword, Paging.of(page, size)));
    }

    @GetMapping("/counts")
    @PreAuthorize("hasAuthority('SYS_JOBS:VIEW')")
    public BaseResponse<Map<String, Long>> counts(@RequestParam(required = false) Integer companyId,
                                                   @RequestParam(required = false) String keyword) {
        return BaseResponse.success(jobService.adminCounts(companyId, keyword));
    }

    @GetMapping("/company-options")
    @PreAuthorize("hasAuthority('SYS_JOBS:VIEW')")
    public BaseResponse<List<Map<String, Object>>> companyOptions() {
        return BaseResponse.success(jobService.adminCompanyOptions());
    }

    @GetMapping("/locks")
    @PreAuthorize("hasAuthority('SYS_JOBS:VIEW')")
    public BaseResponse<Map<Integer, JobDtos.JobLockStateDto>> lockStates() {
        return BaseResponse.success(jobService.adminLockStates());
    }

    @PostMapping("/{id}/lock")
    @PreAuthorize("hasAuthority('SYS_JOBS:EDIT')")
    public BaseResponse<JobDtos.JobLockStateDto> lock(@PathVariable Integer id,
                                                      @Valid @RequestBody JobDtos.AdminLockJobRequest request) {
        return BaseResponse.success(jobService.lockJob(id, request.reason(), request.note()));
    }

    @PostMapping("/{id}/unlock")
    @PreAuthorize("hasAuthority('SYS_JOBS:EDIT')")
    public BaseResponse<Void> unlock(@PathVariable Integer id) {
        jobService.unlockJob(id);
        return BaseResponse.success(null);
    }
}
