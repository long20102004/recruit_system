package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import recruit.demo.repository.RecruiterProfileRepository;
import recruit.demo.service.ProfileProvisioningService;

import java.util.List;

/** Chép recruiter_profiles sang users.company_id (hai CSDL khác nhau nên không làm bằng SQL); lỗi thì lượt sau thử lại. */
@Slf4j
@Component
@RequiredArgsConstructor
public class CompanyLinkBackfill {

    private final RecruiterProfileRepository recruiters;
    private final ProfileProvisioningService profiles;

    @Scheduled(initialDelayString = "${app.company-link.initial-delay-ms:5000}", fixedDelayString = "${app.company-link.interval-ms:60000}")
    public void run() {
        List<Integer> userIds = recruiters.findUnlinkedUserIds();
        for (Integer userId : userIds) {
            try {
                profiles.linkExisting(userId);
            } catch (RuntimeException ex) {
                log.warn("Company link for user {} failed: {}", userId, ex.getMessage());
            }
        }
    }
}
