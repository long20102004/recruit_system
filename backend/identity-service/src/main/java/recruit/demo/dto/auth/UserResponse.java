package recruit.demo.dto.auth;

import recruit.demo.enums.AccountType;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/** permissions: ô được cấp dạng "MÀN_HÌNH:HÀNH_ĐỘNG" (specs/012), FE dùng để chặn route / ẩn nút. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class UserResponse {
    private Integer id;
    private String fullName;
    private String email;
    private AccountType accountType;
    private boolean roleChosen;
    /** Mã các vai trò được gán. */
    private List<String> roles;
    private List<String> permissions;
    /** null: chưa thuộc công ty nào. */
    private Integer companyId;
}
