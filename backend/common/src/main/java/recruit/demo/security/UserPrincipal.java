package recruit.demo.security;

import lombok.Getter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;

import java.util.Collection;
import java.util.List;

@Getter
public class UserPrincipal implements UserDetails {

    private final Integer id;
    private final String email;
    private final String password;
    private final String fullName;
    private final AccountType accountType;
    private final UserStatus status;
    /** Epoch giây; JWT có iat nhỏ hơn bị từ chối. Null = không giới hạn. */
    private final Long sessionsValidAfter;
    /** Ô được cấp dạng "MÀN_HÌNH:HÀNH_ĐỘNG" (vd "COM_JOBS:EDIT"), dùng với @PreAuthorize("hasAuthority('…')"). Không có ROLE_*. */
    private final java.util.Set<String> permissions;
    /** Công ty của tài khoản COMPANY; null = chưa thuộc công ty nào. Mọi dữ liệu tuyển dụng lọc theo giá trị này. */
    private final Integer companyId;
    private final java.util.Set<String> roles;

    public UserPrincipal(Integer id, String email, String password, String fullName, AccountType accountType, UserStatus status) {
        this(id, email, password, fullName, accountType, status, null);
    }

    public UserPrincipal(Integer id, String email, String password, String fullName, AccountType accountType, UserStatus status,
                         Long sessionsValidAfter) {
        this(id, email, password, fullName, accountType, status, sessionsValidAfter, java.util.Set.of());
    }

    public UserPrincipal(Integer id, String email, String password, String fullName, AccountType accountType, UserStatus status,
                         Long sessionsValidAfter, java.util.Collection<String> permissions) {
        this(id, email, password, fullName, accountType, status, sessionsValidAfter, permissions, null, java.util.Set.of());
    }

    public UserPrincipal(Integer id, String email, String password, String fullName, AccountType accountType, UserStatus status,
                         Long sessionsValidAfter, java.util.Collection<String> permissions,
                         Integer companyId, java.util.Collection<String> roles) {
        this.id = id; this.email = email; this.password = password;
        this.fullName = fullName; this.accountType = accountType; this.status = status;
        this.sessionsValidAfter = sessionsValidAfter;
        this.permissions = permissions == null ? java.util.Set.of() : java.util.Set.copyOf(permissions);
        this.companyId = companyId;
        this.roles = roles == null ? java.util.Set.of() : java.util.Set.copyOf(roles);
    }

    public UserPrincipal withCompany(Integer companyId) {
        return new UserPrincipal(id, email, password, fullName, accountType, status, sessionsValidAfter, permissions, companyId, roles);
    }

    /** true nếu dữ liệu của công ty này thuộc về người gọi. */
    public boolean belongsTo(Integer companyId) {
        return companyId != null && companyId.equals(this.companyId);
    }

    public boolean hasPermission(String permission) {
        return permissions.contains(permission);
    }

    /** Token phát hành trước mốc vô hiệu phiên thì không còn hợp lệ. */
    public boolean acceptsTokenIssuedAt(java.util.Date issuedAt) {
        if (sessionsValidAfter == null) return true;
        return issuedAt != null && issuedAt.getTime() / 1000 >= sessionsValidAfter;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        List<GrantedAuthority> authorities = new java.util.ArrayList<>();
        permissions.stream().sorted().forEach(p -> authorities.add(new SimpleGrantedAuthority(p)));
        return authorities;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public String getUsername() {
        return email;
    }

    @Override
    public boolean isAccountNonExpired() {
        return true;
    }

    @Override
    public boolean isAccountNonLocked() {
        return status != UserStatus.BANNED;
    }

    @Override
    public boolean isCredentialsNonExpired() {
        return true;
    }

    @Override
    public boolean isEnabled() {
        return status == UserStatus.ACTIVE;
    }
}
