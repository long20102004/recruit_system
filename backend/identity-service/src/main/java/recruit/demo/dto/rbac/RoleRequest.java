package recruit.demo.dto.rbac;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/** Tạo / sửa vai trò cùng ma trận; code chỉ dùng khi tạo. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class RoleRequest {
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "[A-Z][A-Z0-9_]*", message = "Mã chỉ gồm chữ hoa, số và gạch dưới")
    private String code;
    @NotBlank
    @Size(max = 100)
    private String name;
    @Size(max = 255)
    private String description;
    @NotBlank
    @Pattern(regexp = "ACTIVE|HIDDEN", message = "Trạng thái không hợp lệ")
    private String status;
    /** Ma trận đầy đủ, thay toàn bộ ma trận cũ. */
    @NotNull
    @Valid
    private List<@NotNull MatrixRowDto> rows;
}
