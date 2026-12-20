package recruit.demo.service.impl;

import recruit.demo.dto.auth.RegisterRecruiterRequest;
import recruit.demo.service.CompanyRegistrationService;
import recruit.demo.service.InvitationService;
import recruit.demo.dto.auth.AuthResponse;
import recruit.demo.dto.auth.ChooseRoleRequest;
import recruit.demo.dto.auth.EmailRequest;
import recruit.demo.dto.auth.GoogleLoginRequest;
import recruit.demo.dto.auth.LoginRequest;
import recruit.demo.dto.auth.MessageResponse;
import recruit.demo.dto.auth.RegisterRequest;
import recruit.demo.dto.auth.RegisterResponse;
import recruit.demo.dto.auth.ResetPasswordRequest;
import recruit.demo.dto.auth.TokenRequest;
import recruit.demo.dto.auth.UserResponse;

import recruit.demo.service.*;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.config.AuthProperties;
import recruit.demo.entity.*;
import recruit.demo.exception.ApiException;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.repository.UserRepository;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.OneTimeTokenService.Purpose;
import recruit.demo.util.TransactionUtils;

import java.time.LocalDateTime;
import java.util.Locale;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class AuthServiceImpl implements AuthService {

    static final String RESEND_MESSAGE = "Nếu email cần xác thực, bạn sẽ nhận được email mới trong ít phút.";
    static final String FORGOT_MESSAGE = "Nếu email tồn tại, bạn sẽ nhận được link đặt lại mật khẩu trong ít phút.";

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final SessionTokenService sessionTokens;
    private final AuthProperties props;
    private final LoginAttemptService loginAttempts;
    private final OneTimeTokenService tokens;
    private final AuthMailService mail;
    private final UserCacheInvalidator userCache;
    private final RbacService rbac;
    private final GoogleTokenVerifier google;
    private final InvitationService invitations;
    private final CompanyRegistrationService companyRegistrations;

    /** Băm giả để email không tồn tại vẫn tốn thời gian so khớp như email có thật. */
    private volatile String dummyHash;

    private static BusinessException emailTaken() {
        return new BusinessException(ErrorCode.EMAIL_ALREADY_EXISTS, "Email đã được đăng ký", null);
    }

    /** Hai lượt đăng ký cùng lúc đều qua được kiểm tra email; UNIQUE (email) chặn lượt sau. */
    private User saveNewUser(User user) {
        try {
            return userRepository.saveAndFlush(user);
        } catch (DataIntegrityViolationException ex) {
            if (violates(ex, "uq_users_email")) throw emailTaken();
            throw ex;
        }
    }

    private static boolean violates(DataIntegrityViolationException ex, String constraint) {
        String message = ex.getMostSpecificCause().getMessage();
        return message != null && message.contains(constraint);
    }

    /** Tạo tài khoản chưa xác thực và gửi link xác thực; không cấp token đăng nhập. */
    public RegisterResponse register(RegisterRequest request) {
        String email = normalize(request.getEmail());
        if (userRepository.existsByEmailIgnoreCase(email)) {
            throw emailTaken();
        }
        boolean invited = request.getInvitationToken() != null && !request.getInvitationToken().isBlank();
        if (invited && invitations.emailOfToken(request.getInvitationToken()).filter(email::equals).isEmpty()) {
            throw new BusinessException(ErrorCode.INVALID_LINK_TOKEN, "Lời mời không hợp lệ hoặc không dành cho email này", null);
        }
        User user = saveNewUser(User.builder()
                .emailVerifiedAt(invited ? LocalDateTime.now() : null)
                .email(email)
                .passwordHash(passwordEncoder.encode(request.getPassword()))
                .fullName(displayNameFromEmail(email))
                .accountType(AccountType.CANDIDATE)
                .roleChosen(false)
                .status(UserStatus.ACTIVE)
                .build());

        if (invited) return new RegisterResponse(email, "Đã tạo tài khoản. Đăng nhập để trả lời lời mời.");
        tokens.tryAcquireCooldown(Purpose.VERIFY, email, props.getResendCooldown());
        String token = tokens.issue(Purpose.VERIFY, user.getId(), props.getVerifyTokenTtl());
        mail.sendVerification(email, user.getFullName(), token);
        return new RegisterResponse(email,
                "Đã gửi email xác thực tới " + email + ". Vui lòng kiểm tra hộp thư để kích hoạt tài khoản.");
    }

    @Override
    @Transactional
    public RegisterResponse registerRecruiter(RegisterRecruiterRequest request) {
        String email = normalize(request.getEmail());
        if (userRepository.existsByEmailIgnoreCase(email)) {
            throw emailTaken();
        }
        companyRegistrations.requireNameAvailable(request.getCompany().getCompanyName());
        User user = saveNewUser(User.builder()
                .email(email)
                .passwordHash(passwordEncoder.encode(request.getPassword()))
                .fullName(request.getFullName().trim())
                .phone(request.getCompany().getPhone().trim())
                .accountType(AccountType.COMPANY)
                .roleChosen(true)
                .status(UserStatus.ACTIVE)
                .build());
        rbac.assignDefaultRole(user.getId(), AccountType.COMPANY);
        companyRegistrations.save(user.getId(), request.getCompany());
        Integer userId = user.getId();
        String fullName = user.getFullName();
        // Gửi sau commit: giao dịch lỗi thì không có email trỏ tới tài khoản không tồn tại.
        TransactionUtils.afterCommit(() -> {
            tokens.tryAcquireCooldown(Purpose.VERIFY, email, props.getResendCooldown());
            mail.sendVerification(email, fullName, tokens.issue(Purpose.VERIFY, userId, props.getVerifyTokenTtl()));
        });
        return new RegisterResponse(email,
                "Đã gửi email xác thực tới " + email + ". Vui lòng kiểm tra hộp thư để kích hoạt tài khoản.");
    }

    /** Bấm link xác thực: đánh dấu đã xác thực và đăng nhập luôn. */
    @Transactional
    public AuthResponse verifyEmail(TokenRequest request) {
        Integer userId = tokens.consume(Purpose.VERIFY, request.getToken())
                .orElseThrow(() -> new BusinessException(ErrorCode.INVALID_LINK_TOKEN));
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new BusinessException(ErrorCode.INVALID_LINK_TOKEN));
        requireNotLocked(user);
        if (!user.emailVerified()) {
            user.setEmailVerifiedAt(LocalDateTime.now());
            userRepository.save(user);
        }
        return issueSession(user);
    }

    public MessageResponse resendVerification(EmailRequest request) {
        String email = normalize(request.getEmail());
        userRepository.findByEmailIgnoreCase(email)
                .filter(u -> !u.emailVerified() && u.getStatus() == UserStatus.ACTIVE)
                .filter(u -> tokens.tryAcquireCooldown(Purpose.VERIFY, email, props.getResendCooldown()))
                .ifPresent(u -> mail.sendVerification(email, u.getFullName(),
                        tokens.issue(Purpose.VERIFY, u.getId(), props.getVerifyTokenTtl())));
        return new MessageResponse(RESEND_MESSAGE);
    }

    /**
     * Thứ tự kiểm tra: khoá tạm → mật khẩu → trạng thái tài khoản.
     * Trạng thái (chưa xác thực, bị khoá) chỉ lộ ra khi mật khẩu đúng.
     */
    public AuthResponse login(LoginRequest request) {
        String email = normalize(request.getEmail());
        loginAttempts.lockedForSeconds(email).ifPresent(seconds -> {
            throw temporarilyLocked(seconds);
        });

        User user = userRepository.findByEmailIgnoreCase(email).orElse(null);
        boolean passwordOk;
        if (user != null) {
            passwordOk = passwordEncoder.matches(request.getPassword(), user.getPasswordHash());
        } else {
            passwordEncoder.matches(request.getPassword(), dummyHash());
            passwordOk = false;
        }
        if (!passwordOk) {
            if (loginAttempts.recordFailure(email)) {
                throw temporarilyLocked(props.getLoginLockDuration().toSeconds());
            }
            throw new BusinessException(ErrorCode.INVALID_CREDENTIALS, "Email hoặc mật khẩu không đúng", null);
        }

        loginAttempts.reset(email);
        requireNotLocked(user);
        if (!user.emailVerified()) {
            throw new BusinessException(ErrorCode.EMAIL_NOT_VERIFIED,
                    "Email chưa được xác thực. Vui lòng bấm link trong email hoặc gửi lại email xác thực.",
                    Map.of("email", email));
        }
        return issueSession(user);
    }

    /**
     * Đăng nhập bằng Google (specs/005-google-login): tìm theo google_sub, rồi theo email (tự liên kết),
     * không có thì tạo tài khoản mới đã xác thực email, chưa chọn vai trò.
     */
    @Override
    @Transactional
    public AuthResponse googleLogin(GoogleLoginRequest request) {
        GoogleTokenVerifier.GoogleIdentity g = google.verify(request.getCredential());
        if (g.subject() == null || g.email() == null || !g.emailVerified()) {
            throw new BusinessException(ErrorCode.GOOGLE_TOKEN_INVALID, "Email Google chưa được xác thực", null);
        }
        String email = normalize(g.email());
        User user = userRepository.findByGoogleSub(g.subject()).orElse(null);
        if (user == null) {
            user = userRepository.findByEmailIgnoreCase(email).orElse(null);
            if (user != null) {
                if (user.getGoogleSub() != null && !user.getGoogleSub().equals(g.subject())) {
                    throw new BusinessException(ErrorCode.GOOGLE_TOKEN_INVALID,
                            "Email này đã liên kết với một tài khoản Google khác", null);
                }
                user.setGoogleSub(g.subject());
                if (!user.emailVerified()) user.setEmailVerifiedAt(LocalDateTime.now());
                user = userRepository.save(user);
            } else {
                String name = g.name() == null || g.name().isBlank() ? displayNameFromEmail(email) : g.name().trim();
                user = userRepository.save(User.builder()
                        .email(email)
                        .fullName(name)
                        // Mật khẩu ngẫu nhiên không ai biết: muốn đăng nhập bằng mật khẩu thì dùng "Quên mật khẩu".
                        .passwordHash(passwordEncoder.encode(java.util.UUID.randomUUID().toString()))
                        .accountType(AccountType.CANDIDATE)
                        .roleChosen(false)
                        .status(UserStatus.ACTIVE)
                        .emailVerifiedAt(LocalDateTime.now())
                        .googleSub(g.subject())
                        .passwordSet(false)
                        .build());
            }
        }
        requireNotLocked(user);
        return issueSession(user);
    }

    public MessageResponse forgotPassword(EmailRequest request) {
        String email = normalize(request.getEmail());
        userRepository.findByEmailIgnoreCase(email)
                .filter(u -> u.getStatus() == UserStatus.ACTIVE)
                .filter(u -> tokens.tryAcquireCooldown(Purpose.RESET, email, props.getResendCooldown()))
                .ifPresent(u -> mail.sendPasswordReset(email, u.getFullName(),
                        tokens.issue(Purpose.RESET, u.getId(), props.getResetTokenTtl())));
        return new MessageResponse(FORGOT_MESSAGE);
    }

    /** Đổi mật khẩu, vô hiệu mọi phiên cũ, gỡ khoá tạm; link đặt lại cũng chứng minh sở hữu email. */
    @Transactional
    public MessageResponse resetPassword(ResetPasswordRequest request) {
        Integer userId = tokens.consume(Purpose.RESET, request.getToken())
                .orElseThrow(() -> new BusinessException(ErrorCode.INVALID_LINK_TOKEN));
        User user = userRepository.findById(userId)
                .orElseThrow(() -> new BusinessException(ErrorCode.INVALID_LINK_TOKEN));
        requireNotLocked(user);
        user.setPasswordHash(passwordEncoder.encode(request.getNewPassword()));
        if (!user.emailVerified()) user.setEmailVerifiedAt(LocalDateTime.now());
        user.invalidateSessions();
        userRepository.save(user);
        loginAttempts.clear(normalize(user.getEmail()));
        userCache.evictAfterCommit(user.getId());
        return new MessageResponse("Đã đặt lại mật khẩu. Vui lòng đăng nhập bằng mật khẩu mới.");
    }

    @Transactional
    public AuthResponse chooseRole(ChooseRoleRequest request) {
        if (request.getAccountType() != AccountType.CANDIDATE && request.getAccountType() != AccountType.COMPANY) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Chỉ được chọn ứng viên hoặc nhà tuyển dụng");
        }
        UserPrincipal principal = SecurityUtils.currentUser();
        User user = userRepository.findById(principal.getId())
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "User not found"));
        if (user.isRoleChosen()) {
            throw new ApiException(HttpStatus.CONFLICT, "Vai trò đã được lưu");
        }

        if (request.getAccountType() == AccountType.COMPANY) {
            if (request.getCompany() == null) throw new ApiException(HttpStatus.BAD_REQUEST, "Nhập thông tin công ty");
            companyRegistrations.requireNameAvailable(request.getCompany().getCompanyName());
            companyRegistrations.save(user.getId(), request.getCompany());
            user.setPhone(request.getCompany().getPhone().trim());
        }
        user.setAccountType(request.getAccountType());
        user.setRoleChosen(true);
        userRepository.saveAndFlush(user);
        rbac.assignDefaultRole(user.getId(), user.getAccountType());
        userCache.evictAfterCommit(user.getId());

        return issueSession(user);
    }

    @Override
    @Transactional(readOnly = true)
    public AuthResponse refreshSession() {
        return issueSession(userRepository.findById(SecurityUtils.currentUser().getId())
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "User not found")));
    }

    public UserResponse me() {
        UserPrincipal principal = SecurityUtils.currentUser();
        User user = userRepository.findById(principal.getId())
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "User not found"));
        return toUserResponse(user);
    }

    private AuthResponse issueSession(User user) {
        String token = sessionTokens.issue(user);
        return new AuthResponse(token, toUserResponse(user));
    }

    private static void requireNotLocked(User user) {
        if (user.getStatus() != UserStatus.ACTIVE) {
            throw new BusinessException(ErrorCode.ACCOUNT_LOCKED,
                    "Tài khoản đã bị khoá. Vui lòng liên hệ quản trị viên.", null);
        }
    }

    private static BusinessException temporarilyLocked(long seconds) {
        long minutes = Math.max(1, (seconds + 59) / 60);
        return new BusinessException(ErrorCode.LOGIN_TEMPORARILY_LOCKED,
                "Đăng nhập sai quá nhiều lần. Vui lòng thử lại sau " + minutes + " phút.",
                Map.of("retryAfterSeconds", seconds));
    }

    private String dummyHash() {
        String h = dummyHash;
        if (h == null) {
            h = passwordEncoder.encode("timing-equalizer-" + System.nanoTime());
            dummyHash = h;
        }
        return h;
    }

    private UserResponse toUserResponse(User user) {
        return new UserResponse(
                user.getId(), user.getFullName(), user.getEmail(), user.getAccountType(), user.isRoleChosen(),
                rbac.roleCodesOf(user.getId()), rbac.permissionsOf(user.getId()), user.getCompanyId());
    }

    static String normalize(String email) {
        return email == null ? "" : email.trim().toLowerCase(Locale.ROOT);
    }

    private String displayNameFromEmail(String email) {
        int at = email.indexOf('@');
        String local = at > 0 ? email.substring(0, at) : email;
        return local.isBlank() ? email : local;
    }
}
