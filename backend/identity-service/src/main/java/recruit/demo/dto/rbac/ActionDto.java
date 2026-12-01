package recruit.demo.dto.rbac;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Loại hành động cố định (VIEW, EDIT, DELETE). */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ActionDto {
    private String code;
    private String name;
}
