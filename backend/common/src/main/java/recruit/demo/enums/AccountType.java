package recruit.demo.enums;

/**
 * Loại tài khoản, quyết định khu giao diện và khu màn hình được cấp quyền (specs/012). Không phải vai trò: quyền lấy từ
 * các vai trò được gán (bảng user_roles).
 */
public enum AccountType {
    CANDIDATE,
    /** Chủ công ty và nhân sự công ty. */
    COMPANY,
    /** Quản trị nền tảng. */
    SYSTEM
}
