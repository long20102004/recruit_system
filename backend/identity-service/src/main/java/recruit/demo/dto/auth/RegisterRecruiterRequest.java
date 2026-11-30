package recruit.demo.dto.auth;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Đăng ký tài khoản nhà tuyển dụng kèm thông tin công ty (specs/013). */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class RegisterRecruiterRequest {
    @NotBlank(message = "Nhập họ tên")
    @Size(max = 100, message = "Họ tên tối đa 100 ký tự")
    private String fullName;
    @NotBlank
    @Email(message = "Email không hợp lệ")
    @Size(max = 255)
    private String email;
    @NotBlank
    @Pattern(regexp = PasswordPolicy.PATTERN, message = PasswordPolicy.MESSAGE)
    private String password;
    @NotNull
    @Valid
    private CompanyInfoRequest company;
}
