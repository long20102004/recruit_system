package recruit.demo.service.impl;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.client.IdentityClient;
import recruit.demo.client.InterviewServiceClient;
import recruit.demo.service.cvmatch.CvMatchMatching;
import recruit.demo.dto.FileLinkDto;
import recruit.demo.entity.*;
import recruit.demo.enums.ApplicationStatus;
import recruit.demo.enums.NotificationType;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.*;
import recruit.demo.security.UserPrincipal;
import recruit.demo.storage.StorageService;
import tools.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class ApplicationWorkflowAndSavedJobsTest {

    private IdentityClient identityClient;
    private InterviewServiceClient interviews;
    private JobApplicationRepository appRepo;
    private JobRepository jobRepo;
    private CandidateProfileRepository candRepo;
    private ApplicationStatusHistoryRepository histRepo;
    private ApplicationNoteRepository noteRepo;
    private CvDataRepository cvDataRepo;
    private MatchingResultRepository matchRepo;
    private JobSkillRepository jobSkillRepo;
    private SavedJobRepository savedJobRepo;
    private CvDocumentRepository cvDocRepo;
    private OutboxWriter outbox;
    private StorageService storageService;

    private ApplicationServiceImpl appService;
    private SavedJobServiceImpl savedJobService;

    @BeforeEach
    @SuppressWarnings("unchecked")
    void setUp() {
        identityClient = mock(IdentityClient.class);
        appRepo = mock(JobApplicationRepository.class);
        jobRepo = mock(JobRepository.class);
        candRepo = mock(CandidateProfileRepository.class);
        histRepo = mock(ApplicationStatusHistoryRepository.class);
        noteRepo = mock(ApplicationNoteRepository.class);
        cvDataRepo = mock(CvDataRepository.class);
        matchRepo = mock(MatchingResultRepository.class);
        jobSkillRepo = mock(JobSkillRepository.class);
        savedJobRepo = mock(SavedJobRepository.class);
        cvDocRepo = mock(CvDocumentRepository.class);
        outbox = mock(OutboxWriter.class);
        storageService = mock(StorageService.class);
        ObjectProvider<OutboxWriter> outboxProvider = mock(ObjectProvider.class);
        when(outboxProvider.getIfAvailable()).thenReturn(outbox);
        interviews = mock(InterviewServiceClient.class);
        CvMatchMatching matching = mock(CvMatchMatching.class);
        companyScope = mock(CompanyScope.class);

        appService = new ApplicationServiceImpl(identityClient, storageService, appRepo, jobRepo, candRepo, histRepo,
                noteRepo, cvDataRepo, matchRepo, jobSkillRepo, new ObjectMapper(), cvDocRepo, outboxProvider,
                interviews, matching, companyScope);
        savedJobService = new SavedJobServiceImpl(savedJobRepo, jobRepo, candRepo, jobSkillRepo, matchRepo);

        when(appRepo.save(any(JobApplication.class))).thenAnswer(i -> i.getArgument(0));
        when(appRepo.saveAndFlush(any(JobApplication.class))).thenAnswer(i -> {
            JobApplication a = i.getArgument(0);
            a.setId(99);
            return a;
        });
        when(noteRepo.save(any(ApplicationNote.class))).thenAnswer(i -> i.getArgument(0));
        when(savedJobRepo.save(any(SavedJob.class))).thenAnswer(i -> i.getArgument(0));
    }

    private CompanyScope companyScope;

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    private void loginAs(int id, AccountType role) {
        var p = new UserPrincipal(id, "u" + id + "@x.test", "", "User " + id, role, UserStatus.ACTIVE).withCompany(role == AccountType.COMPANY ? 1 : null);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
    }

    private Job openJob() {
        Company co = Company.builder().id(1).name("Lumen").build();
        return Job.builder().id(5).company(co).createdById(10).title("Java")
                .status(recruit.demo.enums.JobStatus.PUBLISHED).build();
    }

    @Test
    void applyWithoutCvUsesMainCv() {
        loginAs(70, AccountType.CANDIDATE);
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(cand));
        when(jobRepo.findById(5)).thenReturn(Optional.of(openJob()));
        when(cvDocRepo.findFirstByCandidateIdAndMainTrue(7))
                .thenReturn(Optional.of(CvDocument.builder().id(31).candidateId(7).main(true).build()));
        cvRow(31, "parsing_status", "COMPLETED");

        assertEquals(31, appService.apply(5, new recruit.demo.dto.ApplicationDtos.ApplyRequest(null, null)).cvDocumentId());
    }

    @Test
    void applyRejectsCvOfAnotherCandidate() {
        loginAs(70, AccountType.CANDIDATE);
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(cand));
        when(jobRepo.findById(5)).thenReturn(Optional.of(openJob()));
        when(cvDocRepo.findByIdAndCandidateId(99, 7)).thenReturn(Optional.empty());

        assertEquals(HttpStatus.BAD_REQUEST, assertThrows(ApiException.class,
                () -> appService.apply(5, new recruit.demo.dto.ApplicationDtos.ApplyRequest(99, null))).getStatus());
        verify(appRepo, never()).saveAndFlush(any(JobApplication.class));
    }

    private void cvRow(int cvId, String field, String value) {
        when(cvDataRepo.findByCvIdAndFieldOrderByIdAsc(cvId, field))
                .thenReturn(List.of(CvData.builder().cvId(cvId).candidateId(7).field(field).value(value).build()));
    }

    /** Ứng viên 70 có CV chính 31 đã xử lý xong; trả về yêu cầu nộp vào tin 5. */
    private void candidateReadyToApply(Job job) {
        loginAs(70, AccountType.CANDIDATE);
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(CandidateProfile.builder().id(7).userId(70).build()));
        when(jobRepo.findById(5)).thenReturn(Optional.of(job));
        when(cvDocRepo.findFirstByCandidateIdAndMainTrue(7))
                .thenReturn(Optional.of(CvDocument.builder().id(31).candidateId(7).main(true).build()));
        cvRow(31, "parsing_status", "COMPLETED");
    }

    private HttpStatus applyError() {
        return assertThrows(ApiException.class, () -> appService.apply(5, null)).getStatus();
    }

    @Test
    void applyRejectsOverdueJobBeforeSchedulerMarksItExpired() {
        Job job = openJob();
        job.setDeadline(java.time.LocalDateTime.now().minusMinutes(1));
        candidateReadyToApply(job);

        assertEquals(HttpStatus.BAD_REQUEST, applyError());
        verify(appRepo, never()).saveAndFlush(any());
    }

    @Test
    void applyRejectsLockedJobThatIsStillPublished() {
        Job job = openJob();
        job.setLockedAt(java.time.LocalDateTime.now());
        candidateReadyToApply(job);

        assertEquals(HttpStatus.BAD_REQUEST, applyError());
        verify(appRepo, never()).saveAndFlush(any());
    }

    @Test
    void applyRequiresCv() {
        candidateReadyToApply(openJob());
        when(cvDocRepo.findFirstByCandidateIdAndMainTrue(7)).thenReturn(Optional.empty());

        assertEquals(HttpStatus.BAD_REQUEST, applyError());
        verify(appRepo, never()).saveAndFlush(any());
    }

    @Test
    void applyRejectsMainCvWithoutContent() {
        candidateReadyToApply(openJob());
        when(cvDataRepo.findByCvIdAndFieldOrderByIdAsc(31, "parsing_status")).thenReturn(List.of());

        assertEquals(HttpStatus.BAD_REQUEST, applyError());
        verify(appRepo, never()).saveAndFlush(any());
    }

    @Test
    void concurrentDuplicateApplyReturnsConflict() {
        candidateReadyToApply(openJob());
        when(appRepo.saveAndFlush(any())).thenThrow(new org.springframework.dao.DataIntegrityViolationException("dup",
                new org.hibernate.exception.ConstraintViolationException("dup", new java.sql.SQLException(), "uq_job_applications")));

        assertEquals(HttpStatus.CONFLICT, applyError());
        verifyNoInteractions(histRepo);
    }

    @Test
    void otherDataErrorsOnApplyAreNotReportedAsDuplicate() {
        candidateReadyToApply(openJob());
        when(appRepo.saveAndFlush(any())).thenThrow(new org.springframework.dao.DataIntegrityViolationException("too long"));

        assertThrows(org.springframework.dao.DataIntegrityViolationException.class, () -> appService.apply(5, null));
    }

    @Test
    void recruiterSeesCvAsSubmittedAfterCandidateChangesIt() {
        Job job = openJob();
        candidateReadyToApply(job);
        String oldKey = "cvs/7/31/old.pdf";
        cvRow(31, "file_url", oldKey);
        String profile = """
                {"objective":"Java dev","skills":["Java"],"experience":[{"company":"Acme","job_title":"Dev"}]}""";
        when(cvDataRepo.findByCvId(31)).thenReturn(List.of(
                CvData.builder().id(1).field("file_name").value("old.pdf").build(),
                CvData.builder().id(2).field("file_url").value(oldKey).build(),
                CvData.builder().id(3).field("parsing_status").value("COMPLETED").build(),
                CvData.builder().id(4).field("extracted_profile").value(profile).build(),
                CvData.builder().id(5).field("Học vấn").value("PTIT").build()));

        appService.apply(5, null);
        ArgumentCaptor<JobApplication> saved = ArgumentCaptor.forClass(JobApplication.class);
        verify(appRepo).saveAndFlush(saved.capture());
        JobApplication app = saved.getValue();
        app.setId(99);
        assertEquals(oldKey, app.getSubmittedCvFileKey());
        assertFalse(app.getSubmittedCv().contains(oldKey), "key lưu trữ không nằm trong JSON trả cho client");

        // Ứng viên thay CV và sửa tóm tắt sau khi nộp.
        app.getCandidate().setSummary("Tóm tắt mới");
        cvRow(31, "file_name", "new.pdf");
        cvRow(31, "file_url", "cvs/7/31/new.pdf");
        cvRow(31, "extracted_profile", "{\"skills\":[\"PHP\"]}");
        cvRow(31, "Học vấn", "Trường khác");
        when(appRepo.findById(99)).thenReturn(Optional.of(app));
        var link = FileLinkDto.builder().url("https://old").build();
        when(storageService.presignGet(oldKey, "old.pdf", false)).thenReturn(link);

        loginAs(10, AccountType.COMPANY);
        var detail = appService.getDetail(99);
        assertEquals("old.pdf", detail.cvFileName());
        assertTrue(detail.hasCvFile());
        assertEquals(List.of("Java"), detail.cv().otherSkills());
        assertEquals("Java dev", detail.cv().summary());
        assertEquals("PTIT", detail.cv().education());
        assertSame(link, appService.loadCvFile(99));
        assertEquals(List.of("Java"), appService.review(99).cv().getProfile().getSkills());
    }

    @Test
    void applyWithSelectedAnalyzedCvStoresIt() {
        loginAs(70, AccountType.CANDIDATE);
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(cand));
        when(jobRepo.findById(5)).thenReturn(Optional.of(openJob()));
        when(cvDocRepo.findByIdAndCandidateId(32, 7))
                .thenReturn(Optional.of(CvDocument.builder().id(32).candidateId(7).build()));
        when(cvDataRepo.findByCvIdAndFieldOrderByIdAsc(32, "parsing_status"))
                .thenReturn(List.of(CvData.builder().cvId(32).candidateId(7).field("parsing_status").value("COMPLETED").build()));

        assertEquals(32, appService.apply(5, new recruit.demo.dto.ApplicationDtos.ApplyRequest(32, null)).cvDocumentId());
    }

    @Test
    void interviewLookupIsScopedToTheCompanyAndUsesTheCandidateFromTheApplication() {
        loginAs(10, AccountType.COMPANY);
        var candidate = CandidateProfile.builder().id(7).userId(70).build();
        var job = openJob();
        var application = JobApplication.builder().id(99).job(job).candidate(candidate).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(application));
        appService.latestInterview(99);
        verify(interviews).latestResult(99, 5, 70);

        job.setCompany(Company.builder().id(2).build());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> appService.latestInterview(99)).getStatus());
        verifyNoMoreInteractions(interviews);
    }

    @Test
    void interviewStatusCanOnlyTransitionToHiredOrRejected() {
        loginAs(10, AccountType.COMPANY);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).status(ApplicationStatus.INTERVIEW).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));

        assertEquals(HttpStatus.BAD_REQUEST,
                assertThrows(ApiException.class, () -> appService.updateStatus(99, "REVIEWING", "")).getStatus());

        var res = appService.updateStatus(99, "HIRED", "Great!");
        assertEquals(ApplicationStatus.HIRED, res.status());
        verify(histRepo).save(any(ApplicationStatusHistory.class));
    }

    @Test
    void candidateCanWithdrawSubmittedButNotHired() {
        loginAs(70, AccountType.CANDIDATE);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(cand));

        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).status(ApplicationStatus.SUBMITTED).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));
        assertEquals(ApplicationStatus.WITHDRAWN, appService.withdraw(99).status());

        app.setStatus(ApplicationStatus.HIRED);
        assertEquals(HttpStatus.BAD_REQUEST,
                assertThrows(ApiException.class, () -> appService.withdraw(99)).getStatus());
    }

    /** Đơn của người khác phải trả lời y hệt đơn không tồn tại, để không lộ id nào có thật. */
    @Test
    void withdrawingAnotherCandidatesApplicationLooksLikeMissing() {
        loginAs(70, AccountType.CANDIDATE);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(CandidateProfile.builder().id(7).userId(70).build()));
        CandidateProfile other = CandidateProfile.builder().id(8).userId(80).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(other).status(ApplicationStatus.SUBMITTED).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));
        when(appRepo.findById(100)).thenReturn(Optional.empty());

        ApiException foreign = assertThrows(ApiException.class, () -> appService.withdraw(99));
        ApiException missing = assertThrows(ApiException.class, () -> appService.withdraw(100));

        assertEquals(HttpStatus.NOT_FOUND, foreign.getStatus());
        assertEquals(missing.getStatus(), foreign.getStatus());
        assertEquals(missing.getMessage(), foreign.getMessage());
        assertEquals(ApplicationStatus.SUBMITTED, app.getStatus());
        verify(appRepo, never()).save(any());
    }

    @Test
    void saveNoteValidatesRatingAndPersists() {
        loginAs(10, AccountType.COMPANY);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).status(ApplicationStatus.REVIEWING).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));

        assertEquals(HttpStatus.BAD_REQUEST,
                assertThrows(ApiException.class, () -> appService.saveNote(99, 6, "Invalid")).getStatus());

        var detail = appService.saveNote(99, 4, "Strong Spring Boot");
        assertEquals(4, detail.rating());
        assertEquals("Strong Spring Boot", detail.internalNote());
    }

    @Test
    void savedJobSaveAndUnsaveByJobId() {
        loginAs(70, AccountType.CANDIDATE);
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        when(candRepo.findByUserId(70)).thenReturn(Optional.of(cand));
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java")
                .salaryMin(BigDecimal.valueOf(20_000_000)).build();
        when(jobRepo.findById(5)).thenReturn(Optional.of(job));
        when(jobSkillRepo.findByJobId(5)).thenReturn(List.of());

        SavedJob saved = SavedJob.builder().id(11).candidate(cand).job(job).build();
        when(savedJobRepo.findByCandidateIdAndJobId(7, 5)).thenReturn(Optional.empty()).thenReturn(Optional.of(saved));

        var dto = savedJobService.save(5);
        assertEquals(5, dto.jobId());
        savedJobService.unsave(5);
        verify(savedJobRepo).delete(saved);
    }

    @Test
    void transitionStatusEmitsInterviewInviteAndApplicationStatusEvents() {
        loginAs(10, AccountType.COMPANY);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).status(ApplicationStatus.SUBMITTED).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));

        appService.updateStatus(99, "INTERVIEW", "Meet team");
        ArgumentCaptor<NotificationEvent> captor = ArgumentCaptor.forClass(NotificationEvent.class);
        verify(outbox).add(eq(NotificationConstants.RK_APPLICATION_STATUS_CHANGED), captor.capture());
        NotificationEvent interviewEvent = captor.getValue();
        assertEquals(NotificationType.INTERVIEW_INVITE, interviewEvent.getType());
        assertEquals(List.of(70), interviewEvent.getRecipientUserIds());
        assertEquals("Lời mời phỏng vấn", interviewEvent.getTitle());
        assertEquals("Java · Lumen", interviewEvent.getBody());
        assertEquals("/candidate/applications", interviewEvent.getLink());
        assertEquals(99, interviewEvent.getData().get("applicationId"));
        assertEquals("INTERVIEW", interviewEvent.getData().get("status"));

        reset(outbox);
        appService.updateStatus(99, "HIRED", "Welcome");
        verify(outbox).add(eq(NotificationConstants.RK_APPLICATION_STATUS_CHANGED), captor.capture());
        NotificationEvent hiredEvent = captor.getValue();
        assertEquals(NotificationType.APPLICATION_STATUS, hiredEvent.getType());
        assertEquals("Đơn ứng tuyển Trúng tuyển", hiredEvent.getTitle());
        assertEquals("HIRED", hiredEvent.getData().get("status"));
    }

    @Test
    void invalidTransitionDoesNotEmitOutboxEvent() {
        loginAs(10, AccountType.COMPANY);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).status(ApplicationStatus.HIRED).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));

        assertThrows(ApiException.class, () -> appService.updateStatus(99, "REJECTED", ""));
        verifyNoInteractions(outbox);
    }

    @Test
    void loadCvFileFallsBackToGeneratedPdfWhenUploadedFileIsBlank() {
        loginAs(10, AccountType.COMPANY);
        Company co = Company.builder().id(1).name("Lumen").build();
        Job job = Job.builder().id(5).company(co).createdById(10).title("Java").build();
        CandidateProfile cand = CandidateProfile.builder().id(7).userId(70).build();
        JobApplication app = JobApplication.builder().id(99).job(job).candidate(cand).cvId(32)
                .status(ApplicationStatus.SUBMITTED).build();
        when(appRepo.findById(99)).thenReturn(Optional.of(app));

        CvDocument doc = CvDocument.builder().id(32).candidateId(7).title("CV Form Java")
                .generatedPdfKey("cvs/7/32/generated-abc.pdf").build();
        when(cvDocRepo.findByIdAndCandidateId(32, 7)).thenReturn(Optional.of(doc));
        var link = FileLinkDto.builder().url("https://signed-pdf").build();
        when(storageService.presignGet("cvs/7/32/generated-abc.pdf", "CV Form Java.pdf", false)).thenReturn(link);

        assertSame(link, appService.loadCvFile(99));
        var detail = appService.getDetail(99);
        assertTrue(detail.hasCvFile());
        assertEquals("CV Form Java.pdf", detail.cvFileName());
    }

    private NotificationEvent eventAfterApplying() {
        candidateReadyToApply(openJob());
        appService.apply(5, null);
        ArgumentCaptor<NotificationEvent> event = ArgumentCaptor.forClass(NotificationEvent.class);
        verify(outbox).add(eq(NotificationConstants.RK_APPLICATION_SUBMITTED), event.capture());
        return event.getValue();
    }

    @Test
    void newApplicationNotifiesRecruiterOfTheJob() {
        when(companyScope.creatorOrAdmins(any(Job.class))).thenReturn(List.of(10, 11));
        NotificationEvent event = eventAfterApplying();
        assertEquals(NotificationType.APPLICATION_RECEIVED, event.getType());
        assertEquals(List.of(10, 11), event.getRecipientUserIds());
        assertTrue(event.getBody().endsWith("Java"));
        assertEquals("/recruiter/candidates/99", event.getLink());
    }

    /** identity-service lỗi không được làm hỏng việc nộp đơn. */
    @Test
    void newApplicationFallsBackToJobCreatorWhenMembersAreUnavailable() {
        when(companyScope.creatorOrAdmins(any(Job.class))).thenThrow(new IllegalStateException("identity down"));
        assertEquals(List.of(10), eventAfterApplying().getRecipientUserIds());
    }
}
