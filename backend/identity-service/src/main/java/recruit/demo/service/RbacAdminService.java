package recruit.demo.service;

import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.UserRolesDto;
import recruit.demo.dto.rbac.ActionDto;
import recruit.demo.dto.rbac.MatrixDto;
import recruit.demo.dto.rbac.MatrixRowDto;
import recruit.demo.dto.rbac.MenuDto;
import recruit.demo.dto.rbac.MenuRequest;
import recruit.demo.dto.rbac.RoleDto;
import recruit.demo.dto.rbac.RoleRequest;
import recruit.demo.dto.rbac.ScreenDto;
import recruit.demo.dto.rbac.ScreenRequest;

import java.util.List;

/** Quản trị menu, màn hình, vai trò hệ thống và ma trận (specs/012). Mọi thay đổi có hiệu lực ngay và ghi nhật ký. */
public interface RbacAdminService {
    List<ActionDto> actions();

    List<ScreenDto> screens();

    ScreenDto createScreen(ScreenRequest request);

    ScreenDto updateScreen(Integer id, ScreenRequest request);

    void deleteScreen(Integer id);

    List<MenuDto> menus();

    /** Menu của người dùng: đúng khu, đang hiện, có quyền VIEW; nhóm rỗng bị bỏ. */
    List<MenuDto> menusOf(Integer userId);

    MenuDto createMenu(MenuRequest request);

    MenuDto updateMenu(Integer id, MenuRequest request);

    void deleteMenu(Integer id);

    /** Vai trò mặc định và vai trò hệ thống (không gồm vai trò riêng của công ty). */
    List<RoleDto> roles();

    RoleDto createRole(RoleRequest request);

    RoleDto updateRole(Integer id, RoleRequest request);

    void deleteRole(Integer id);

    MatrixDto matrix(Integer roleId);

    /** Khung ma trận trống của khu công ty, dùng khi tạo vai trò hệ thống. */
    MatrixDto matrixTemplate();

    /** Ma trận của một vai trò đã lấy được (dùng cho cả vai trò công ty). */
    MatrixDto matrixOf(RoleDto role);

    /** Kiểm tra và thay toàn bộ ma trận của vai trò. */
    void saveMatrix(RoleDto role, List<MatrixRowDto> rows);

    /** Vai trò gán được cho tài khoản (đúng khu, dùng chung hoặc của công ty người đó) và vai trò đang gán. */
    UserRolesDto userRoles(Integer userId);

    UserRolesDto assignRoles(Integer userId, AssignRolesRequest request);
}
