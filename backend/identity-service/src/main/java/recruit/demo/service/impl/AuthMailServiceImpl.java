package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.stereotype.Service;
import recruit.demo.config.AuthProperties;
import recruit.demo.service.AuthMailService;

import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/** Gửi mail xác thực và đặt lại mật khẩu. Lỗi gửi chỉ ghi log (không ghi link / token). */
@Slf4j
@Service
@RequiredArgsConstructor
public class AuthMailServiceImpl implements AuthMailService {

    private final JavaMailSender mailSender;
    private final AuthProperties props;

    @Override
    public void sendVerification(String to, String fullName, String token) {
        String link = link("/verify-email", token);
        send(to, "Xác thực email tài khoản HireLens",
                "Chào " + fullName + ",\n\n"
                + "Bấm vào link sau để xác thực email và kích hoạt tài khoản HireLens:\n" + link + "\n\n"
                + "Link có hiệu lực " + props.getVerifyTokenTtl().toHours() + " giờ và chỉ dùng được một lần.\n"
                + "Nếu bạn không đăng ký tài khoản, hãy bỏ qua email này.\n\nHireLens");
    }

    @Override
    public void sendPasswordReset(String to, String fullName, String token) {
        String link = link("/reset-password", token);
        send(to, "Đặt lại mật khẩu HireLens",
                "Chào " + fullName + ",\n\n"
                + "Bấm vào link sau để đặt mật khẩu mới:\n" + link + "\n\n"
                + "Link có hiệu lực " + props.getResetTokenTtl().toMinutes() + " phút và chỉ dùng được một lần.\n"
                + "Nếu bạn không yêu cầu đặt lại mật khẩu, hãy bỏ qua email này; mật khẩu hiện tại vẫn giữ nguyên.\n\nHireLens");
    }

    @Override
    public void sendAdminInvitation(String to, String fullName, String token) {
        String link = link("/reset-password", token);
        send(to, "Tài khoản quản trị HireLens",
                "Chào " + fullName + ",\n\n"
                + "Bạn được thêm làm quản trị viên HireLens. Bấm vào link sau để đặt mật khẩu và kích hoạt tài khoản:\n" + link + "\n\n"
                + "Link có hiệu lực " + props.getVerifyTokenTtl().toHours() + " giờ và chỉ dùng được một lần.\n"
                + "Nếu bạn không biết về việc này, hãy bỏ qua email.\n\nHireLens");
    }

    @Override
    public void sendCompanyInvitation(String to, String companyName, String inviter, String token, Duration ttl) {
        String company = companyName.replaceAll("\\s+", " ");
        send(to, "Lời mời tham gia " + company + " trên HireLens",
                inviter.replaceAll("\\s+", " ") + " mời bạn tham gia công ty " + company + " trên HireLens.\n\n"
                + "Bấm vào link sau để xem và chấp nhận hoặc từ chối lời mời:\n" + link("/invitation", token) + "\n\n"
                + "Link có hiệu lực " + ttl.toDays() + " ngày. Bạn cần dùng đúng tài khoản của email này.\n"
                + "Nếu bạn không biết về lời mời, hãy bỏ qua email.\n\nHireLens");
    }

    private String link(String path, String token) {
        String base = props.getFrontendUrl().replaceAll("/+$", "");
        return base + path + "?token=" + URLEncoder.encode(token, StandardCharsets.UTF_8);
    }

    private void send(String to, String subject, String body) {
        try {
            SimpleMailMessage msg = new SimpleMailMessage();
            msg.setFrom(props.getMailFrom());
            msg.setTo(to);
            msg.setSubject(subject);
            msg.setText(body);
            mailSender.send(msg);
        } catch (RuntimeException ex) {
            log.warn("Sending '{}' mail failed: {}", subject, ex.getClass().getSimpleName());
        }
    }
}
