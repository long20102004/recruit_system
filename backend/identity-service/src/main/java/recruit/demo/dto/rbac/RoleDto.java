package recruit.demo.dto.rbac;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import recruit.demo.enums.AccountType;

/** Vai trò. scope DEFAULT: cấp tự động theo loại tài khoản; SYSTEM: dùng chung cho mọi công ty. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class RoleDto {
    private Integer id;
    private String code;
    private String name;
    private String description;
    private String scope;
    private AccountType portal;
    private String status;
    /** Số tài khoản đang được gán. */
    private long userCount;
    /** false: SUPER_ADMIN, chỉ sửa được. */
    private boolean deletable;
}
