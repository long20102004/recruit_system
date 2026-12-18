package recruit.demo.service;

import recruit.demo.entity.User;

public interface SessionTokenService {
    String issue(User user);
    void logout(String token);
    void revokeAllAfterCommit(Integer userId);
}
