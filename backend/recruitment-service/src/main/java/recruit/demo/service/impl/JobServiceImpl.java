package recruit.demo.service.impl;

import static recruit.demo.service.WorkLocation.deriveCity;

import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.IdentityClient;
import recruit.demo.dto.JobDtos;
import recruit.demo.dto.PageResponse;
import recruit.demo.entity.*;
import recruit.demo.enums.CompanyStatus;
import recruit.demo.enums.JobStatus;
import recruit.demo.enums.NotificationType;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.*;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.JobService;
import recruit.demo.service.WorkLocation;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.*;

@Service
@RequiredArgsConstructor
public class JobServiceImpl implements JobService {

    /** Khớp giới hạn số câu của một phiên phỏng vấn (InterviewServiceImpl). */
    private static final int MAX_INTERVIEW_QUESTIONS = 12;
    private static final BigDecimal MAX_SALARY = new BigDecimal("999999999999");
    /** Số từ khóa phổ biến trả về cho trang tìm việc. */
    private static final int POPULAR_SKILLS = 8;
    private static final BigDecimal MAX_YEARS = BigDecimal.valueOf(50);

    private final JobRepository jobRepository;
    private final JobSkillRepository jobSkillRepository;
    private final SkillRepository skillRepository;
    private final CompanyScope myCompany;
    private final JobApplicationRepository applicationRepository;
    private final IdentityClient identityClient;
    private final org.springframework.context.ApplicationEventPublisher events;
    private final ObjectProvider<OutboxWriter> outboxWriter;

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> list(String keyword, String city, String status, Pageable pageable) {
        return list(keyword, city, status, null, pageable);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> list(String keyword, String city, String status, BigDecimal minSalary, Pageable pageable) {
        return list(keyword, city, status, minSalary, null, null, pageable);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> list(String keyword, String city, String status, BigDecimal minSalary,
                                                  String level, String workType, Pageable pageable) {
        // API công khai: chỉ trả tin đang tuyển, không để lộ tin nháp / tin bị khoá qua tham số status.
        JobStatus requested = parseStatusOrNull(status);
        if (requested != null && requested != JobStatus.PUBLISHED) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Chỉ xem được tin đang tuyển.");
        }
        String selectedCity = deriveCity(city);
        List<Integer> legacyIds = List.of();
        if (selectedCity != null) {
            boolean freeText = WorkLocation.of(selectedCity, null, null) == null;
            legacyIds = jobRepository.openLegacyAddresses().stream()
                    .filter(row -> selectedCity.equalsIgnoreCase(deriveCity(row.address()))
                            || (freeText && row.address().toLowerCase(Locale.ROOT).contains(selectedCity.toLowerCase(Locale.ROOT))))
                    .map(JobRepository.LegacyAddress::id).toList();
        }
        Page<Job> page = jobRepository.search(blankToNull(keyword), selectedCity, JobStatus.PUBLISHED, minSalary,
                blankToNull(level), blankToNull(workType), legacyIds, pageable);
        return PageResponse.toPageResponse(page, this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> companyJobs(int companyId, Pageable pageable) {
        return PageResponse.toPageResponse(
                jobRepository.companyJobs(companyId, JobStatus.PUBLISHED, pageable), this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public List<JobDtos.JobResponse> similar(Integer id) {
        if (jobRepository.findById(id).isEmpty()) {
            throw new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy tin tuyển dụng.");
        }
        return jobRepository.findSimilarJobIds(id, JobStatus.PUBLISHED, org.springframework.data.domain.PageRequest.of(0, 4))
                .stream()
                .flatMap(jobId -> jobRepository.findById(jobId).stream())
                .filter(Job::isOpenForApplications)
                .map(this::toResponse)
                .toList();
    }

    @Override
    @Transactional(readOnly = true)
    public JobDtos.JobResponse getOwn(Integer id) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy tin tuyển dụng."));
        ensureOwnsJob(job);
        return toResponse(job);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.ModeratedJob> moderationJobs(Pageable pageable) {
        return PageResponse.toPageResponse(jobRepository.findAll(pageable), this::moderatedJob);
    }

    @Override
    @Transactional
    public JobDtos.ModeratedJob moderate(Integer id, JobDtos.LockRequest lock) {
        Job job = jobRepository.findForUpdate(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy tin tuyển dụng."));
        job.setLockedAt(lock == null ? null : LocalDateTime.now());
        job.setLockReason(lock == null ? null : lock.reason().trim());
        job.setLockNote(lock == null ? null : blankToNull(lock.note()));
        if (lock == null) {
            job.setLockedBy(null);
        } else {
            job.setLockedBy(SecurityUtils.currentUser().getId());
        }
        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(id));
        return moderatedJob(job);
    }

    private JobDtos.ModeratedJob moderatedJob(Job job) {
        return new JobDtos.ModeratedJob(toResponse(job), job.getLockedAt(), job.getLockReason(), job.getLockNote());
    }

    @Override
    @Transactional(readOnly = true)
    public JobDtos.JobResponse getById(Integer id) {
        // API công khai: tin nháp, tin bị khoá và tin của công ty bị khoá coi như không tồn tại. Chủ tin xem qua getOwn, admin qua danh sách quản trị.
        Job job = jobRepository.findById(id)
                .filter(j -> j.getLockedAt() == null && !j.isCompanyLocked() && j.getStatus() != JobStatus.DRAFT && j.getStatus() != JobStatus.LOCKED)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy tin tuyển dụng."));
        return toResponse(job);
    }

    @Override
    @Transactional
    public JobDtos.JobResponse create(JobDtos.CreateJobRequest request) {
        UserPrincipal principal = SecurityUtils.currentUser();
        Company company = myCompany.require();

        JobStatus status = request.status() != null ? request.status() : JobStatus.DRAFT;
        if (status == JobStatus.PUBLISHED) {
            ensureCompanyActiveForPublish(company);
        }
        validateNumbers(request.salaryMin(), request.salaryMax(), request.minYears(), request.headcount(),
                request.defaultInterviewQuestions());
        if (status == JobStatus.PUBLISHED) {
            ensureDeadlineAhead(request.deadline());
        }

        Job job = Job.builder()
                .company(company)
                .createdById(principal.getId())
                .title(request.title().trim())
                .description(request.description())
                .requirements(blankToNull(request.requirements()))
                .responsibilities(blankToNull(request.responsibilities()))
                .employmentType(request.workType())
                .workLocation(firstNonBlank(request.location(), request.city()))
                .city(deriveCity(request.city()))
                .level(blankToNull(request.level()))
                .salaryMin(request.salaryMin())
                .salaryMax(request.salaryMax())
                .currency(firstNonBlank(request.currency(), "VND"))
                .experienceRequired(request.minYears() != null ? request.minYears() : BigDecimal.ZERO)
                .headcount(request.headcount())
                .benefits(blankToNull(request.benefits()))
                .hot(Boolean.TRUE.equals(request.hot()))
                .defaultInterviewQuestions(request.defaultInterviewQuestions() != null ? request.defaultInterviewQuestions() : 5)
                .deadline(request.deadline())
                .status(status)
                .postedAt(status == JobStatus.PUBLISHED ? LocalDateTime.now() : null)
                .build();
        if (job.getSalaryMin() == null && job.getSalaryMax() == null) {
            parseSalaryText(request.salaryText(), job);
        }
        jobRepository.save(job);
        attachSkills(job, request.requiredSkills(), true);
        attachSkills(job, request.preferredSkills(), false);
        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        return toResponse(job);
    }

    @Override
    @Transactional
    public JobDtos.JobResponse update(Integer id, JobDtos.UpdateJobRequest request) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        ensureOwnsJob(job);
        if (job.getStatus() == JobStatus.LOCKED) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Tin đang bị admin khoá, không thể chỉnh sửa.");
        }

        JobStatus nextStatus = request.status() != null ? request.status() : job.getStatus();
        if (nextStatus == JobStatus.PUBLISHED) {
            ensureCompanyActiveForPublish(job.getCompany());
        }
        validateNumbers(request.salaryMin(), request.salaryMax(), request.minYears(), request.headcount(),
                request.defaultInterviewQuestions());
        if (nextStatus == JobStatus.PUBLISHED) {
            ensureDeadlineAhead(request.deadline() != null ? request.deadline() : job.getDeadline());
        }

        job.setTitle(request.title().trim());
        job.setDescription(request.description());
        job.setRequirements(blankToNull(request.requirements()));
        job.setResponsibilities(blankToNull(request.responsibilities()));
        job.setEmploymentType(request.workType());
        job.setWorkLocation(firstNonBlank(request.location(), request.city()));
        job.setCity(deriveCity(request.city()));
        job.setLevel(blankToNull(request.level()));
        job.setExperienceRequired(request.minYears() != null ? request.minYears() : BigDecimal.ZERO);
        if (request.headcount() != null) job.setHeadcount(request.headcount());
        job.setBenefits(blankToNull(request.benefits()));
        if (request.hot() != null) job.setHot(request.hot());
        if (request.defaultInterviewQuestions() != null) {
            job.setDefaultInterviewQuestions(request.defaultInterviewQuestions());
        }
        if (request.deadline() != null) {
            job.setDeadline(request.deadline());
        }
        if (request.salaryMin() != null || request.salaryMax() != null) {
            job.setSalaryMin(request.salaryMin());
            job.setSalaryMax(request.salaryMax());
            if (!isBlank(request.currency())) job.setCurrency(request.currency().trim());
        } else if (request.salaryText() != null) {
            job.setSalaryMin(null);
            job.setSalaryMax(null);
            parseSalaryText(request.salaryText(), job);
        }

        if (nextStatus != JobStatus.LOCKED) {
            job.setStatus(nextStatus);
            if (nextStatus == JobStatus.PUBLISHED && job.getPostedAt() == null) {
                job.setPostedAt(LocalDateTime.now());
            }
        }
        jobRepository.save(job);

        if (request.requiredSkills() != null || request.preferredSkills() != null) {
            jobSkillRepository.deleteByJobId(job.getId());
            jobSkillRepository.flush();
            attachSkills(job, request.requiredSkills(), true);
            attachSkills(job, request.preferredSkills(), false);
        }

        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        return toResponse(job);
    }

    @Override
    @Transactional
    public void delete(Integer id) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        ensureOwnsJob(job);
        if (job.getStatus() != JobStatus.DRAFT) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Chỉ có thể xoá tin ở trạng thái Nháp (DRAFT).");
        }
        if (applicationRepository.countByJobId(id) > 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Không thể xoá tin đã có ứng viên nộp đơn.");
        }
        jobRepository.delete(job);
    }

    @Override
    @Transactional
    public JobDtos.JobResponse updateStatus(Integer id, String statusRaw) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        ensureOwnsJob(job);
        if (job.getStatus() == JobStatus.LOCKED) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Tin đang bị khoá bởi quản trị viên, không thể tự mở lại.");
        }

        JobStatus status = parseStatus(statusRaw);
        if (status == JobStatus.LOCKED) {
            throw new ApiException(HttpStatus.FORBIDDEN, "Chỉ admin mới có quyền khoá tin.");
        }
        if (status == JobStatus.PUBLISHED) {
            ensureCompanyActiveForPublish(job.getCompany());
            ensureDeadlineAhead(job.getDeadline());
        }
        job.setStatus(status);
        if (status == JobStatus.PUBLISHED && job.getPostedAt() == null) {
            job.setPostedAt(LocalDateTime.now());
        }
        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        return toResponse(job);
    }

    @Override
    @Transactional
    public JobDtos.JobResponse renew(Integer id, LocalDateTime newDeadline) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        ensureOwnsJob(job);
        if (job.getStatus() == JobStatus.LOCKED) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Tin đang bị khoá, không thể gia hạn.");
        }
        ensureCompanyActiveForPublish(job.getCompany());
        LocalDateTime targetDeadline = newDeadline != null ? newDeadline : LocalDateTime.now().plusDays(30);
        if (targetDeadline.isBefore(LocalDateTime.now())) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Hạn nộp mới phải ở tương lai.");
        }
        job.setDeadline(targetDeadline);
        if (job.getStatus() == JobStatus.EXPIRED || job.getStatus() == JobStatus.CLOSED || job.getStatus() == JobStatus.DRAFT) {
            job.setStatus(JobStatus.PUBLISHED);
            if (job.getPostedAt() == null) {
                job.setPostedAt(LocalDateTime.now());
            }
        }
        jobRepository.save(job);
        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        return toResponse(job);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> myJobs(Pageable pageable) {
        UserPrincipal principal = SecurityUtils.currentUser();
        Page<Job> page = jobRepository.findByCompanyIdOrderByCreatedAtDesc(principal.getCompanyId(), pageable);
        return PageResponse.toPageResponse(page, this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> myJobs(String status, String keyword, Pageable pageable) {
        Integer companyId = SecurityUtils.currentUser().getCompanyId();
        return PageResponse.toPageResponse(jobRepository.searchMine(companyId, parseStatusOrNull(status),
                blankToNull(keyword), pageable), this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public Map<String, Long> myJobCounts(String keyword) {
        return jobCounts(jobRepository.countMine(SecurityUtils.currentUser().getCompanyId(), blankToNull(keyword)),
                List.of("PUBLISHED", "DRAFT", "CLOSED", "EXPIRED", "LOCKED"));
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<JobDtos.JobResponse> adminList(String status, Integer companyId, String keyword, Pageable pageable) {
        JobStatus parsed = parseStatusOrNull(status);
        Page<Job> page = jobRepository.adminSearch(parsed, companyId, blankToNull(keyword), pageable);
        return PageResponse.toPageResponse(page, this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public Map<String, Long> adminCounts(Integer companyId, String keyword) {
        return jobCounts(jobRepository.countAdmin(companyId, blankToNull(keyword)),
                List.of("PUBLISHED", "LOCKED", "EXPIRED"));
    }

    @Override
    @Transactional(readOnly = true)
    public List<Map<String, Object>> adminCompanyOptions() {
        return jobRepository.adminCompanyOptions().stream()
                .map(row -> Map.of("id", row[0], "name", row[1])).toList();
    }

    @Override
    @Transactional(readOnly = true)
    public JobDtos.JobFilters filters() {
        // Suy giá trị bằng đúng các hàm của toResponse để ô lọc khớp với thẻ việc làm và câu tìm kiếm.
        Map<String, Long> cities = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        Map<String, Long> levels = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        Map<String, Long> workTypes = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        long total = 0;
        for (Object[] row : jobRepository.openFilterRows()) {
            long count = ((Number) row[5]).longValue();
            total += count;
            String city = deriveCity(firstNonBlank((String) row[0], (String) row[1]));
            if (city != null && !city.isBlank()) {
                cities.merge(city, count, Long::sum);
            }
            String level = firstNonBlank((String) row[2], deriveLevel((String) row[3]));
            levels.merge(level == null || level.isBlank() ? "Junior" : level, count, Long::sum);
            workTypes.merge(workTypeLabel((String) row[4]), count, Long::sum);
        }
        List<JobDtos.FilterOption> skills = jobRepository.openPopularSkills(PageRequest.of(0, POPULAR_SKILLS)).stream()
                .map(row -> new JobDtos.FilterOption((String) row[0], ((Number) row[1]).longValue()))
                .toList();
        return new JobDtos.JobFilters(total, filterOptions(cities), filterOptions(levels), filterOptions(workTypes),
                skills, WorkLocation.OPTIONS);
    }

    private List<JobDtos.FilterOption> filterOptions(Map<String, Long> counts) {
        return counts.entrySet().stream()
                .map(e -> new JobDtos.FilterOption(e.getKey(), e.getValue()))
                .toList();
    }

    private Map<String, Long> jobCounts(List<Object[]> rows, List<String> keys) {
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("ALL", 0L);
        keys.forEach(key -> counts.put(key, 0L));
        for (Object[] row : rows) {
            String key = ((JobStatus) row[0]).name();
            long count = ((Number) row[1]).longValue();
            counts.put("ALL", counts.get("ALL") + count);
            if (counts.containsKey(key)) counts.put(key, count);
        }
        return counts;
    }

    @Override
    @Transactional(readOnly = true)
    public Map<Integer, JobDtos.JobLockStateDto> adminLockStates() {
        Map<Integer, JobDtos.JobLockStateDto> out = new LinkedHashMap<>();
        for (Job j : jobRepository.findByStatus(JobStatus.LOCKED)) {
            out.put(j.getId(), new JobDtos.JobLockStateDto(
                    j.getId(),
                    true,
                    firstNonBlank(j.getLockReason(), "Vi phạm quy định"),
                    orEmpty(j.getLockNote()),
                    j.getLockedAt()
            ));
        }
        return out;
    }

    @Override
    @Transactional
    public JobDtos.JobLockStateDto lockJob(Integer id, String reason, String note) {
        if (isBlank(reason)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Vui lòng chọn lý do khoá tin.");
        }
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        UserPrincipal actor = SecurityUtils.currentUser();

        job.setStatus(JobStatus.LOCKED);
        job.setLockReason(reason.trim());
        job.setLockNote(blankToNull(note));
        job.setLockedAt(LocalDateTime.now());
        job.setLockedBy(actor.getId());
        jobRepository.save(job);

        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        identityClient.recordAuditLog("LOCK_JOB", "Khoá tin", "badge b-danger",
                job.getTitle(), actor.getId(), actor.getEmail());

        if (job.getCreatedById() != null) {
            String trimmedReason = reason.trim();
            NotificationOutbox.publish(
                    outboxWriter,
                    NotificationConstants.RK_JOB_LOCKED,
                    NotificationType.JOB_MODERATION,
                    myCompany.creatorOrAdmins(job),
                    "Tin tuyển dụng bị khoá",
                    job.getTitle() + " · " + trimmedReason,
                    "/recruiter/jobs",
                    Map.of("jobId", job.getId(), "reason", trimmedReason));
        }

        return new JobDtos.JobLockStateDto(job.getId(), true, job.getLockReason(),
                orEmpty(job.getLockNote()), job.getLockedAt());
    }

    @Override
    @Transactional
    public void unlockJob(Integer id) {
        Job job = jobRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        UserPrincipal actor = SecurityUtils.currentUser();

        JobStatus restored = (job.getDeadline() != null && job.getDeadline().isBefore(LocalDateTime.now()))
                ? JobStatus.EXPIRED
                : JobStatus.PUBLISHED;
        job.setStatus(restored);
        job.setLockReason(null);
        job.setLockNote(null);
        job.setLockedAt(null);
        job.setLockedBy(null);
        jobRepository.save(job);

        events.publishEvent(new recruit.demo.service.cvmatch.CvMatchEvents.JobChanged(job.getId()));
        identityClient.recordAuditLog("UNLOCK_JOB", "Mở khoá tin", "badge b-ok",
                job.getTitle(), actor.getId(), actor.getEmail());
    }

    private void ensureCompanyActiveForPublish(Company company) {
        if (company.getStatus() != CompanyStatus.ACTIVE) {
            throw new ApiException(HttpStatus.BAD_REQUEST,
                    "Công ty chưa được duyệt hoạt động (trạng thái hiện tại: " + company.getStatus() + "). Chỉ có thể lưu tin nháp.");
        }
    }

    private static void validateNumbers(BigDecimal salaryMin, BigDecimal salaryMax, BigDecimal minYears,
                                        Integer headcount, Integer interviewQuestions) {
        if (isNegative(salaryMin) || isNegative(salaryMax)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Mức lương không được âm.");
        }
        if (exceeds(salaryMin, MAX_SALARY) || exceeds(salaryMax, MAX_SALARY)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Mức lương quá lớn.");
        }
        if (salaryMin != null && salaryMax != null && salaryMin.compareTo(salaryMax) > 0) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Lương tối thiểu không được lớn hơn lương tối đa.");
        }
        if (isNegative(minYears)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Số năm kinh nghiệm không được âm.");
        }
        if (exceeds(minYears, MAX_YEARS)) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Số năm kinh nghiệm tối đa là " + MAX_YEARS + ".");
        }
        if (headcount != null && headcount < 1) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Số lượng cần tuyển phải từ 1 trở lên.");
        }
        if (interviewQuestions != null && (interviewQuestions < 1 || interviewQuestions > MAX_INTERVIEW_QUESTIONS)) {
            throw new ApiException(HttpStatus.BAD_REQUEST,
                    "Số câu phỏng vấn phải từ 1 đến " + MAX_INTERVIEW_QUESTIONS + ".");
        }
    }

    private static boolean exceeds(BigDecimal value, BigDecimal max) {
        return value != null && value.compareTo(max) > 0;
    }

    private static boolean isNegative(BigDecimal value) {
        return value != null && value.signum() < 0;
    }

    private static void ensureDeadlineAhead(LocalDateTime deadline) {
        if (deadline != null && !deadline.isAfter(LocalDateTime.now())) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Hạn nộp hồ sơ phải ở tương lai.");
        }
    }

    private void attachSkills(Job job, List<String> skillNames, boolean required) {
        if (skillNames == null) {
            return;
        }
        Set<String> seen = new HashSet<>();
        for (String name : skillNames) {
            if (name == null || name.isBlank()) {
                continue;
            }
            String clean = name.trim();
            if (!seen.add(clean.toLowerCase(Locale.ROOT))) {
                continue;
            }
            Skill skill = skillRepository.findByNameIgnoreCase(clean)
                    .orElseGet(() -> skillRepository.save(Skill.builder().name(clean).category("General").build()));
            jobSkillRepository.save(JobSkill.builder().job(job).skill(skill).required(required).build());
        }
    }

    private JobDtos.JobResponse toResponse(Job job) {
        List<JobSkill> skills = jobSkillRepository.findByJobId(job.getId());
        List<String> required = new ArrayList<>();
        List<String> preferred = new ArrayList<>();
        for (JobSkill js : skills) {
            if (js.isRequired()) {
                required.add(js.getSkill().getName());
            } else {
                preferred.add(js.getSkill().getName());
            }
        }

        String location = job.getWorkLocation();
        String city = deriveCity(firstNonBlank(job.getCity(), location));
        boolean hot = job.isHot() || (job.getPostedAt() != null && job.getPostedAt().isAfter(LocalDateTime.now().minusDays(1)));
        String level = firstNonBlank(job.getLevel(), deriveLevel(job.getTitle()));
        long applicantsCount = applicationRepository.countByJobId(job.getId());

        return new JobDtos.JobResponse(
                job.getId(),
                job.getTitle(),
                job.getCompany().getName(),
                job.getCompany().getId(),
                location,
                city,
                job.getEmploymentType(),
                level,
                SalaryFormatter.format(job.getSalaryMin(), job.getSalaryMax(), job.getCurrency()),
                job.getExperienceRequired() != null ? job.getExperienceRequired() : BigDecimal.ZERO,
                job.getStatus(),
                hot,
                job.getDescription(),
                job.getRequirements(),
                job.getResponsibilities(),
                job.getPostedAt(),
                required,
                preferred,
                job.getSalaryMin(),
                job.getSalaryMax(),
                job.getCurrency(),
                job.getHeadcount(),
                job.getBenefits(),
                job.getDeadline(),
                job.getDefaultInterviewQuestions(),
                job.getLockReason(),
                job.getLockNote(),
                job.getLockedAt(),
                applicantsCount,
                job.getCreatedById()
        );
    }

    private void parseSalaryText(String salaryText, Job job) {
        if (salaryText == null || salaryText.isBlank()) {
            return;
        }
        String normalized = salaryText.toLowerCase(Locale.ROOT).replace(',', '.');
        if (normalized.contains("thỏa thuận") || normalized.contains("thoả thuận")) {
            return;
        }
        if (normalized.contains("triệu")) {
            String digits = normalized.replaceAll("[^0-9.\\-–]", " ").trim();
            String[] parts = digits.split("[\\-–]+");
            try {
                if (parts.length >= 1 && !parts[0].isBlank()) {
                    job.setSalaryMin(new BigDecimal(parts[0].trim()).multiply(BigDecimal.valueOf(1_000_000))
                            .setScale(2, RoundingMode.HALF_UP));
                }
                if (parts.length >= 2 && !parts[1].isBlank()) {
                    job.setSalaryMax(new BigDecimal(parts[1].trim()).multiply(BigDecimal.valueOf(1_000_000))
                            .setScale(2, RoundingMode.HALF_UP));
                }
            } catch (NumberFormatException ignored) {
            }
        }
    }

    /** Nhãn hình thức như ô lọc hiển thị; phải khớp với JobRepository.SEARCH_WHERE và workTypeLabel ở frontend. */
    private String workTypeLabel(String raw) {
        if (raw == null || raw.isBlank()) {
            return "Hybrid";
        }
        return switch (raw.trim().toUpperCase(Locale.ROOT)) {
            case "FULL_TIME" -> "Toàn thời gian";
            case "PART_TIME" -> "Bán thời gian";
            case "INTERNSHIP" -> "Thực tập";
            case "CONTRACT" -> "Hợp đồng";
            case "FREELANCE" -> "Freelance";
            case "REMOTE" -> "Remote";
            case "HYBRID" -> "Hybrid";
            case "ONSITE" -> "Tại văn phòng";
            default -> raw;
        };
    }

    private String deriveLevel(String title) {
        if (title == null) {
            return null;
        }
        String t = title.toLowerCase(Locale.ROOT);
        if (t.contains("intern") || t.contains("thực tập")) {
            return "Intern";
        }
        if (t.contains("junior") || t.contains("fresher")) {
            return "Junior";
        }
        if (t.contains("senior") || t.contains("lead")) {
            return "Senior";
        }
        if (t.contains("mid")) {
            return "Mid";
        }
        return null;
    }

    private void ensureOwnsJob(Job job) {
        UserPrincipal principal = SecurityUtils.currentUser();
        if (!principal.belongsTo(job.getCompany().getId())) {
            throw new ApiException(HttpStatus.NOT_FOUND, "Job not found");
        }
    }

    private JobStatus parseStatus(String raw) {
        try {
            return JobStatus.valueOf(raw.trim().toUpperCase(Locale.ROOT));
        } catch (Exception ex) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Invalid job status");
        }
    }

    private JobStatus parseStatusOrNull(String raw) {
        if (raw == null || raw.isBlank() || "ALL".equalsIgnoreCase(raw.trim())) {
            return null;
        }
        return parseStatus(raw);
    }

    private boolean isBlank(String s) {
        return s == null || s.isBlank();
    }

    private String blankToNull(String value) {
        return isBlank(value) ? null : value.trim();
    }

    private String orEmpty(String value) {
        return value == null ? "" : value;
    }

    private String firstNonBlank(String a, String b) {
        if (!isBlank(a)) {
            return a.trim();
        }
        if (!isBlank(b)) {
            return b.trim();
        }
        return null;
    }
}
