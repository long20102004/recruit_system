package recruit.demo.security;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import recruit.demo.dto.ServiceDtos.UserSnapshot;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

/** specs/012: authorities chỉ gồm các ô được cấp, không có ROLE_*; constructor cũ không có quyền. */
class PermissionAuthoritiesTest {

    @Test
    void authoritiesAreOnlyGrantedCells() {
        var p = new UserPrincipal(1, "a@x.test", "", "A", AccountType.COMPANY, UserStatus.ACTIVE, null,
                List.of("COM_JOBS:VIEW", "COM_JOBS:EDIT"));
        assertEquals(List.of("COM_JOBS:EDIT", "COM_JOBS:VIEW"),
                p.getAuthorities().stream().map(GrantedAuthority::getAuthority).toList());
        assertTrue(p.hasPermission("COM_JOBS:EDIT"));
        assertFalse(p.hasPermission("SYS_USERS:EDIT"));
    }

    @Test
    void legacyConstructorsHaveNoPermissions() {
        var p = new UserPrincipal(1, "a@x.test", "", "A", AccountType.SYSTEM, UserStatus.ACTIVE);
        assertEquals(Set.of(), p.getPermissions());
        var snap = new UserSnapshot(1, "A", "a@x.test", null, AccountType.SYSTEM, UserStatus.ACTIVE);
        assertEquals(List.of(), snap.permissions());
    }
}
