package recruit.demo.service;

import recruit.demo.security.UserPrincipal;

public interface ProfileProvisioningService {
    /** Trả công ty của người dùng (null nếu không thuộc công ty nào). */
    Integer ensureProfile(UserPrincipal user);

    void linkExisting(Integer userId);
}
