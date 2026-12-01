package recruit.demo.client;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import recruit.demo.dto.ServiceDtos.AuditLogCreateRequest;
import recruit.demo.dto.ServiceDtos.NotificationContext;
import recruit.demo.dto.ServiceDtos.ProfileUpdate;
import recruit.demo.dto.ServiceDtos.UserSnapshot;
import recruit.demo.enums.NotificationType;

/** API nội bộ của identity-service (/internal/users). */
@FeignClient(name = "identity-service", contextId = "identityServiceClient", url = "${app.services.identity-url}")
public interface IdentityServiceClient {

    @GetMapping("/internal/users/{id}")
    UserSnapshot getUser(@PathVariable("id") Integer id);

    @PatchMapping("/internal/users/{id}")
    UserSnapshot updateUser(@PathVariable("id") Integer id, @RequestBody ProfileUpdate update);

    /** Gắn công ty cho tài khoản chưa thuộc công ty nào; trả công ty đang có hiệu lực. */
    @PostMapping("/internal/users/{id}/company")
    recruit.demo.dto.ServiceDtos.CompanyLink linkCompany(@PathVariable("id") Integer id,
                                                         @RequestBody recruit.demo.dto.ServiceDtos.CompanyLink link);

    @GetMapping("/internal/users/{id}/company-registration")
    recruit.demo.dto.ServiceDtos.CompanyRegistration companyRegistration(@PathVariable("id") Integer id);

    @GetMapping("/internal/companies/{companyId}/members")
    java.util.List<recruit.demo.dto.ServiceDtos.CompanyMember> companyMembers(@PathVariable("companyId") Integer companyId);

    @PostMapping("/internal/audit-logs")
    void recordAuditLog(@RequestBody AuditLogCreateRequest request);

    @GetMapping("/internal/users/{id}/notification-context")
    NotificationContext getNotificationContext(@PathVariable("id") Integer id,
                                               @RequestParam("type") NotificationType type);
}
