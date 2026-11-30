package recruit.demo.controller;

import jakarta.validation.Valid;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.rbac.ActionDto;
import recruit.demo.dto.rbac.ScreenDto;
import recruit.demo.dto.rbac.ScreenRequest;
import recruit.demo.service.RbacAdminService;

/** Màn hình truy cập và danh mục hành động (specs/012). */
@RestController
@RequestMapping("/api/admin/rbac")
@RequiredArgsConstructor
public class RbacScreenController {

    private final RbacAdminService rbac;

    @GetMapping("/actions")
    @PreAuthorize("hasAnyAuthority('SYS_ACTIONS:VIEW', 'SYS_SCREENS:VIEW', 'SYS_ROLES:VIEW')")
    public BaseResponse<List<ActionDto>> actions() {
        return BaseResponse.success(rbac.actions());
    }

    @GetMapping("/screens")
    @PreAuthorize("hasAnyAuthority('SYS_SCREENS:VIEW', 'SYS_MENUS:VIEW')")
    public BaseResponse<List<ScreenDto>> list() {
        return BaseResponse.success(rbac.screens());
    }

    @PostMapping("/screens")
    @PreAuthorize("hasAuthority('SYS_SCREENS:EDIT')")
    public BaseResponse<ScreenDto> create(@Valid @RequestBody ScreenRequest request) {
        return BaseResponse.success(rbac.createScreen(request));
    }

    @PutMapping("/screens/{id}")
    @PreAuthorize("hasAuthority('SYS_SCREENS:EDIT')")
    public BaseResponse<ScreenDto> update(@PathVariable Integer id, @Valid @RequestBody ScreenRequest request) {
        return BaseResponse.success(rbac.updateScreen(id, request));
    }

    @DeleteMapping("/screens/{id}")
    @PreAuthorize("hasAuthority('SYS_SCREENS:DELETE')")
    public BaseResponse<Void> delete(@PathVariable Integer id) {
        rbac.deleteScreen(id);
        return BaseResponse.success(null);
    }
}
