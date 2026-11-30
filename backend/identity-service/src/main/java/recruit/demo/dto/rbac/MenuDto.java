package recruit.demo.dto.rbac;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import recruit.demo.enums.AccountType;

/** Mục menu. Không có screenId lẫn linkPath: nhóm. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class MenuDto {
    private Integer id;
    private String code;
    private String name;
    private Integer parentId;
    private AccountType portal;
    private String position;
    private String icon;
    private int sortOrder;
    private boolean visible;
    private Integer screenId;
    private String screenCode;
    private String linkPath;
    /** Đường dẫn mở khi bấm: route VIEW đầu tiên của màn hình, hoặc linkPath. */
    private String path;
}
