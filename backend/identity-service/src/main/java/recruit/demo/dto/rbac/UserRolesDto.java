package recruit.demo.dto.rbac;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/** Vai trò gán được cho một tài khoản và các vai trò đang gán. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class UserRolesDto {
    private List<RoleDto> roles;
    private List<Integer> assignedIds;
}
