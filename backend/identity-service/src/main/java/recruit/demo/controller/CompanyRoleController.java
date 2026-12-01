package recruit.demo.controller;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;
import recruit.demo.service.CompanyRoleService;

import java.util.List;

/** Vai trò của công ty người gọi (specs/012). */
@RestController
@RequestMapping("/api/company/roles")
@RequiredArgsConstructor
public class CompanyRoleController {

    private final CompanyRoleService roles;

    @GetMapping
    @PreAuthorize("hasAnyAuthority('COM_ROLES:VIEW','COM_MEMBERS:VIEW')")
    public BaseResponse<List<RoleDto>> list() {
        return BaseResponse.success(roles.roles());
    }

    @GetMapping("/{id}/matrix")
    @PreAuthorize("hasAuthority('COM_ROLES:VIEW')")
    public BaseResponse<MatrixDto> matrix(@PathVariable Integer id) {
        return BaseResponse.success(roles.matrix(id));
    }

    @GetMapping("/matrix-template")
    @PreAuthorize("hasAuthority('COM_ROLES:EDIT')")
    public BaseResponse<MatrixDto> template() {
        return BaseResponse.success(roles.template());
    }

    @PostMapping
    @PreAuthorize("hasAuthority('COM_ROLES:EDIT')")
    public BaseResponse<RoleDto> create(@Valid @RequestBody RoleRequest request) {
        return BaseResponse.success(roles.create(request));
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_ROLES:EDIT')")
    public BaseResponse<RoleDto> update(@PathVariable Integer id, @Valid @RequestBody RoleRequest request) {
        return BaseResponse.success(roles.update(id, request));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('COM_ROLES:DELETE')")
    public BaseResponse<Void> delete(@PathVariable Integer id) {
        roles.delete(id);
        return BaseResponse.success(null);
    }
}
