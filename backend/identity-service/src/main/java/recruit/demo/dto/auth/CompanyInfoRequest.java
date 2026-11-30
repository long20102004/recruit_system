package recruit.demo.dto.auth;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/** Thông tin công ty khi đăng ký nhà tuyển dụng (specs/013). */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class CompanyInfoRequest {
    @NotBlank(message = "Nhập tên công ty")
    @Size(max = 255)
    private String companyName;
    @NotBlank(message = "Nhập số điện thoại")
    @Pattern(regexp = "^\\+?[0-9 .-]{8,20}$", message = "Số điện thoại không hợp lệ")
    private String phone;
    @NotNull(message = "Chọn mô hình hoạt động")
    @Pattern(regexp = "IN_HOUSE|AGENCY", message = "Mô hình hoạt động không hợp lệ")
    private String businessModel;
    @Size(max = 80)
    private String companySize;
    @Size(max = 120)
    private String industry;
    @Size(max = 255)
    @Pattern(regexp = "^$|^https?://\\S+$", message = "Website phải bắt đầu bằng http:// hoặc https://")
    private String website;
    @Size(max = 5000)
    private String description;
    @AssertTrue(message = "Bạn cần đồng ý với điều khoản sử dụng và chính sách bảo mật")
    private boolean termsAccepted;
}
