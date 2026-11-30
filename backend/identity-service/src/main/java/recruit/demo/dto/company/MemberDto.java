package recruit.demo.dto.company;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import recruit.demo.enums.UserStatus;

import java.util.List;

/** Thành viên công ty và các vai trò đang gán. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MemberDto {
    private Integer id;
    private String fullName;
    private String email;
    private UserStatus status;
    private boolean admin;
    /** Chính người đang xem. */
    private boolean self;
    private List<RoleRefDto> roles;
}
