package recruit.demo.service;

import recruit.demo.dto.company.InvitationDto;
import recruit.demo.dto.company.InvitationInfoDto;
import recruit.demo.dto.company.InviteRequest;

import java.util.List;
import java.util.Optional;

/** Lời mời vào công ty, kiểu mời vào repo GitHub (specs/012 Q3). */
public interface InvitationService {
    List<InvitationDto> listOfCompany();

    InvitationDto invite(InviteRequest request);

    InvitationDto resend(Integer id);

    void revoke(Integer id);

    /** Lời mời còn hiệu lực gửi tới email của người gọi. */
    List<InvitationDto> mine();

    void accept(Integer id);

    void decline(Integer id);

    InvitationInfoDto byToken(String token);

    /** Email được mời nếu token còn hiệu lực. */
    Optional<String> emailOfToken(String token);
}
