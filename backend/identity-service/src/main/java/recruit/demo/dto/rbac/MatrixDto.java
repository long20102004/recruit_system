package recruit.demo.dto.rbac;

import java.util.List;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Ma trận của một vai trò: mọi màn hình trong khu và các ô đã cấp. role null: khung trống để tạo vai trò mới. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MatrixDto {
    private RoleDto role;
    private List<MenuDto> menus;
    private List<ScreenDto> screens;
    private List<MatrixRowDto> rows;
}
