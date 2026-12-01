package recruit.demo.service.impl;

import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;
import recruit.demo.security.UserSnapshotCache;
import recruit.demo.service.UserCacheInvalidator;
import recruit.demo.util.TransactionUtils;

/** Xoá cache tóm tắt người dùng sau khi transaction commit, để không nạp lại dữ liệu cũ. */
@Component
@RequiredArgsConstructor
public class UserCacheInvalidatorImpl implements UserCacheInvalidator {

    private final UserSnapshotCache cache;

    @Override
    public void evictAfterCommit(Integer userId) {
        TransactionUtils.afterCommit(() -> cache.evict(userId));
    }

    @Override
    public void evictAllAfterCommit() {
        TransactionUtils.afterCommit(cache::evictAll);
    }
}
