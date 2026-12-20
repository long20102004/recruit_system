package recruit.demo.dto;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
public final class ServiceDtos {
    private ServiceDtos() {}
    /** sessionsValidAfter: epoch giây; JWT có iat nhỏ hơn bị từ chối. Null = không giới hạn. */
    /** companyId: công ty của tài khoản COMPANY (null = chưa thuộc công ty nào); roles: mã vai trò đang có hiệu lực. */
    /** permissions: ô được cấp dạng "MÀN_HÌNH:HÀNH_ĐỘNG" (specs/012); null/rỗng = không có quyền nghiệp vụ nào. */
    public record UserSnapshot(Integer id, String fullName, String email, String phone, AccountType accountType, UserStatus status,
                               Long sessionsValidAfter, java.util.List<String> permissions,
                               Integer companyId, java.util.List<String> roles) {
        public UserSnapshot(Integer id, String fullName, String email, String phone, AccountType accountType, UserStatus status,
                            Long sessionsValidAfter, java.util.List<String> permissions) {
            this(id, fullName, email, phone, accountType, status, sessionsValidAfter, permissions, null, java.util.List.of());
        }
        public UserSnapshot(Integer id, String fullName, String email, String phone, AccountType accountType, UserStatus status) {
            this(id, fullName, email, phone, accountType, status, null, java.util.List.of());
        }
        public UserSnapshot(Integer id, String fullName, String email, String phone, AccountType accountType, UserStatus status,
                            Long sessionsValidAfter) {
            this(id, fullName, email, phone, accountType, status, sessionsValidAfter, java.util.List.of());
        }
    }
    public record CompanyLink(Integer companyId) {}
    /** admin: có vai trò mặc định ADMIN của công ty. */
    public record CompanyMember(Integer userId, boolean admin) {}
    /** Thông tin công ty khai lúc đăng ký nhà tuyển dụng (specs/013); companyName null = không khai. */
    public record CompanyRegistration(String companyName, String businessModel, String companySize, String industry,
                                      String website, String description, String contactEmail, String contactPhone) {}
    public record NameTaken(boolean taken) {}
    public record CompanyName(Integer id, String name) {}
    public record RecruiterStatsRequest(java.util.List<Integer> jobIds, int days) {}
    public record ProfileUpdate(String fullName, String phone) {}
    public record InterviewContext(Integer candidateId, Integer userId, Integer jobId, String jobTitle, Integer applicationId,
        java.util.List<String> requiredSkills, java.util.List<String> candidateSkills,
        String seniority, Integer recruiterUserId, Integer defaultQuestionCount) {}
    public record InterviewResult(Integer sessionId, java.time.LocalDateTime completedAt,
                                  int questionCount, java.math.BigDecimal averageScore,
                                  java.util.Map<String, java.math.BigDecimal> topicScores,
                                  java.util.List<InterviewQuestionResult> questions) {}
    public record InterviewQuestionResult(Integer questionId, String questionText, java.math.BigDecimal score,
                                          java.util.List<String> coveredPoints, java.util.List<String> missingPoints,
                                          String comment) {}
    public record CompletedInterview(Integer applicationId, Integer jobId, Integer candidateUserId,
                                     Integer sessionId, java.time.LocalDateTime completedAt,
                                     java.math.BigDecimal averageScore) {}
    public record QuestionCount(long count) {}
    public record RecruitmentAdminStats(
            long activeCompanies,
            long pendingCompanies,
            long publishedJobs,
            long lockedJobs,
            long applicationsLast30Days,
            long applicationsPrev30Days) {}
    public record InterviewAdminStats(
            long totalQuestions,
            long pendingApprovalQuestions,
            long completedSessions,
            Double averageScore) {}
    public record RecruiterInterviewStats(long completedSessions, Double averageScore) {}
    public record AuditLogCreateRequest(
            String eventType,
            String eventLabel,
            String badgeClass,
            String target,
            Integer actorUserId,
            String actorEmail) {}
    /** Người nhận + cài đặt C14 cho một loại thông báo (identity -> notification-service). */
    @lombok.Data
    @lombok.NoArgsConstructor
    @lombok.AllArgsConstructor
    public static class NotificationContext {
        private Integer userId;
        private String email;
        private String fullName;
        private boolean inApp;
        private boolean emailEnabled;
    }
}
