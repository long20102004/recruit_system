package recruit.demo.dto.rbac;

import java.util.List;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import recruit.demo.enums.AccountType;

/** Màn hình truy cập. builtIn: code đang dùng nên không xoá, không bỏ hành động được. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ScreenDto {
    private Integer id;
    private String code;
    private String name;
    private AccountType portal;
    private boolean builtIn;
    private boolean active;
    private int sortOrder;
    private List<String> actions;
    private List<ScreenRouteDto> routes;
}
