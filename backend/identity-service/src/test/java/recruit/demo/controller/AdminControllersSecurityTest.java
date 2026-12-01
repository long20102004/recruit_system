package recruit.demo.controller;

import recruit.demo.dto.rbac.AssignRolesRequest;
import recruit.demo.service.RbacAdminService;
import recruit.demo.dto.admin.LockRequest;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.AdminUserService;

import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;

/** @PreAuthorize trên controller admin: thiếu permission → AccessDenied (GlobalExceptionHandler trả 403). */
class AdminControllersSecurityTest {

    @Configuration
    @EnableMethodSecurity
    static class Cfg {
        @Bean AdminUserService adminUserService() { return mock(AdminUserService.class); }
        @Bean RbacAdminService rbacAdminService() { return mock(RbacAdminService.class); }
        @Bean AdminUserController adminUserController(AdminUserService s, RbacAdminService r) { return new AdminUserController(s, r); }
    }

    private final AnnotationConfigApplicationContext ctx = new AnnotationConfigApplicationContext(Cfg.class);

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
        ctx.close();
    }

    private static void loginWith(AccountType role, String... perms) {
        var p = new UserPrincipal(1, "u@x.test", "", "U", role, UserStatus.ACTIVE, null, Set.of(perms));
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
    }

    @Test
    void userAdminEndpointsRequirePermissionsNotRole() {
        var users = ctx.getBean(AdminUserController.class);
        loginWith(AccountType.SYSTEM, "SYS_USERS:VIEW");
        assertDoesNotThrow(() -> users.list(null, null, 0, 20));
        assertThrows(AccessDeniedException.class, () -> users.lock(5, new LockRequest("x")));
        assertDoesNotThrow(() -> users.roles(5));
        assertThrows(AccessDeniedException.class, () -> users.resetPassword(5));
        assertThrows(AccessDeniedException.class, () -> users.assignRoles(5, new AssignRolesRequest(java.util.List.of(1))));

        // ADMIN công ty có đủ quyền khu COMPANY vẫn không vào được API hệ thống.
        loginWith(AccountType.COMPANY, "COM_JOBS:EDIT", "COM_MEMBERS:EDIT");
        assertThrows(AccessDeniedException.class, () -> users.list(null, null, 0, 20));
    }
}
