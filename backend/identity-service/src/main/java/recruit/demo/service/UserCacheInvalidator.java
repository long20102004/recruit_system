package recruit.demo.service;

/** Xoá cache tóm tắt người dùng sau khi transaction commit, để không nạp lại dữ liệu cũ. */
public interface UserCacheInvalidator {

    void evictAfterCommit(Integer userId);

    /** Sau khi đổi vai trò, ma trận, màn hình: quyền của nhiều người cùng đổi. */
    void evictAllAfterCommit();
}
