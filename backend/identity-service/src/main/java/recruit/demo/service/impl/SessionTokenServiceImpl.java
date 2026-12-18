package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import recruit.demo.entity.User;
import recruit.demo.exception.BusinessException;
import recruit.demo.exception.ErrorCode;
import recruit.demo.security.JwtService;
import recruit.demo.security.TokenBlacklist;
import recruit.demo.service.SessionTokenService;
import recruit.demo.util.TransactionUtils;

@Slf4j
@Service
@RequiredArgsConstructor
public class SessionTokenServiceImpl implements SessionTokenService {
    private final JwtService jwtService;
    private final TokenBlacklist blacklist;

    public String issue(User user) {
        String token = jwtService.generateToken(user.getId(), user.getEmail(), user.getAccountType());
        var claims = jwtService.parseClaims(token);
        blacklist.register(user.getId(), claims.getId(), claims.getExpiration().toInstant());
        return token;
    }

    public void logout(String token) {
        var claims = jwtService.parseClaims(token);
        try {
            blacklist.revoke(Integer.valueOf(claims.getSubject()), claims.getId(), claims.getExpiration().toInstant());
        } catch (RuntimeException ex) {
            log.warn("Không thể thu hồi phiên trong Redis: {}", ex.getClass().getSimpleName());
            throw new BusinessException(ErrorCode.SERVICE_UNAVAILABLE,
                    "Chức năng tạm thời không khả dụng, vui lòng thử lại sau", null);
        }
    }

    public void revokeAllAfterCommit(Integer userId) {
        TransactionUtils.afterCommit(() -> blacklist.revokeAll(userId));
    }
}
