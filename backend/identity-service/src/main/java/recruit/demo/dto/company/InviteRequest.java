package recruit.demo.dto.company;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class InviteRequest {
    @NotBlank(message = "Nhập email")
    @Email(message = "Email không hợp lệ")
    @Size(max = 255)
    private String email;
    @NotEmpty(message = "Chọn ít nhất một vai trò")
    private List<@NotNull Integer> roleIds;
}
