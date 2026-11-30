package recruit.demo.security;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.exception.ApiException;

public final class SecurityUtils {

    private SecurityUtils() {
    }

    public static UserPrincipal currentUser() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !(auth.getPrincipal() instanceof UserPrincipal principal)) {
            throw new ApiException(HttpStatus.UNAUTHORIZED, "Not authenticated");
        }
        return principal;
    }

    /** true nếu user hiện tại có permission (ma trận RBAC). Dùng cho điều kiện trong service; chặn endpoint dùng @PreAuthorize. */
    public static boolean hasPermission(String permission) {
        return currentUser().hasPermission(permission);
    }
}
