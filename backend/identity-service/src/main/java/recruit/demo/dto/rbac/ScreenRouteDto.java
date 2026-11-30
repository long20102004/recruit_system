package recruit.demo.dto.rbac;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Route FE thuộc màn hình và hành động cần có để mở. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ScreenRouteDto {
    @NotBlank
    @Size(max = 190)
    @Pattern(regexp = "/[A-Za-z0-9/:_-]*", message = "Đường dẫn không hợp lệ")
    private String path;
    @NotBlank
    private String action;
}
