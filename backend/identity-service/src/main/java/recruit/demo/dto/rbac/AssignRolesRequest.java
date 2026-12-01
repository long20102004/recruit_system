package recruit.demo.dto.rbac;

import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/** Tập vai trò mới của tài khoản, thay toàn bộ tập cũ. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AssignRolesRequest {
    @NotEmpty(message = "Chọn ít nhất một vai trò")
    private List<@NotNull Integer> roleIds;
}
