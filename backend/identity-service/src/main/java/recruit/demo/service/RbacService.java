package recruit.demo.service;

import recruit.demo.enums.AccountType;

import java.util.Collection;
import java.util.List;
import java.util.Map;

/** Quyền hiệu lực của người dùng theo các vai trò được gán (specs/012). */
public interface RbacService {
    /** Ô được cấp dạng "MÀN_HÌNH:HÀNH_ĐỘNG": hợp của mọi vai trò đang hoạt động, đã sắp xếp. */
    List<String> permissionsOf(Integer userId);

    /** Mã các vai trò đang hoạt động của người dùng. */
    List<String> roleCodesOf(Integer userId);

    /** Tên vai trò đang hoạt động theo từng người dùng. */
    Map<Integer, List<String>> roleNamesOf(Collection<Integer> userIds);

    /**
     * Khoá dòng và trả id các SUPER_ADMIN đang hoạt động. Gọi trong giao dịch trước khi khoá / tạo quản trị viên để hai
     * người thao tác cùng lúc không làm mất quản trị viên cuối cùng.
     */
    List<Integer> lockActiveSuperAdmins();

    /** Gán vai trò mặc định của loại tài khoản (CANDIDATE, ADMIN công ty…); 409 nếu vai trò đó đã bị xoá. */
    void assignDefaultRole(Integer userId, AccountType accountType);
}
