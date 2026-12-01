package recruit.demo.dto.admin;

import java.util.List;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

/** Người dùng trong API quản trị (/api/admin/users). */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AdminUserDto {
    private Integer id;
    private String fullName;
    private String email;
    private AccountType accountType;
    /** Tên các vai trò đang gán. */
    private List<String> roles;
    private UserStatus status;
    private boolean emailVerified;
    private String lockedReason;
    private LocalDateTime lockedAt;
    private LocalDateTime createdAt;
}
