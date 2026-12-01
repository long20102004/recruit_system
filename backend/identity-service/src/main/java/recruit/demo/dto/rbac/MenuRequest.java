package recruit.demo.dto.rbac;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import recruit.demo.enums.AccountType;

/** Tạo / sửa mục menu; portal chỉ dùng khi tạo. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MenuRequest {
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "[A-Z0-9_]+", message = "Mã chỉ gồm chữ hoa, số và gạch dưới")
    private String code;
    @NotBlank
    @Size(max = 150)
    private String name;
    private Integer parentId;
    @NotNull
    private AccountType portal;
    @Size(max = 50)
    private String icon;
    private int sortOrder;
    private boolean visible;
    private Integer screenId;
    @Size(max = 190)
    @Pattern(regexp = "/[A-Za-z0-9/:_-]*", message = "Đường dẫn không hợp lệ")
    private String linkPath;
}
