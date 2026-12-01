package recruit.demo.dto.auth;

import jakarta.validation.constraints.NotNull;
import recruit.demo.enums.AccountType;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ChooseRoleRequest {
    @NotNull
    private AccountType accountType;
    /** Bắt buộc khi chọn COMPANY. */
    @jakarta.validation.Valid
    private CompanyInfoRequest company;
}
