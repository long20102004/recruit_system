package recruit.demo.controller;

import jakarta.validation.Valid;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.rbac.MenuDto;
import recruit.demo.dto.rbac.MenuRequest;
import recruit.demo.service.RbacAdminService;

/** Cây menu của ba khu (specs/012). */
@RestController
@RequestMapping("/api/admin/rbac/menus")
@RequiredArgsConstructor
public class RbacMenuController {

    private final RbacAdminService rbac;

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_MENUS:VIEW')")
    public BaseResponse<List<MenuDto>> list() {
        return BaseResponse.success(rbac.menus());
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SYS_MENUS:EDIT')")
    public BaseResponse<MenuDto> create(@Valid @RequestBody MenuRequest request) {
        return BaseResponse.success(rbac.createMenu(request));
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_MENUS:EDIT')")
    public BaseResponse<MenuDto> update(@PathVariable Integer id, @Valid @RequestBody MenuRequest request) {
        return BaseResponse.success(rbac.updateMenu(id, request));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_MENUS:DELETE')")
    public BaseResponse<Void> delete(@PathVariable Integer id) {
        rbac.deleteMenu(id);
        return BaseResponse.success(null);
    }
}
