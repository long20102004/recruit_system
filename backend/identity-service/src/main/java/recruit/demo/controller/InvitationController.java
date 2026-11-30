package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.auth.AuthResponse;
import recruit.demo.dto.company.InvitationDto;
import recruit.demo.dto.company.InvitationInfoDto;
import recruit.demo.service.AuthService;
import recruit.demo.service.InvitationService;

import java.util.List;

/** Phía người được mời: chỉ thấy lời mời gửi tới đúng email của mình (specs/012). */
@RestController
@RequestMapping("/api/invitations")
@RequiredArgsConstructor
public class InvitationController {

    private final InvitationService invitations;
    private final AuthService auth;

    /** Công khai: người mở liên kết trong email có thể chưa có tài khoản. */
    @GetMapping("/token/{token}")
    public BaseResponse<InvitationInfoDto> byToken(@PathVariable String token) {
        return BaseResponse.success(invitations.byToken(token));
    }

    @GetMapping("/mine")
    @PreAuthorize("isAuthenticated()")
    public BaseResponse<List<InvitationDto>> mine() {
        return BaseResponse.success(invitations.mine());
    }

    /** Trả phiên mới vì loại tài khoản và quyền đã đổi. */
    @PostMapping("/{id}/accept")
    @PreAuthorize("isAuthenticated()")
    public BaseResponse<AuthResponse> accept(@PathVariable Integer id) {
        invitations.accept(id);
        return BaseResponse.success(auth.refreshSession());
    }

    @PostMapping("/{id}/decline")
    @PreAuthorize("isAuthenticated()")
    public BaseResponse<Void> decline(@PathVariable Integer id) {
        invitations.decline(id);
        return BaseResponse.success(null);
    }
}
