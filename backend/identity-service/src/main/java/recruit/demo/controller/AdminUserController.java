package recruit.demo.controller;

import recruit.demo.dto.admin.CreateAdminRequest;
import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.UserRolesDto;
import recruit.demo.service.RbacAdminService;
import recruit.demo.dto.admin.AdminUserDto;
import recruit.demo.dto.admin.LockRequest;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import recruit.demo.dto.BaseResponse;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.PageResponse;
import recruit.demo.enums.UserStatus;
import recruit.demo.service.AdminUserService;

@RestController
@RequestMapping("/api/admin/users")
@RequiredArgsConstructor
public class AdminUserController {

    private final AdminUserService adminUserService;
    private final RbacAdminService rbac;

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_USERS:VIEW')")
    public BaseResponse<PageResponse<AdminUserDto>> list(@RequestParam(required = false) String q,
                                           @RequestParam(required = false) UserStatus status,
                                           @RequestParam(defaultValue = "0") int page,
                                           @RequestParam(defaultValue = "20") int size) {
        return BaseResponse.success(adminUserService.list(q, status, page, size));
    }

    @PatchMapping("/{id}/lock")
    @PreAuthorize("hasAuthority('SYS_USERS:EDIT')")
    public BaseResponse<AdminUserDto> lock(@PathVariable Integer id, @Valid @RequestBody LockRequest request) {
        return BaseResponse.success(adminUserService.lock(id, request.getReason()));
    }

    @PatchMapping("/{id}/unlock")
    @PreAuthorize("hasAuthority('SYS_USERS:EDIT')")
    public BaseResponse<AdminUserDto> unlock(@PathVariable Integer id) {
        return BaseResponse.success(adminUserService.unlock(id));
    }

    @PostMapping("/{id}/reset-password")
    @PreAuthorize("hasAuthority('SYS_USERS:EDIT')")
    public BaseResponse<Void> resetPassword(@PathVariable Integer id) {
        adminUserService.sendPasswordReset(id);
        return BaseResponse.success(null);
    }

    @GetMapping("/{id}/roles")
    @PreAuthorize("hasAuthority('SYS_USERS:VIEW')")
    public BaseResponse<UserRolesDto> roles(@PathVariable Integer id) {
        return BaseResponse.success(rbac.userRoles(id));
    }

    @PutMapping("/{id}/roles")
    @PreAuthorize("hasAuthority('SYS_USERS:EDIT')")
    public BaseResponse<UserRolesDto> assignRoles(@PathVariable Integer id, @Valid @RequestBody AssignRolesRequest request) {
        return BaseResponse.success(rbac.assignRoles(id, request));
    }

    /** Service còn yêu cầu người gọi là SUPER_ADMIN. */
    @PostMapping("/admins")
    @PreAuthorize("hasAuthority('SYS_USERS:EDIT')")
    public BaseResponse<AdminUserDto> createAdmin(@Valid @RequestBody CreateAdminRequest request) {
        return BaseResponse.success(adminUserService.createAdmin(request));
    }
}
