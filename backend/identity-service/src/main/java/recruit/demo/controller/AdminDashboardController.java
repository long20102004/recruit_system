package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.ServiceDtos.AuditLogCreateRequest;
import recruit.demo.dto.admin.AdminDashboardDtos.AdminActivityLogDto;
import recruit.demo.dto.admin.AdminDashboardDtos.AdminDashboardResponse;
import recruit.demo.service.AdminDashboardService;

@RestController
@RequestMapping("/api/admin")
@RequiredArgsConstructor
public class AdminDashboardController {

    private final AdminDashboardService dashboardService;

    @GetMapping("/dashboard")
    @PreAuthorize("hasAuthority('SYS_HOME:VIEW')")
    public BaseResponse<AdminDashboardResponse> dashboard() {
        return BaseResponse.success(dashboardService.getDashboard());
    }

    @PostMapping("/audit-logs")
    @PreAuthorize("hasAnyAuthority('SYS_COMPANIES:EDIT', 'SYS_JOBS:EDIT')")
    public BaseResponse<AdminActivityLogDto> recordAudit(@RequestBody AuditLogCreateRequest request) {
        return BaseResponse.success(dashboardService.recordAuditLog(request));
    }
}
