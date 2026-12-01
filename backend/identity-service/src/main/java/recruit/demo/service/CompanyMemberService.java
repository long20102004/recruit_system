package recruit.demo.service;

import recruit.demo.dto.company.MemberDto;
import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.dto.rbac.UserRolesDto;

import java.util.List;

/** Thành viên công ty của người gọi (specs/012). */
public interface CompanyMemberService {
    List<MemberDto> members();

    UserRolesDto memberRoles(Integer userId);

    UserRolesDto assignRoles(Integer userId, AssignRolesRequest request);

    void remove(Integer userId);

    /** Tự rời công ty. */
    void leave();
}
