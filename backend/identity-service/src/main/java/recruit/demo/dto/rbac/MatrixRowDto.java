package recruit.demo.dto.rbac;

import jakarta.validation.constraints.NotNull;
import java.util.List;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Hành động được cấp trên một màn hình. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MatrixRowDto {
    @NotNull
    private Integer screenId;
    @NotNull
    private List<@NotNull String> actions;
}
