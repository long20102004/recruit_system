package recruit.demo.controller;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.company.InvitationDto;
import recruit.demo.dto.company.InviteRequest;
import recruit.demo.dto.company.MemberDto;
import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.UserRolesDto;
import recruit.demo.service.CompanyMemberService;
import recruit.demo.service.InvitationService;

import java.util.List;

/** Thành viên và lời mời của công ty người gọi (specs/012). */
@RestController
@RequestMapping("/api/company")
@RequiredArgsConstructor
public class CompanyMemberController {

    private final CompanyMemberService members;
    private final InvitationService invitations;

    @GetMapping("/members")
    @PreAuthorize("hasAuthority('COM_MEMBERS:VIEW')")
    public BaseResponse<List<MemberDto>> list() {
        return BaseResponse.success(members.members());
    }

    @GetMapping("/members/{userId}/roles")
    @PreAuthorize("hasAuthority('COM_MEMBERS:VIEW')")
    public BaseResponse<UserRolesDto> roles(@PathVariable Integer userId) {
        return BaseResponse.success(members.memberRoles(userId));
    }

    @PutMapping("/members/{userId}/roles")
    @PreAuthorize("hasAuthority('COM_MEMBERS:EDIT')")
    public BaseResponse<UserRolesDto> assign(@PathVariable Integer userId, @Valid @RequestBody AssignRolesRequest request) {
        return BaseResponse.success(members.assignRoles(userId, request));
    }

    @DeleteMapping("/members/{userId}")
    @PreAuthorize("hasAuthority('COM_MEMBERS:DELETE')")
    public BaseResponse<Void> remove(@PathVariable Integer userId) {
        members.remove(userId);
        return BaseResponse.success(null);
    }

    @PostMapping("/leave")
    @PreAuthorize("isAuthenticated()")
    public BaseResponse<Void> leave() {
        members.leave();
        return BaseResponse.success(null);
    }

    @GetMapping("/invitations")
    @PreAuthorize("hasAuthority('COM_MEMBERS:VIEW')")
    public BaseResponse<List<InvitationDto>> invitations() {
        return BaseResponse.success(invitations.listOfCompany());
    }

    @PostMapping("/invitations")
    @PreAuthorize("hasAuthority('COM_MEMBERS:EDIT')")
    public BaseResponse<InvitationDto> invite(@Valid @RequestBody InviteRequest request) {
        return BaseResponse.success(invitations.invite(request));
    }

    @PostMapping("/invitations/{id}/resend")
    @PreAuthorize("hasAuthority('COM_MEMBERS:EDIT')")
    public BaseResponse<InvitationDto> resend(@PathVariable Integer id) {
        return BaseResponse.success(invitations.resend(id));
    }

    @DeleteMapping("/invitations/{id}")
    @PreAuthorize("hasAuthority('COM_MEMBERS:DELETE')")
    public BaseResponse<Void> revoke(@PathVariable Integer id) {
        invitations.revoke(id);
        return BaseResponse.success(null);
    }
}
