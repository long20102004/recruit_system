package recruit.demo.dto.company;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

/** Nội dung lời mời mở từ liên kết trong email. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class InvitationInfoDto {
    private String companyName;
    private String email;
    private LocalDateTime expiresAt;
    /** true: email đã có tài khoản (đăng nhập); false: cần đăng ký. */
    private boolean hasAccount;
}
