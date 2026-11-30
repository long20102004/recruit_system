package recruit.demo.dto.company;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.List;

/** Lời mời vào công ty. status: PENDING, EXPIRED (chờ nhưng quá hạn), ACCEPTED, DECLINED, REVOKED. */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class InvitationDto {
    private Integer id;
    private String companyName;
    private String email;
    private String status;
    private String invitedByName;
    private LocalDateTime createdAt;
    private LocalDateTime expiresAt;
    private List<RoleRefDto> roles;
}
