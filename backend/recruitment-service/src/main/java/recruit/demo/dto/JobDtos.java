package recruit.demo.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import recruit.demo.enums.JobStatus;
import recruit.demo.service.WorkLocation;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public final class JobDtos {

    /** Cột TEXT chứa 65.535 byte, một chữ tiếng Việt tối đa 3 byte. */
    private static final int MAX_TEXT = 20_000;

    private JobDtos() {
    }

    public record FilterOption(String value, long count) {
    }

    /** Giá trị lọc của trang tìm việc, tính trên toàn bộ tin đang tuyển. */
    public record JobFilters(long total, List<FilterOption> cities, List<FilterOption> levels,
                             List<FilterOption> workTypes, List<FilterOption> skills,
                             List<WorkLocation.Option> locations) {
    }

    public record JobSkillItem(String name, boolean required) {
    }

    public record JobResponse(
            Integer id,
            String title,
            String company,
            Integer companyId,
            String location,
            String city,
            String workType,
            String level,
            String salaryText,
            BigDecimal minYears,
            JobStatus status,
            boolean hot,
            String description,
            String requirements,
            String responsibilities,
            LocalDateTime postedAt,
            List<String> requiredSkills,
            List<String> preferredSkills,
            BigDecimal salaryMin,
            BigDecimal salaryMax,
            String currency,
            Integer headcount,
            String benefits,
            LocalDateTime deadline,
            Integer defaultInterviewQuestions,
            String lockReason,
            String lockNote,
            LocalDateTime lockedAt,
            long applicantsCount,
            Integer createdById
    ) {
        public JobResponse(
                Integer id, String title, String company, Integer companyId, String location, String city,
                String workType, String level, String salaryText, BigDecimal minYears, JobStatus status,
                boolean hot, String description, String requirements, String responsibilities,
                LocalDateTime postedAt, List<String> requiredSkills, List<String> preferredSkills) {
            this(id, title, company, companyId, location, city, workType, level, salaryText, minYears, status,
                    hot, description, requirements, responsibilities, postedAt, requiredSkills, preferredSkills,
                    null, null, "VND", null, null, null, 5, null, null, null, 0L, null);
        }
    }

    public record CreateJobRequest(
            @NotBlank(message = "Vui lòng nhập tiêu đề tin tuyển dụng")
            @Size(max = 255, message = "Tiêu đề tối đa 255 ký tự") String title,
            @Size(max = MAX_TEXT, message = "Mô tả công việc quá dài (tối đa " + MAX_TEXT + " ký tự)") String description,
            @Size(max = 255, message = "Địa chỉ làm việc tối đa 255 ký tự") String location,
            @Size(max = 120, message = "Thành phố tối đa 120 ký tự") String city,
            @Size(max = 80, message = "Hình thức làm việc tối đa 80 ký tự") String workType,
            @Size(max = 64, message = "Cấp bậc tối đa 64 ký tự") String level,
            String salaryText,
            BigDecimal minYears,
            Boolean hot,
            JobStatus status,
            List<@Size(max = 120, message = "Tên kỹ năng tối đa 120 ký tự") String> requiredSkills,
            List<@Size(max = 120, message = "Tên kỹ năng tối đa 120 ký tự") String> preferredSkills,
            @Size(max = MAX_TEXT, message = "Yêu cầu quá dài (tối đa " + MAX_TEXT + " ký tự)") String requirements,
            @Size(max = MAX_TEXT, message = "Trách nhiệm quá dài (tối đa " + MAX_TEXT + " ký tự)") String responsibilities,
            BigDecimal salaryMin,
            BigDecimal salaryMax,
            @Size(max = 16, message = "Đơn vị tiền tệ không hợp lệ") String currency,
            Integer headcount,
            @Size(max = MAX_TEXT, message = "Quyền lợi quá dài (tối đa " + MAX_TEXT + " ký tự)") String benefits,
            LocalDateTime deadline,
            Integer defaultInterviewQuestions
    ) {
        public CreateJobRequest(String title, String description, String location, String city, String workType,
                                String level, String salaryText, BigDecimal minYears, Boolean hot, JobStatus status,
                                List<String> requiredSkills, List<String> preferredSkills) {
            this(title, description, location, city, workType, level, salaryText, minYears, hot, status,
                    requiredSkills, preferredSkills, null, null, null, null, null, null, null, null, null);
        }

        public CreateJobRequest(String title, String description, String location, String city, String workType,
                                String level, String salaryText, BigDecimal minYears, Boolean hot, JobStatus status,
                                List<String> requiredSkills, List<String> preferredSkills,
                                String requirements, String responsibilities) {
            this(title, description, location, city, workType, level, salaryText, minYears, hot, status,
                    requiredSkills, preferredSkills, requirements, responsibilities, null, null, null, null, null, null, null);
        }
    }

    public record UpdateJobRequest(
            @NotBlank(message = "Vui lòng nhập tiêu đề tin tuyển dụng")
            @Size(max = 255, message = "Tiêu đề tối đa 255 ký tự") String title,
            @Size(max = MAX_TEXT, message = "Mô tả công việc quá dài (tối đa " + MAX_TEXT + " ký tự)") String description,
            @Size(max = 255, message = "Địa chỉ làm việc tối đa 255 ký tự") String location,
            @Size(max = 120, message = "Thành phố tối đa 120 ký tự") String city,
            @Size(max = 80, message = "Hình thức làm việc tối đa 80 ký tự") String workType,
            @Size(max = 64, message = "Cấp bậc tối đa 64 ký tự") String level,
            String salaryText,
            BigDecimal minYears,
            Boolean hot,
            JobStatus status,
            List<@Size(max = 120, message = "Tên kỹ năng tối đa 120 ký tự") String> requiredSkills,
            List<@Size(max = 120, message = "Tên kỹ năng tối đa 120 ký tự") String> preferredSkills,
            @Size(max = MAX_TEXT, message = "Yêu cầu quá dài (tối đa " + MAX_TEXT + " ký tự)") String requirements,
            @Size(max = MAX_TEXT, message = "Trách nhiệm quá dài (tối đa " + MAX_TEXT + " ký tự)") String responsibilities,
            BigDecimal salaryMin,
            BigDecimal salaryMax,
            @Size(max = 16, message = "Đơn vị tiền tệ không hợp lệ") String currency,
            Integer headcount,
            @Size(max = MAX_TEXT, message = "Quyền lợi quá dài (tối đa " + MAX_TEXT + " ký tự)") String benefits,
            LocalDateTime deadline,
            Integer defaultInterviewQuestions
    ) {
    }

    public record UpdateJobStatusRequest(@NotBlank String status) {
    }

    public record RenewJobRequest(LocalDateTime deadline) {
    }

    public record AdminLockJobRequest(@NotBlank String reason, String note) {
    }

    public record JobLockStateDto(
            Integer jobId,
            boolean locked,
            String reason,
            String note,
            LocalDateTime lockedAt
    ) {
    }

    public record ModeratedJob(JobResponse job, LocalDateTime lockedAt, String reason, String note) {
    }

    public record LockRequest(
            @NotBlank @jakarta.validation.constraints.Size(max = 255) String reason,
            @jakarta.validation.constraints.Size(max = 1000) String note
    ) {
    }
}
