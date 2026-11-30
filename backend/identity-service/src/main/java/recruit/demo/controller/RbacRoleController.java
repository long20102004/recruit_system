package recruit.demo.controller;

import jakarta.validation.Valid;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;
import recruit.demo.service.RbacAdminService;

/** Vai trò mặc định, vai trò hệ thống và ma trận (specs/012). */
@RestController
@RequestMapping("/api/admin/rbac/roles")
@RequiredArgsConstructor
public class RbacRoleController {

    private final RbacAdminService rbac;

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_ROLES:VIEW')")
    public BaseResponse<List<RoleDto>> list() {
        return BaseResponse.success(rbac.roles());
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SYS_ROLES:EDIT')")
    public BaseResponse<RoleDto> create(@Valid @RequestBody RoleRequest request) {
        return BaseResponse.success(rbac.createRole(request));
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_ROLES:EDIT')")
    public BaseResponse<RoleDto> update(@PathVariable Integer id, @Valid @RequestBody RoleRequest request) {
        return BaseResponse.success(rbac.updateRole(id, request));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_ROLES:DELETE')")
    public BaseResponse<Void> delete(@PathVariable Integer id) {
        rbac.deleteRole(id);
        return BaseResponse.success(null);
    }

    @GetMapping("/{id}/matrix")
    @PreAuthorize("hasAuthority('SYS_ROLES:VIEW')")
    public BaseResponse<MatrixDto> matrix(@PathVariable Integer id) {
        return BaseResponse.success(rbac.matrix(id));
    }

    @GetMapping("/matrix-template")
    @PreAuthorize("hasAuthority('SYS_ROLES:EDIT')")
    public BaseResponse<MatrixDto> matrixTemplate() {
        return BaseResponse.success(rbac.matrixTemplate());
    }
}
