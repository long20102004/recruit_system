package recruit.demo.controller;

import recruit.demo.dto.FileLinkDto;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.dto.CompanyDtos.*;
import recruit.demo.service.CompanyService;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/admin/companies")
@RequiredArgsConstructor
public class AdminCompanyController {

    private final CompanyService companyService;

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_COMPANIES:VIEW')")
    public BaseResponse<PageResponse<CompanyDto>> list(
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String q,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) String industry,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return BaseResponse.success(companyService.listAdmin(status, q, city, industry, Paging.of(page, size)));
    }

    @GetMapping("/counts")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:VIEW')")
    public BaseResponse<Map<String, Long>> counts(@RequestParam(required = false) String q) {
        return BaseResponse.success(companyService.adminCounts(q));
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:VIEW')")
    public BaseResponse<CompanyDto> get(@PathVariable Integer id) {
        return BaseResponse.success(companyService.getAdmin(id));
    }

    @PostMapping("/{id}/approve")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:EDIT')")
    public BaseResponse<CompanyDto> approve(@PathVariable Integer id) {
        return BaseResponse.success(companyService.approve(id));
    }

    @PostMapping("/{id}/reject")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:EDIT')")
    public BaseResponse<CompanyDto> reject(@PathVariable Integer id, @Valid @RequestBody RejectCompanyRequest request) {
        return BaseResponse.success(companyService.reject(id, request.reason()));
    }

    @PostMapping("/{id}/lock")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:EDIT')")
    public BaseResponse<CompanyDto> lock(@PathVariable Integer id, @RequestBody(required = false) LockCompanyRequest request) {
        return BaseResponse.success(companyService.lock(id, request != null ? request.reason() : null));
    }

    @PostMapping("/{id}/unlock")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:EDIT')")
    public BaseResponse<CompanyDto> unlock(@PathVariable Integer id) {
        return BaseResponse.success(companyService.unlock(id));
    }

    @GetMapping("/{id}/license")
    @PreAuthorize("hasAuthority('SYS_COMPANIES:VIEW')")
    public BaseResponse<FileLinkDto> downloadLicense(@PathVariable Integer id) {
        return BaseResponse.success(companyService.licenseLink(id));
    }
}
