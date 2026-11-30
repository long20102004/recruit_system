package recruit.demo.dto.admin;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Tạo quản trị viên nền tảng; mật khẩu do người đó tự đặt qua liên kết gửi tới email. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CreateAdminRequest {
    @NotBlank(message = "Nhập họ tên")
    @Size(max = 255)
    private String fullName;
    @NotBlank(message = "Nhập email")
    @Email(message = "Email không hợp lệ")
    @Size(max = 255)
    private String email;
}
