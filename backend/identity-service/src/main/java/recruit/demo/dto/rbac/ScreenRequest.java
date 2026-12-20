package recruit.demo.dto.rbac;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Tạo / sửa màn hình; code và portal chỉ dùng khi tạo. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ScreenRequest {
    @NotBlank
    @Size(max = 64)
    @Pattern(regexp = "(CAN|COM|SYS)_[A-Z0-9_]+", message = "Mã gồm chữ hoa, số, gạch dưới và bắt đầu bằng CAN_, COM_ hoặc SYS_")
    private String code;
    @NotBlank
    @Size(max = 150)
    private String name;
    private boolean active;
    private int sortOrder;
    @NotNull
    private List<@NotNull String> actions;
    @NotNull
    @Valid
    private List<@NotNull ScreenRouteDto> routes;
}
