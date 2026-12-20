package recruit.demo.enums;

/** Loại thông báo người dùng bật/tắt ở màn C14; mặc định khi chưa cấu hình. */
public enum NotificationType {
    APPLICATION_STATUS(true, true, "application"),
    INTERVIEW_INVITE(true, true, "interview"),
    /** Nhà tuyển dụng có đơn mới; mặc định không gửi email vì một tin có thể có rất nhiều đơn. */
    APPLICATION_RECEIVED(true, false, "application"),
    JOB_ALERT(true, true, "alert"),
    /** Email mời do identity-service gửi (có liên kết riêng) nên thông báo này mặc định không gửi thêm email. */
    COMPANY_INVITE(true, false, "company"),
    COMPANY_STATUS(true, true, "company"),
    JOB_MODERATION(true, true, "company"),
    CV_PROCESSED(true, false, "cv"),
    CV_IMPORT_MATCHED(true, false, "company"),
    ACCOUNT_LOCKED(false, false, "account");

    private final boolean defaultInApp;
    private final boolean defaultEmail;
    private final String category;

    NotificationType(boolean defaultInApp, boolean defaultEmail, String category) {
        this.defaultInApp = defaultInApp;
        this.defaultEmail = defaultEmail;
        this.category = category;
    }

    public boolean defaultInApp() { return defaultInApp; }

    public boolean defaultEmail() { return defaultEmail; }

    public String category() { return category; }

    public boolean userConfigurable() { return this != ACCOUNT_LOCKED; }
}
