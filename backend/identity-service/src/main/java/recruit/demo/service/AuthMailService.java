package recruit.demo.service;

import java.time.Duration;

/** Gửi mail xác thực và đặt lại mật khẩu. Lỗi gửi chỉ ghi log (không ghi link / token). */
public interface AuthMailService {

    void sendVerification(String to, String fullName, String token);

    void sendPasswordReset(String to, String fullName, String token);

    void sendAdminInvitation(String to, String fullName, String token);

    void sendCompanyInvitation(String to, String companyName, String inviter, String token, Duration ttl);
}
