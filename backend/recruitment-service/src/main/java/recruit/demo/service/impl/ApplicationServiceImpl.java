package recruit.demo.service.impl;

import recruit.demo.dto.FileLinkDto;
import recruit.demo.storage.ObjectKeys;
import recruit.demo.storage.StorageService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.hibernate.exception.ConstraintViolationException;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.IdentityClient;
import recruit.demo.client.InterviewServiceClient;
import recruit.demo.dto.ApplicationDtos.*;
import recruit.demo.dto.CandidateProfileDto;
import recruit.demo.dto.CvFieldValue;
import recruit.demo.dto.CvFormResponse;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.ServiceDtos.UserSnapshot;
import recruit.demo.entity.*;
import recruit.demo.enums.ApplicationStatus;
import recruit.demo.enums.NotificationType;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.*;
import recruit.demo.security.SecurityUtils;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.ApplicationService;
import recruit.demo.service.CvService;
import recruit.demo.service.cvmatch.CvMatchMatching;
import tools.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.*;

@Slf4j
@Service
@RequiredArgsConstructor
public class ApplicationServiceImpl implements ApplicationService {

    private final IdentityClient identityClient;
    private final StorageService storageService;
    private final JobApplicationRepository applicationRepository;
    private final JobRepository jobRepository;
    private final CandidateProfileRepository candidateProfileRepository;
    private final ApplicationStatusHistoryRepository historyRepository;
    private final ApplicationNoteRepository noteRepository;
    private final CvDataRepository cvDataRepository;
    private final MatchingResultRepository matchingResultRepository;
    private final JobSkillRepository jobSkillRepository;
    private final ObjectMapper objectMapper;
    private final CvDocumentRepository cvDocumentRepository;
    private final ObjectProvider<OutboxWriter> outboxWriter;
    private final InterviewServiceClient interviews;
    private final CvMatchMatching matching;
    private final CompanyScope companyScope;

    @org.springframework.beans.factory.annotation.Value("${app.recruitment.ranking.interview-weight:0.4}")
    private BigDecimal interviewWeight;

    @Override
    @Transactional
    public ApplicationResponse apply(Integer jobId, ApplyRequest request) {
        CandidateProfile candidate = requireCandidate();
        Job job = jobRepository.findById(jobId)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Job not found"));
        if (!job.isOpenForApplications()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Tin tuyển dụng không còn nhận hồ sơ");
        }
        if (applicationRepository.findByJobIdAndCandidateId(jobId, candidate.getId()).isPresent()) {
            throw alreadyApplied();
        }

        CvDocument cv = resolveApplyCv(candidate, request != null ? request.cvDocumentId() : null);
        JobApplication application = JobApplication.builder()
                .job(job)
                .candidate(candidate)
                .cvId(cv.getId())
                .submittedCv(objectMapper.writeValueAsString(snapshotOf(cv)))
                .submittedCvFileKey(currentFileKey(cv))
                .status(ApplicationStatus.SUBMITTED)
                .coverLetter(request != null ? request.coverLetter() : null)
                .build();
        try {
            applicationRepository.saveAndFlush(application);
        } catch (DataIntegrityViolationException ex) {
            // Hai lần nộp cùng lúc đều qua được kiểm tra ở trên; UNIQUE (candidate_id, job_id) chặn lần sau.
            if (ex.getCause() instanceof ConstraintViolationException) throw alreadyApplied();
            throw ex;
        }

        UserPrincipal principal = SecurityUtils.currentUser();
        historyRepository.save(ApplicationStatusHistory.builder()
                .application(application)
                .fromStatus(null)
                .toStatus(ApplicationStatus.SUBMITTED.name())
                .note(null)
                .actorUserId(principal.getId())
                .actorName("Ứng viên")
                .build());

        ApplicationResponse response = toResponse(application);
        NotificationOutbox.publish(
                outboxWriter,
                NotificationConstants.RK_APPLICATION_SUBMITTED,
                NotificationType.APPLICATION_RECEIVED,
                recruitersOf(job),
                "Đơn ứng tuyển mới",
                response.candidateName() + " · " + job.getTitle(),
                "/recruiter/candidates/" + application.getId(),
                Map.of("applicationId", application.getId(), "jobId", job.getId()));
        return response;
    }

    /** Người nhận thông báo đơn mới. Không tra được thành viên công ty thì báo người tạo tin, không chặn việc nộp đơn. */
    private List<Integer> recruitersOf(Job job) {
        try {
            return companyScope.creatorOrAdmins(job);
        } catch (RuntimeException ex) {
            log.warn("Không tra được thành viên công ty {} để báo đơn mới", job.getCompany().getId(), ex);
            return List.of(job.getCreatedById());
        }
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<ApplicationResponse> myApplications(Pageable pageable) {
        CandidateProfile candidate = requireCandidate();
        Page<JobApplication> page = applicationRepository.findByCandidateIdOrderByAppliedAtDesc(candidate.getId(), pageable);
        return PageResponse.toPageResponse(page, this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<ApplicationResponse> myApplications(String status, String sort, Pageable pageable) {
        List<ApplicationStatus> statuses;
        if (status == null || status.isBlank() || "ALL".equalsIgnoreCase(status.trim())) {
            statuses = Arrays.asList(ApplicationStatus.values());
        } else {
            statuses = Arrays.stream(status.split(",", -1)).map(this::parseStatus).distinct().toList();
        }
        boolean old = false;
        if (sort != null && !sort.isBlank()) {
            if (!"new".equalsIgnoreCase(sort.trim()) && !"old".equalsIgnoreCase(sort.trim())) {
                throw new ApiException(HttpStatus.BAD_REQUEST, "Thứ tự sắp xếp không hợp lệ.");
            }
            old = "old".equalsIgnoreCase(sort.trim());
        }
        return PageResponse.toPageResponse(applicationRepository.searchMine(requireCandidate().getId(), statuses, old, pageable),
                this::toResponse);
    }

    @Override
    @Transactional(readOnly = true)
    public Map<String, Long> myApplicationCounts() {
        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("ALL", 0L);
        for (ApplicationStatus status : ApplicationStatus.values()) counts.put(status.name(), 0L);
        for (Object[] row : applicationRepository.countMine(requireCandidate().getId())) {
            long count = ((Number) row[1]).longValue();
            counts.put(((ApplicationStatus) row[0]).name(), count);
            counts.put("ALL", counts.get("ALL") + count);
        }
        return counts;
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<ApplicationResponse> recruiterApplications(Pageable pageable) {
        return recruiterApplications(null, null, null, pageable);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<ApplicationResponse> recruiterApplications(String statusRaw, Integer jobId, Integer minMatchScore, Pageable pageable) {
        return recruiterApplications(statusRaw, jobId, minMatchScore, pageable, false, false);
    }

    @Override
    @Transactional(readOnly = true)
    public PageResponse<ApplicationResponse> recruiterApplications(String statusRaw, Integer jobId, Integer minMatchScore,
                                                                   Pageable pageable, boolean rank, boolean resultsOnly) {
        UserPrincipal principal = SecurityUtils.currentUser();
        if ((rank || resultsOnly) && !principal.hasPermission("COM_INTERVIEW_RESULTS:VIEW")) {
            throw new ApiException(HttpStatus.FORBIDDEN, "Interview result permission required");
        }
        if (rank && !resultsOnly) {
            BigDecimal weight = interviewWeight.max(BigDecimal.ZERO).min(BigDecimal.ONE);
            return PageResponse.toPageResponse(
                    applicationRepository.rankForCompany(principal.getCompanyId(), weight, pageable),
                    row -> toResponse(row.getApplication(), row.getRankingScore()));
        }
        if (resultsOnly) {
            return PageResponse.toPageResponse(
                    applicationRepository.findForCompany(principal.getCompanyId(), true, pageable),
                    this::toResponse);
        }
        ApplicationStatus status = parseStatusOrNull(statusRaw);
        Page<JobApplication> page = applicationRepository.findForCompanyFiltered(principal.getCompanyId(), status, jobId, pageable);
        PageResponse<ApplicationResponse> res = PageResponse.toPageResponse(page, this::toResponse);
        if (minMatchScore != null && minMatchScore > 0) {
            List<ApplicationResponse> filtered = res.getContent().stream()
                    .filter(a -> a.matchScore() != null && a.matchScore() >= minMatchScore)
                    .toList();
            res.setContent(filtered);
        }
        return res;
    }

    @Override
    @Transactional(readOnly = true)
    public ApplicationDetailResponse getDetail(Integer id) {
        JobApplication app = requireApplication(id);
        boolean isRecruiter = ensureCanAccess(app);
        return toDetailResponse(app, isRecruiter);
    }

    @Override
    @Transactional
    public ApplicationDetailResponse updateStatus(Integer id, String statusRaw, String note) {
        JobApplication app = requireApplication(id);
        ensureRecruiterOwns(app);
        UserPrincipal actor = SecurityUtils.currentUser();
        ApplicationStatus next = parseStatus(statusRaw);
        transitionStatus(app, next, note, actor);
        return toDetailResponse(app, true);
    }

    @Override
    @Transactional
    public List<ApplicationResponse> bulkUpdateStatus(List<Integer> applicationIds, String statusRaw, String note) {
        UserPrincipal actor = SecurityUtils.currentUser();
        ApplicationStatus next = parseStatus(statusRaw);
        List<ApplicationResponse> updated = new ArrayList<>();
        for (Integer id : applicationIds) {
            JobApplication app = requireApplication(id);
            ensureRecruiterOwns(app);
            transitionStatus(app, next, note, actor);
            updated.add(toResponse(app));
        }
        return updated;
    }

    @Override
    @Transactional
    public ApplicationDetailResponse withdraw(Integer id) {
        JobApplication app = requireApplication(id);
        CandidateProfile candidate = requireCandidate();
        if (!app.getCandidate().getId().equals(candidate.getId())) {
            throw new ApiException(HttpStatus.NOT_FOUND, "Application not found");
        }
        ApplicationStatus cur = app.getStatus();
        if (cur == ApplicationStatus.HIRED || cur == ApplicationStatus.REJECTED || cur == ApplicationStatus.WITHDRAWN) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Không thể rút đơn đã kết thúc.");
        }
        UserPrincipal principal = SecurityUtils.currentUser();
        app.setStatus(ApplicationStatus.WITHDRAWN);
        applicationRepository.save(app);

        historyRepository.save(ApplicationStatusHistory.builder()
                .application(app)
                .fromStatus(cur.name())
                .toStatus(ApplicationStatus.WITHDRAWN.name())
                .note("Ứng viên tự rút đơn")
                .actorUserId(principal.getId())
                .actorName("Ứng viên")
                .build());
        return toDetailResponse(app, false);
    }

    @Override
    @Transactional
    public ApplicationDetailResponse saveNote(Integer id, int rating, String internalNote) {
        JobApplication app = requireApplication(id);
        ensureRecruiterOwns(app);
        if (rating < 0 || rating > 5) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Điểm đánh giá phải từ 0 đến 5.");
        }
        UserPrincipal actor = SecurityUtils.currentUser();
        ApplicationNote note = noteRepository.findByApplicationId(id)
                .orElseGet(() -> ApplicationNote.builder().application(app).build());
        note.setRating(rating);
        note.setInternalNote(internalNote == null ? "" : internalNote.trim());
        note.setUpdatedBy(actor.getId());
        ApplicationNote saved = noteRepository.save(note);
        return toDetailResponse(app, true, saved);
    }

    @Override
    @Transactional(readOnly = true)
    public List<ApplicationHistoryDto> history(Integer id) {
        JobApplication app = requireApplication(id);
        ensureCanAccess(app);
        return buildHistory(app);
    }

    @Override
    @Transactional(readOnly = true)
    public FileLinkDto loadCvFile(Integer id) {
        JobApplication app = requireApplication(id);
        ensureCanAccess(app);
        Integer candidateId = app.getCandidate().getId();
        CvFormResponse submitted = submittedCv(app);
        if (submitted != null) {
            String submittedKey = app.getSubmittedCvFileKey();
            if (submittedKey == null) {
                throw new ApiException(HttpStatus.NOT_FOUND, "CV gửi kèm đơn không có tệp.");
            }
            return storageService.presignGet(submittedKey, submittedFileName(app, submitted), false);
        }
        String key = cvValue(candidateId, app.getCvId(), CvService.FILE_URL);
        if (!key.isBlank()) {
            if (!ObjectKeys.isObjectKey(key)) {
                throw new ApiException(HttpStatus.NOT_FOUND, "Tệp CV chưa được chuyển lên kho lưu trữ.");
            }
            String fileName = cvValue(candidateId, app.getCvId(), CvService.FILE_NAME);
            return storageService.presignGet(key, fileName.isBlank() ? "cv-ung-vien-" + app.getId() + ".pdf" : fileName, false);
        }
        CvDocument doc = resolveCvDocument(candidateId, app.getCvId()).orElse(null);
        String generatedKey = doc != null ? doc.getGeneratedPdfKey() : null;
        if (generatedKey != null && !generatedKey.isBlank() && ObjectKeys.isObjectKey(generatedKey)) {
            return storageService.presignGet(generatedKey, generatedDownloadName(doc.getTitle(), app.getId()), false);
        }
        throw new ApiException(HttpStatus.NOT_FOUND, "Ứng viên chưa tải lên tệp CV.");
    }

    private void transitionStatus(JobApplication app, ApplicationStatus next, String note, UserPrincipal actor) {
        ApplicationStatus cur = app.getStatus();
        if (cur == next) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Đơn đã ở trạng thái " + statusLabel(next));
        }
        boolean allowed = switch (cur) {
            case SUBMITTED -> next == ApplicationStatus.REVIEWING || next == ApplicationStatus.INTERVIEW || next == ApplicationStatus.REJECTED;
            case REVIEWING -> next == ApplicationStatus.INTERVIEW || next == ApplicationStatus.HIRED || next == ApplicationStatus.REJECTED;
            case INTERVIEW -> next == ApplicationStatus.HIRED || next == ApplicationStatus.REJECTED;
            case HIRED, REJECTED, WITHDRAWN -> false;
        };
        if (!allowed) {
            throw new ApiException(HttpStatus.BAD_REQUEST,
                    "Không thể chuyển trạng thái từ " + statusLabel(cur) + " sang " + statusLabel(next));
        }

        app.setStatus(next);
        applicationRepository.save(app);

        String actorName = actor.getFullName() != null && !actor.getFullName().isBlank()
                ? actor.getFullName()
                : actor.getEmail();
        historyRepository.save(ApplicationStatusHistory.builder()
                .application(app)
                .fromStatus(cur.name())
                .toStatus(next.name())
                .note(note == null || note.isBlank() ? null : note.trim())
                .actorUserId(actor.getId())
                .actorName(actorName)
                .build());

        if (next == ApplicationStatus.INTERVIEW || next == ApplicationStatus.REVIEWING
                || next == ApplicationStatus.HIRED || next == ApplicationStatus.REJECTED) {
            boolean interview = next == ApplicationStatus.INTERVIEW;
            NotificationOutbox.publish(
                    outboxWriter,
                    NotificationConstants.RK_APPLICATION_STATUS_CHANGED,
                    interview ? NotificationType.INTERVIEW_INVITE : NotificationType.APPLICATION_STATUS,
                    List.of(app.getCandidate().getUserId()),
                    interview ? "Lời mời phỏng vấn" : "Đơn ứng tuyển " + statusLabel(next),
                    app.getJob().getTitle() + " · " + app.getJob().getCompany().getName(),
                    "/candidate/applications",
                    Map.of("applicationId", app.getId(), "status", next.name()));
        }
    }

    @Override
    @Transactional(readOnly = true)
    public ApplicationResponse recruiterApplication(Integer id) {
        return toResponse(requireRecruiterApplication(id));
    }

    @Override
    @Transactional(readOnly = true)
    public recruit.demo.dto.ServiceDtos.InterviewResult latestInterview(Integer id) {
        JobApplication application = requireRecruiterApplication(id);
        return interviews.latestResult(id, application.getJob().getId(), application.getCandidate().getUserId());
    }

    @Override
    @Transactional(readOnly = true)
    public ApplicationMatch applicationMatch(Integer id) {
        JobApplication application = requireRecruiterApplication(id);
        return matchingResultRepository.findFirstByJobIdAndCandidateIdAndEngineAndDirection(
                        application.getJob().getId(), application.getCandidate().getId(),
                        CvMatchMatching.ENGINE, CvMatchMatching.TO_CV)
                .map(matching::applicationMatch)
                .orElse(null);
    }

    @Override
    @Transactional
    public ApplicationResponse updateRecruiterStatus(Integer id, ApplicationStatus target) {
        updateStatus(id, target.name(), null);
        return toResponse(requireApplication(id));
    }

    @Override
    @Transactional(readOnly = true)
    public ReviewDetails review(Integer id) {
        JobApplication application = requireRecruiterApplication(id);
        List<StatusEntry> history = new ArrayList<>(historyRepository
                .findByApplicationIdOrderByCreatedAtDescIdDesc(id).stream()
                .map(row -> new StatusEntry(parseStatus(row.getToStatus()), row.getCreatedAt()))
                .toList());
        history.add(new StatusEntry(ApplicationStatus.SUBMITTED, application.getAppliedAt()));
        CvFormResponse cv = null;
        if (application.getSubmittedCv() != null && !application.getSubmittedCv().isBlank()) {
            try {
                cv = objectMapper.readValue(application.getSubmittedCv(), CvFormResponse.class);
            } catch (RuntimeException ignored) {
                cv = null;
            }
        }
        return new ReviewDetails(cv, application.getReviewRating(), application.getReviewNote(), history);
    }

    @Override
    @Transactional
    public void updateReview(Integer id, ReviewRequest request) {
        JobApplication application = applicationRepository.findForUpdate(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Application not found"));
        ensureRecruiterOwns(application);
        application.setReviewRating(request.rating());
        application.setReviewNote(request.note());
    }

    private JobApplication requireRecruiterApplication(Integer id) {
        UserPrincipal principal = SecurityUtils.currentUser();
        return applicationRepository.findById(id)
                .filter(application -> principal.belongsTo(application.getJob().getCompany().getId()))
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Application not found"));
    }

    private ApplicationResponse toResponse(JobApplication app) {
        return toResponse(app, null);
    }

    private ApplicationResponse toResponse(JobApplication app, BigDecimal rankingScore) {
        Integer score = matchingResultRepository
                .findFirstByJobIdAndCandidateIdOrderByCreatedAtDesc(app.getJob().getId(), app.getCandidate().getId())
                .map(m -> toPercent(m.getOverallScore()))
                .orElse(null);
        boolean canSeeInterview = SecurityUtils.currentUser().hasPermission("COM_INTERVIEW_RESULTS:VIEW");
        return new ApplicationResponse(
                app.getId(),
                app.getJob().getId(),
                app.getJob().getTitle(),
                app.getJob().getCompany().getName(),
                app.getCandidate().getId(),
                resolveCandidateName(app.getCandidate().getUserId()),
                app.getCvId(),
                app.getStatus(),
                app.getCoverLetter(),
                app.getAppliedAt(),
                score,
                canSeeInterview ? app.getInterviewScore() : null,
                rankingScore,
                app.getStatus() == ApplicationStatus.INTERVIEW && app.getJob().isOpenForApplications()
        );
    }

    private ApplicationDetailResponse toDetailResponse(JobApplication app, boolean isRecruiter) {
        ApplicationNote noteEntity = isRecruiter
                ? noteRepository.findByApplicationId(app.getId()).orElse(null)
                : null;
        return toDetailResponse(app, isRecruiter, noteEntity);
    }

    private ApplicationDetailResponse toDetailResponse(JobApplication app, boolean isRecruiter, ApplicationNote noteEntity) {
        CandidateProfile candidate = app.getCandidate();
        UserSnapshot snap = resolveUserSnapshot(candidate.getUserId());
        String candidateName = snap != null && snap.fullName() != null ? snap.fullName() : "Ứng viên #" + candidate.getId();

        CvFormResponse submitted = submittedCv(app);
        boolean hasCvFile;
        String resolvedCvFileName;
        if (submitted != null) {
            hasCvFile = app.getSubmittedCvFileKey() != null;
            resolvedCvFileName = hasCvFile ? submittedFileName(app, submitted) : null;
        } else {
            String cvFileName = cvValue(candidate.getId(), app.getCvId(), CvService.FILE_NAME);
            String cvFileUrl = cvValue(candidate.getId(), app.getCvId(), CvService.FILE_URL);
            CvDocument cvDoc = cvFileUrl.isBlank() ? resolveCvDocument(candidate.getId(), app.getCvId()).orElse(null) : null;
            boolean hasGeneratedPdf = cvDoc != null
                    && cvDoc.getGeneratedPdfKey() != null
                    && !cvDoc.getGeneratedPdfKey().isBlank()
                    && ObjectKeys.isObjectKey(cvDoc.getGeneratedPdfKey());
            hasCvFile = !cvFileUrl.isBlank() || hasGeneratedPdf;
            resolvedCvFileName = !cvFileName.isBlank()
                    ? cvFileName
                    : (hasGeneratedPdf ? generatedDownloadName(cvDoc.getTitle(), app.getId()) : null);
        }

        MatchingResult match = matchingResultRepository
                .findFirstByJobIdAndCandidateIdOrderByCreatedAtDesc(app.getJob().getId(), candidate.getId())
                .orElse(null);

        ApplicationCvDto cvDto = buildCvDto(candidate, app.getCvId(), submitted, snap, app.getJob(), match);
        ApplicationMatchDto matchDto = buildMatchDto(match);
        List<ApplicationHistoryDto> historyList = buildHistory(app);

        return new ApplicationDetailResponse(
                app.getId(),
                app.getJob().getId(),
                app.getJob().getTitle(),
                app.getJob().getCompany().getName(),
                candidate.getId(),
                candidateName,
                app.getCvId(),
                resolvedCvFileName,
                hasCvFile,
                app.getStatus(),
                app.getCoverLetter(),
                app.getAppliedAt(),
                noteEntity != null ? noteEntity.getRating() : 0,
                noteEntity != null ? noteEntity.getInternalNote() : null,
                cvDto,
                matchDto,
                historyList
        );
    }

    private ApplicationCvDto buildCvDto(CandidateProfile candidate, Integer cvId, CvFormResponse submitted,
                                       UserSnapshot snap, Job job, MatchingResult match) {
        CandidateProfileDto parsed = submitted != null
                ? submitted.getProfile()
                : parseProfile(cvValue(candidate.getId(), cvId, CvService.PROFILE_JSON));

        String roleTitle = candidate.getHeadline() != null && !candidate.getHeadline().isBlank()
                ? candidate.getHeadline()
                : job.getTitle();
        String yearsLabel = candidate.getYearsOfExperience() != null
                ? candidate.getYearsOfExperience().stripTrailingZeros().toPlainString() + " năm kinh nghiệm"
                : "Chưa cập nhật";
        String email = snap != null && snap.email() != null ? snap.email() : "";
        String phone = snap != null && snap.phone() != null ? snap.phone() : "";
        // Tóm tắt của tài khoản đổi theo CV chính hiện tại nên không dùng cho đơn đã có bản chụp.
        String summary = submitted != null
                ? String.join("\n", cvLines(candidate.getId(), cvId, submitted, "Tóm tắt"))
                : candidate.getSummary() != null ? candidate.getSummary() : "";

        List<ApplicationExperienceItem> exps = new ArrayList<>();
        String education = "";
        List<String> allSkills = new ArrayList<>();

        if (parsed != null) {
            if (parsed.getPersonal_info() != null) {
                if (email.isBlank() && parsed.getPersonal_info().getEmail() != null) email = parsed.getPersonal_info().getEmail();
                if (phone.isBlank() && parsed.getPersonal_info().getPhone() != null) phone = parsed.getPersonal_info().getPhone();
            }
            if (summary.isBlank() && parsed.getObjective() != null) summary = parsed.getObjective();
            if (parsed.getExperience() != null) {
                for (var we : parsed.getExperience()) {
                    String title = (we.getJob_title() != null ? we.getJob_title() : "Vị trí")
                            + (we.getCompany() != null && !we.getCompany().isBlank() ? " · " + we.getCompany() : "");
                    String period = (we.getStart_date() != null ? we.getStart_date() : "")
                            + (we.getEnd_date() != null ? " – " + we.getEnd_date() : " – nay");
                    String desc = we.getDescription() != null ? String.join("; ", we.getDescription()) : "";
                    exps.add(new ApplicationExperienceItem(title, we.getCompany(), period.trim(), desc));
                }
            }
            if (parsed.getEducation() != null && !parsed.getEducation().isEmpty()) {
                var ed = parsed.getEducation().get(0);
                education = String.join(" · ", Arrays.stream(new String[]{
                        ed.getSchool(), ed.getMajor(),
                        ed.getStart_year() != null || ed.getEnd_year() != null
                                ? (ed.getStart_year() != null ? ed.getStart_year() : "") + " – " + (ed.getEnd_year() != null ? ed.getEnd_year() : "")
                                : null
                }).filter(s -> s != null && !s.isBlank()).toList());
            }
            if (parsed.getSkills() != null) {
                allSkills.addAll(parsed.getSkills());
            }
        }

        if (exps.isEmpty()) {
            for (String line : cvLines(candidate.getId(), cvId, submitted, "Kinh nghiệm")) {
                exps.add(new ApplicationExperienceItem(line, "", "", ""));
            }
        }
        if (education.isBlank()) {
            List<String> eds = cvLines(candidate.getId(), cvId, submitted, "Học vấn");
            if (!eds.isEmpty()) education = String.join(" · ", eds);
        }
        if (allSkills.isEmpty()) {
            for (String line : cvLines(candidate.getId(), cvId, submitted, "Kỹ năng")) {
                for (String token : line.split("[,;\\n]+")) {
                    if (!token.isBlank()) allSkills.add(token.trim());
                }
            }
        }

        List<String> matched = match != null && match.getMatchedSkills() != null ? match.getMatchedSkills() : List.of();
        Set<String> matchedLower = new HashSet<>();
        matched.forEach(s -> matchedLower.add(s.toLowerCase(Locale.ROOT)));
        if (matched.isEmpty()) {
            Set<String> reqLower = new HashSet<>();
            jobSkillRepository.findByJobId(job.getId()).forEach(js -> reqLower.add(js.getSkill().getName().toLowerCase(Locale.ROOT)));
            List<String> computedMatched = new ArrayList<>();
            for (String s : allSkills) {
                if (reqLower.contains(s.toLowerCase(Locale.ROOT))) {
                    computedMatched.add(s);
                    matchedLower.add(s.toLowerCase(Locale.ROOT));
                }
            }
            matched = computedMatched;
        }
        List<String> other = allSkills.stream()
                .filter(s -> !matchedLower.contains(s.toLowerCase(Locale.ROOT)))
                .distinct()
                .toList();

        return new ApplicationCvDto(roleTitle, yearsLabel, email, phone, summary, exps, education, matched, other);
    }

    private ApplicationMatchDto buildMatchDto(MatchingResult match) {
        if (match == null) {
            return null;
        }
        int overall = toPercent(match.getOverallScore());
        int semantic = toPercent(match.getSemanticScore());
        int skills = toPercent(match.getSkillsScore());
        int exp = toPercent(match.getExperienceScore());
        return new ApplicationMatchDto(
                overall,
                List.of(
                        new MatchBreakdownItem("Ngữ nghĩa / Chức danh", semantic),
                        new MatchBreakdownItem("Kỹ năng", skills),
                        new MatchBreakdownItem("Kinh nghiệm", exp)
                ),
                match.getMissingSkills() != null ? match.getMissingSkills() : List.of()
        );
    }

    private List<ApplicationHistoryDto> buildHistory(JobApplication app) {
        List<ApplicationStatusHistory> rows = historyRepository.findByApplicationIdOrderByCreatedAtDescIdDesc(app.getId());
        if (rows.isEmpty()) {
            return List.of(new ApplicationHistoryDto(
                    0,
                    null,
                    app.getStatus().name(),
                    statusLabel(app.getStatus()),
                    app.getAppliedAt(),
                    "Ứng viên",
                    null
            ));
        }
        return rows.stream()
                .map(h -> new ApplicationHistoryDto(
                        h.getId(),
                        h.getFromStatus(),
                        h.getToStatus(),
                        statusLabelRaw(h.getToStatus()),
                        h.getCreatedAt(),
                        h.getActorName() != null ? h.getActorName() : "Hệ thống",
                        h.getNote()
                ))
                .toList();
    }

    private boolean ensureCanAccess(JobApplication app) {
        UserPrincipal principal = SecurityUtils.currentUser();
        if (principal.belongsTo(app.getJob().getCompany().getId())) {
            return true;
        }
        if (app.getCandidate().getUserId().equals(principal.getId())) {
            return false;
        }
        throw new ApiException(HttpStatus.NOT_FOUND, "Application not found");
    }

    private void ensureRecruiterOwns(JobApplication app) {
        UserPrincipal principal = SecurityUtils.currentUser();
        if (!principal.belongsTo(app.getJob().getCompany().getId())) {
            throw new ApiException(HttpStatus.NOT_FOUND, "Application not found");
        }
    }

    private JobApplication requireApplication(Integer id) {
        return applicationRepository.findById(id)
                .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Application not found"));
    }

    private CandidateProfile requireCandidate() {
        UserPrincipal principal = SecurityUtils.currentUser();
        return candidateProfileRepository.findByUserId(principal.getId())
                .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "Candidate profile not found"));
    }

    private UserSnapshot resolveUserSnapshot(Integer userId) {
        try {
            return identityClient.get(userId);
        } catch (Exception ex) {
            return null;
        }
    }

    private String resolveCandidateName(Integer userId) {
        UserSnapshot snap = resolveUserSnapshot(userId);
        return snap != null && snap.fullName() != null ? snap.fullName() : "Ứng viên #" + userId;
    }

    /**
     * CV mà ứng viên chọn khi ứng tuyển. Bỏ trống thì dùng CV chính. Đơn bắt buộc có CV:
     * CV phải thuộc ứng viên và đã có nội dung (trích xuất xong, hoặc tạo từ form và đã lưu).
     */
    private CvDocument resolveApplyCv(CandidateProfile candidate, Integer cvDocumentId) {
        CvDocument cv = cvDocumentId == null
                ? cvDocumentRepository.findFirstByCandidateIdAndMainTrue(candidate.getId())
                        .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "Hãy tải lên hoặc tạo CV trước khi ứng tuyển"))
                : cvDocumentRepository.findByIdAndCandidateId(cvDocumentId, candidate.getId())
                        .orElseThrow(() -> new ApiException(HttpStatus.BAD_REQUEST, "CV đã chọn không hợp lệ"));
        if (!"COMPLETED".equals(cvValue(candidate.getId(), cv.getId(), CvService.PARSING_STATUS))) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "CV chưa có nội dung, hãy hoàn thiện CV trước khi ứng tuyển");
        }
        return cv;
    }

    private static ApiException alreadyApplied() {
        return new ApiException(HttpStatus.CONFLICT, "Bạn đã ứng tuyển tin này rồi");
    }

    /** Bản chụp nội dung CV lúc nộp: ứng viên sửa CV về sau không làm đổi đơn đã gửi. */
    private CvFormResponse snapshotOf(CvDocument cv) {
        Map<String, List<String>> values = new LinkedHashMap<>();
        cvDataRepository.findByCvId(cv.getId()).stream()
                .filter(row -> row.getValue() != null && !row.getValue().isBlank())
                .sorted(Comparator.comparing(CvData::getId))
                .forEach(row -> values.computeIfAbsent(row.getField(), k -> new ArrayList<>()).add(row.getValue().trim()));
        String fileName = first(values.remove(CvService.FILE_NAME));
        String fileUrl = first(values.remove(CvService.FILE_URL));
        String status = first(values.remove(CvService.PARSING_STATUS));
        CandidateProfileDto profile = parseProfile(first(values.remove(CvService.PROFILE_JSON)));
        return CvFormResponse.builder()
                .cvId(cv.getId())
                .title(cv.getTitle())
                .main(cv.isMain())
                .fileName(fileName)
                .parsingStatus(status)
                .analyzed(true)
                .fields(values.entrySet().stream().map(e -> new CvFieldValue(e.getKey(), e.getValue())).toList())
                .profile(profile)
                .templateId(cv.getTemplateId())
                .hasGeneratedPdf(fileUrl == null && cv.getGeneratedPdfKey() != null && !cv.getGeneratedPdfKey().isBlank())
                .build();
    }

    /** Tệp ứng viên tải lên, không có thì PDF sinh từ mẫu; null nếu CV chưa có tệp nào trên kho lưu trữ. */
    private String currentFileKey(CvDocument cv) {
        String uploaded = cvValue(cv.getCandidateId(), cv.getId(), CvService.FILE_URL);
        String key = uploaded.isBlank() ? cv.getGeneratedPdfKey() : uploaded;
        return ObjectKeys.isObjectKey(key) ? key : null;
    }

    /** Bản chụp CV của đơn; null với đơn nộp trước khi có bản chụp. */
    private CvFormResponse submittedCv(JobApplication app) {
        String json = app.getSubmittedCv();
        return json == null || json.isBlank() ? null : objectMapper.readValue(json, CvFormResponse.class);
    }

    private String submittedFileName(JobApplication app, CvFormResponse submitted) {
        String name = submitted.getFileName();
        return name != null ? name : generatedDownloadName(submitted.getTitle(), app.getId());
    }

    private CandidateProfileDto parseProfile(String json) {
        if (json == null || json.isBlank()) return null;
        try {
            return objectMapper.readValue(json, CandidateProfileDto.class);
        } catch (RuntimeException ex) {
            return null;
        }
    }

    private static String first(List<String> values) {
        return values == null ? null : values.get(0);
    }

    /** cvId = CV gắn với đơn; null (đơn cũ) thì đọc CV chính của ứng viên. */
    private List<CvData> cvRows(Integer candidateId, Integer cvId, String field) {
        return cvId != null
                ? cvDataRepository.findByCvIdAndFieldOrderByIdAsc(cvId, field)
                : cvDataRepository.findByCandidateIdAndFieldOrderByIdAsc(candidateId, field);
    }

    private String cvValue(Integer candidateId, Integer cvId, String field) {
        return cvRows(candidateId, cvId, field).stream()
                .map(CvData::getValue)
                .filter(v -> v != null && !v.isBlank())
                .findFirst()
                .orElse("");
    }

    private List<String> cvLines(Integer candidateId, Integer cvId, CvFormResponse submitted, String field) {
        if (submitted != null) {
            return submitted.getFields().stream()
                    .filter(item -> field.equals(item.getField()))
                    .flatMap(item -> item.getValues().stream())
                    .toList();
        }
        return cvRows(candidateId, cvId, field).stream()
                .map(CvData::getValue)
                .filter(v -> v != null && !v.isBlank())
                .map(String::trim)
                .toList();
    }

    private Optional<CvDocument> resolveCvDocument(Integer candidateId, Integer cvId) {
        return cvId != null
                ? cvDocumentRepository.findByIdAndCandidateId(cvId, candidateId)
                : cvDocumentRepository.findFirstByCandidateIdAndMainTrue(candidateId);
    }

    private String generatedDownloadName(String title, Integer appId) {
        if (title == null || title.isBlank()) {
            return "cv-ung-vien-" + appId + ".pdf";
        }
        String clean = title.trim().replaceAll("[\\\\/:*?\"<>|]+", "_");
        if (clean.isEmpty()) {
            return "cv-ung-vien-" + appId + ".pdf";
        }
        return clean.toLowerCase(Locale.ROOT).endsWith(".pdf") ? clean : clean + ".pdf";
    }

    private int toPercent(BigDecimal score) {
        if (score == null) return 0;
        return Math.min(100, Math.max(0, Math.round(score.multiply(BigDecimal.valueOf(100)).floatValue())));
    }

    private ApplicationStatus parseStatus(String raw) {
        try {
            return ApplicationStatus.valueOf(raw.trim().toUpperCase(Locale.ROOT));
        } catch (Exception ex) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Trạng thái đơn không hợp lệ.");
        }
    }

    private ApplicationStatus parseStatusOrNull(String raw) {
        if (raw == null || raw.isBlank() || "ALL".equalsIgnoreCase(raw.trim())) {
            return null;
        }
        return parseStatus(raw);
    }

    private String statusLabel(ApplicationStatus s) {
        return switch (s) {
            case SUBMITTED -> "Đã nộp";
            case REVIEWING -> "Đang xem xét";
            case INTERVIEW -> "Mời phỏng vấn";
            case HIRED -> "Trúng tuyển";
            case REJECTED -> "Từ chối";
            case WITHDRAWN -> "Đã rút";
        };
    }

    private String statusLabelRaw(String raw) {
        try {
            return statusLabel(ApplicationStatus.valueOf(raw));
        } catch (Exception ex) {
            return raw;
        }
    }
}
