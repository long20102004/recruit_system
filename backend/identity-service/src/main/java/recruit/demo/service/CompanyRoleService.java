package recruit.demo.service;

import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;

import java.util.List;

/** Vai trò của công ty người gọi: vai trò mặc định, hệ thống chỉ xem; vai trò riêng thì thêm, sửa, xoá (specs/012). */
public interface CompanyRoleService {
    List<RoleDto> roles();

    MatrixDto matrix(Integer roleId);

    MatrixDto template();

    RoleDto create(RoleRequest request);

    RoleDto update(Integer roleId, RoleRequest request);

    void delete(Integer roleId);
}
