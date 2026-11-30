package recruit.demo.entity;

import recruit.demo.enums.Gender;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;

import java.time.LocalDate;
import java.time.LocalDateTime;

@Entity
@Table(name = "users")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class User {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false, length = 255)
    private String email;

    @Column(name = "password_hash", nullable = false)
    private String passwordHash;

    private String phone;

    @Column(name = "date_of_birth")
    private LocalDate dateOfBirth;

    @Enumerated(EnumType.STRING)
    @Column(length = 16)
    private Gender gender;

    /** false: tài khoản tạo bằng Google, chưa tự đặt mật khẩu. */
    @Column(name = "password_set", nullable = false)
    @Builder.Default
    private boolean passwordSet = true;

    @Enumerated(EnumType.STRING)
    @Column(name = "account_type", nullable = false, length = 32)
    @Builder.Default
    private AccountType accountType = AccountType.CANDIDATE;

    @Column(name = "role_chosen", nullable = false)
    @Builder.Default
    private boolean roleChosen = false;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 32)
    @Builder.Default
    private UserStatus status = UserStatus.ACTIVE;

    /** Công ty (id ở recruitment-service) với tài khoản COMPANY; một người thuộc một công ty. */
    @Column(name = "company_id")
    private Integer companyId;

    /** NULL = chưa xác thực email. */
    @Column(name = "email_verified_at")
    private LocalDateTime emailVerifiedAt;

    @Column(name = "locked_reason", length = 500)
    private String lockedReason;

    @Column(name = "locked_at")
    private LocalDateTime lockedAt;

    /** Subject ("sub") của tài khoản Google đã liên kết; null nếu chưa liên kết. */
    @Column(name = "google_sub", length = 64, unique = true)
    private String googleSub;

    /** JWT có iat trước mốc này bị từ chối ở mọi service. */
    @Column(name = "sessions_valid_after")
    private LocalDateTime sessionsValidAfter;

    @CreationTimestamp
    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @UpdateTimestamp
    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    public boolean emailVerified() {
        return emailVerifiedAt != null;
    }

    /** Mốc vô hiệu phiên dạng epoch giây (so với JWT iat); null nếu chưa đặt. */
    public Long sessionsValidAfterEpochSeconds() {
        return sessionsValidAfter == null ? null
                : sessionsValidAfter.atZone(java.time.ZoneId.systemDefault()).toEpochSecond();
    }

    /** Vô hiệu mọi JWT đã phát hành tới thời điểm hiện tại. */
    public void invalidateSessions() {
        sessionsValidAfter = LocalDateTime.now().withNano(0);
    }
}
