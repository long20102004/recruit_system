package recruit.demo.service.impl;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.client.IdentityClient;
import recruit.demo.dto.JobDtos.CreateJobRequest;
import recruit.demo.dto.JobDtos.FilterOption;
import recruit.demo.entity.Company;
import recruit.demo.entity.Job;
import recruit.demo.enums.CompanyStatus;
import recruit.demo.enums.JobStatus;
import recruit.demo.enums.NotificationType;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;
import recruit.demo.exception.ApiException;
import recruit.demo.messaging.NotificationConstants;
import recruit.demo.messaging.NotificationEvent;
import recruit.demo.messaging.OutboxWriter;
import recruit.demo.repository.*;
import recruit.demo.security.UserPrincipal;
import recruit.demo.service.cvmatch.CvMatchEvents;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class JobLifecycleAndModerationTest {

    private JobRepository jobRepo;
    private JobSkillRepository jobSkillRepo;
    private SkillRepository skillRepo;
    private CompanyScope myCompany;
    private JobApplicationRepository appRepo;
    private IdentityClient identityClient;
    private ApplicationEventPublisher events;
    private OutboxWriter outbox;
    private JobServiceImpl service;
    private JobExpirationScheduler scheduler;

    @BeforeEach
    @SuppressWarnings("unchecked")
    void setUp() {
        jobRepo = mock(JobRepository.class);
        jobSkillRepo = mock(JobSkillRepository.class);
        skillRepo = mock(SkillRepository.class);
        myCompany = mock(CompanyScope.class);
        appRepo = mock(JobApplicationRepository.class);
        identityClient = mock(IdentityClient.class);
        events = mock(ApplicationEventPublisher.class);
        outbox = mock(OutboxWriter.class);
        ObjectProvider<OutboxWriter> outboxProvider = mock(ObjectProvider.class);
        when(outboxProvider.getIfAvailable()).thenReturn(outbox);
        service = new JobServiceImpl(jobRepo, jobSkillRepo, skillRepo, myCompany, appRepo, identityClient, events, outboxProvider);
        scheduler = new JobExpirationScheduler(jobRepo, events);
        when(jobRepo.save(any(Job.class))).thenAnswer(i -> {
            Job j = i.getArgument(0);
            if (j.getId() == null) j.setId(100);
            return j;
        });
    }

    @AfterEach
    void clear() {
        SecurityContextHolder.clearContext();
    }

    private void loginAs(int id, AccountType role) {
        var p = new UserPrincipal(id, "u" + id + "@x.test", "", "User " + id, role, UserStatus.ACTIVE).withCompany(role == AccountType.COMPANY ? 1 : null);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
    }

    @Test
    void filtersDeriveSameValuesAsJobResponseAndMergeCounts() {
        when(jobRepo.openFilterRows()).thenReturn(List.of(
                new Object[]{"Hà Nội", null, "Senior", "Backend", "FULL_TIME", 2L},
                new Object[]{null, "Cầu Giấy, Hà Nội", null, "Senior Java", "Toàn thời gian", 1L},
                new Object[]{null, "Quận 1, HCM", null, "Backend Engineer", null, 3L},
                new Object[]{"Cần Thơ", null, "senior", "Tester", "ONSITE", 1L},
                new Object[]{null, null, null, null, " ", 1L}));
        when(jobRepo.openPopularSkills(PageRequest.of(0, 8))).thenReturn(List.<Object[]>of(new Object[]{"Java", 4L}));

        var filters = service.filters();

        assertEquals(8, filters.total());
        assertEquals(List.of(new FilterOption("Cần Thơ", 1), new FilterOption("Hà Nội", 3),
                new FilterOption("TP. Hồ Chí Minh", 3)), filters.cities());
        assertEquals(List.of(new FilterOption("Junior", 4), new FilterOption("Senior", 4)), filters.levels());
        assertEquals(List.of(new FilterOption("Hybrid", 4), new FilterOption("Toàn thời gian", 3),
                new FilterOption("Tại văn phòng", 1)), filters.workTypes());
        assertEquals(List.of(new FilterOption("Java", 4)), filters.skills());
    }

    @Test
    void myJobsFiltersStatusAndKeywordWithinCompany() {
        loginAs(10, AccountType.COMPANY);
        var pageable = PageRequest.of(1, 10);
        when(jobRepo.searchMine(1, JobStatus.PUBLISHED, "Java", pageable)).thenReturn(Page.empty(pageable));
        service.myJobs(" published ", " Java ", pageable);
        verify(jobRepo).searchMine(1, JobStatus.PUBLISHED, "Java", pageable);
        when(jobRepo.searchMine(1, null, null, pageable)).thenReturn(Page.empty(pageable));
        service.myJobs("ALL", " ", pageable);
        verify(jobRepo).searchMine(1, null, null, pageable);
        assertThrows(ApiException.class, () -> service.myJobs("unknown", null, pageable));
    }

    @Test
    void jobCountsUseFilteredGroupsAndIncludeOtherStatusesInAll() {
        loginAs(10, AccountType.COMPANY);
        when(jobRepo.countMine(1, "java")).thenReturn(List.of(
                new Object[]{JobStatus.PUBLISHED, 2L}, new Object[]{JobStatus.LOCKED, 1L}));
        var mine = service.myJobCounts(" java ");
        assertEquals(3L, mine.get("ALL"));
        assertEquals(1L, mine.get("LOCKED"));
        assertEquals(0L, mine.get("DRAFT"));
        when(jobRepo.countAdmin(1, "java")).thenReturn(List.of(
                new Object[]{JobStatus.DRAFT, 3L}, new Object[]{JobStatus.LOCKED, 2L}));
        var admin = service.adminCounts(1, " java ");
        assertEquals(5L, admin.get("ALL"));
        assertEquals(2L, admin.get("LOCKED"));
        assertEquals(0L, admin.get("PUBLISHED"));
    }

    /** specs/012: đồng nghiệp cùng công ty thao tác được tin không do mình tạo, công ty khác thì không thấy. */
    @Test
    void jobBelongsToCompanyNotCreator() {
        Company mine = Company.builder().id(1).name("A").status(CompanyStatus.ACTIVE).build();
        Company other = Company.builder().id(2).name("B").status(CompanyStatus.ACTIVE).build();
        when(jobRepo.findById(5)).thenReturn(Optional.of(Job.builder().id(5).company(mine).createdById(99).title("Dev").status(JobStatus.DRAFT).build()));
        when(jobRepo.findById(6)).thenReturn(Optional.of(Job.builder().id(6).company(other).createdById(10).title("Dev").status(JobStatus.DRAFT).build()));
        loginAs(10, AccountType.COMPANY);
        assertEquals(JobStatus.CLOSED, service.updateStatus(5, "CLOSED").status());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.updateStatus(6, "CLOSED")).getStatus());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.delete(6)).getStatus());
    }

    @Test
    void cannotPublishWhenCompanyIsPending() {
        loginAs(10, AccountType.COMPANY);
        Company pending = Company.builder().id(1).name("Pending Co").status(CompanyStatus.PENDING).build();
        when(myCompany.require()).thenReturn(pending);

        CreateJobRequest pubReq = new CreateJobRequest("Java Dev", "Desc", "HCM", "HCM", "Hybrid",
                "Junior", null, BigDecimal.ONE, false, JobStatus.PUBLISHED, List.of(), List.of());
        assertEquals(HttpStatus.BAD_REQUEST,
                assertThrows(ApiException.class, () -> service.create(pubReq)).getStatus());

        CreateJobRequest draftReq = new CreateJobRequest("Java Dev", "Desc", "HCM", "HCM", "Hybrid",
                "Junior", null, BigDecimal.ONE, false, JobStatus.DRAFT, List.of(), List.of());
        assertEquals(JobStatus.DRAFT, service.create(draftReq).status());
    }

    @Test
    void deleteOnlyAllowedForDraftWithoutApplications() {
        loginAs(10, AccountType.COMPANY);
        Company active = Company.builder().id(1).name("Co").status(CompanyStatus.ACTIVE).build();
        Job published = Job.builder().id(5).company(active).createdById(10).title("Dev").status(JobStatus.PUBLISHED).build();
        when(jobRepo.findById(5)).thenReturn(Optional.of(published));
        assertThrows(ApiException.class, () -> service.delete(5));

        Job draftWithApps = Job.builder().id(6).company(active).createdById(10).title("Dev").status(JobStatus.DRAFT).build();
        when(jobRepo.findById(6)).thenReturn(Optional.of(draftWithApps));
        when(appRepo.countByJobId(6)).thenReturn(2L);
        assertThrows(ApiException.class, () -> service.delete(6));

        when(appRepo.countByJobId(6)).thenReturn(0L);
        service.delete(6);
        verify(jobRepo).delete(draftWithApps);
    }

    @Test
    void schedulerMarksOverduePublishedJobsExpiredAndPublishesEvent() {
        Company active = Company.builder().id(1).name("Co").status(CompanyStatus.ACTIVE).build();
        Job overdue = Job.builder().id(77).company(active).createdById(10).title("Old")
                .status(JobStatus.PUBLISHED).deadline(LocalDateTime.now().minusDays(1)).build();
        when(jobRepo.findByStatusAndDeadlineBefore(eq(JobStatus.PUBLISHED), any())).thenReturn(List.of(overdue));

        scheduler.expireOverdueJobs();
        assertEquals(JobStatus.EXPIRED, overdue.getStatus());
        verify(events).publishEvent(any(CvMatchEvents.JobChanged.class));
    }

    @Test
    void adminLockAndUnlockRestoresCorrectStatus() {
        loginAs(1, AccountType.SYSTEM);
        Company active = Company.builder().id(1).name("Co").status(CompanyStatus.ACTIVE).build();
        Job job = Job.builder().id(88).company(active).createdById(10).title("Backend")
                .status(JobStatus.PUBLISHED).deadline(LocalDateTime.now().plusDays(10)).build();
        when(jobRepo.findById(88)).thenReturn(Optional.of(job));

        var locked = service.lockJob(88, "Spam", "Fake");
        assertTrue(locked.locked());
        assertEquals(JobStatus.LOCKED, job.getStatus());
        verify(identityClient).recordAuditLog(eq("LOCK_JOB"), eq("Khoá tin"), any(), eq("Backend"), eq(1), any());

        service.unlockJob(88);
        assertEquals(JobStatus.PUBLISHED, job.getStatus());
        assertNull(job.getLockReason());
        verify(identityClient).recordAuditLog(eq("UNLOCK_JOB"), eq("Mở khoá tin"), any(), eq("Backend"), eq(1), any());
    }

    @Test
    void lockJobEmitsOutboxEventAndSkipsWhenValidationFails() {
        loginAs(1, AccountType.SYSTEM);
        when(myCompany.creatorOrAdmins(any())).thenReturn(List.of(10));
        assertThrows(ApiException.class, () -> service.lockJob(88, "   ", null));
        verifyNoInteractions(outbox);

        Company active = Company.builder().id(1).name("Co").status(CompanyStatus.ACTIVE).build();
        Job job = Job.builder().id(88).company(active).createdById(10).title("Backend")
                .status(JobStatus.PUBLISHED).build();
        when(jobRepo.findById(88)).thenReturn(Optional.of(job));

        service.lockJob(88, "  Spam  ", "Fake");
        ArgumentCaptor<NotificationEvent> captor = ArgumentCaptor.forClass(NotificationEvent.class);
        verify(outbox).add(eq(NotificationConstants.RK_JOB_LOCKED), captor.capture());
        NotificationEvent event = captor.getValue();
        assertEquals(NotificationType.JOB_MODERATION, event.getType());
        assertEquals(List.of(10), event.getRecipientUserIds());
        assertEquals("Tin tuyển dụng bị khoá", event.getTitle());
        assertEquals("Backend · Spam", event.getBody());
        assertEquals("/recruiter/jobs", event.getLink());
        assertEquals(88, event.getData().get("jobId"));
        assertEquals("Spam", event.getData().get("reason"));
    }

    private static final Company ACTIVE_CO = Company.builder().id(1).name("Co").status(CompanyStatus.ACTIVE).build();

    private static CreateJobRequest request(JobStatus status, String location, String city, Integer min, Integer max,
                                            Integer headcount, LocalDateTime deadline, Integer questions) {
        return new CreateJobRequest("Java Dev", "Desc", location, city, "Hybrid", "Junior", null, BigDecimal.ONE, false,
                status, List.of(), List.of(), null, null,
                min == null ? null : BigDecimal.valueOf(min), max == null ? null : BigDecimal.valueOf(max),
                "VND", headcount, null, deadline, questions);
    }

    private void assertBadRequest(CreateJobRequest request) {
        assertEquals(HttpStatus.BAD_REQUEST, assertThrows(ApiException.class, () -> service.create(request)).getStatus());
    }

    /** API công khai không được lộ tin nháp và tin bị khoá (kể cả ghi chú nội bộ của admin). */
    @Test
    void publicLookupHidesDraftAndLockedJobs() {
        Job job = Job.builder().id(5).company(ACTIVE_CO).title("Dev").build();
        when(jobRepo.findById(5)).thenReturn(Optional.of(job));
        for (JobStatus visible : List.of(JobStatus.PUBLISHED, JobStatus.CLOSED, JobStatus.EXPIRED)) {
            job.setStatus(visible);
            assertEquals(visible, service.getById(5).status());
        }
        for (JobStatus hidden : List.of(JobStatus.DRAFT, JobStatus.LOCKED)) {
            job.setStatus(hidden);
            assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.getById(5)).getStatus());
        }
        job.setStatus(JobStatus.PUBLISHED);
        job.setLockedAt(LocalDateTime.now());
        assertEquals(HttpStatus.NOT_FOUND, assertThrows(ApiException.class, () -> service.getById(5)).getStatus());
    }

    @Test
    void publicListRejectsNonPublishedStatus() {
        var pageable = PageRequest.of(0, 10);
        when(jobRepo.search(any(), any(), eq(JobStatus.PUBLISHED), any(), any(), any(), any(), eq(pageable))).thenReturn(Page.empty(pageable));
        service.list(null, null, null, pageable);
        service.list(null, null, "PUBLISHED", pageable);
        verify(jobRepo, times(2)).search(any(), any(), eq(JobStatus.PUBLISHED), any(), any(), any(), any(), eq(pageable));
        for (String status : List.of("DRAFT", "locked", "EXPIRED")) {
            assertEquals(HttpStatus.BAD_REQUEST,
                    assertThrows(ApiException.class, () -> service.list(null, null, status, pageable)).getStatus());
        }
    }

    @Test
    void createRejectsInvalidNumbersAndPastDeadline() {
        loginAs(10, AccountType.COMPANY);
        when(myCompany.require()).thenReturn(ACTIVE_CO);
        LocalDateTime tomorrow = LocalDateTime.now().plusDays(1);
        assertBadRequest(request(JobStatus.DRAFT, null, "Hà Nội", 30, 20, 1, tomorrow, 5));
        assertBadRequest(request(JobStatus.DRAFT, null, "Hà Nội", -1, 20, 1, tomorrow, 5));
        assertBadRequest(request(JobStatus.DRAFT, null, "Hà Nội", 10, 20, 0, tomorrow, 5));
        assertBadRequest(request(JobStatus.DRAFT, null, "Hà Nội", 10, 20, 1, tomorrow, 13));
        assertBadRequest(new CreateJobRequest("Java Dev", "Desc", null, "Hà Nội", "Hybrid", "Junior", null,
                BigDecimal.valueOf(51), false, JobStatus.DRAFT, List.of(), List.of()));
        assertBadRequest(new CreateJobRequest("Java Dev", "Desc", null, "Hà Nội", "Hybrid", "Junior", null, BigDecimal.ONE,
                false, JobStatus.DRAFT, List.of(), List.of(), null, null, null, new BigDecimal("1000000000000"),
                "VND", 1, null, null, 5));
        LocalDateTime yesterday = LocalDateTime.now().minusDays(1);
        assertBadRequest(request(JobStatus.PUBLISHED, null, "Hà Nội", 10, 20, 1, yesterday, 5));
        assertEquals(JobStatus.DRAFT, service.create(request(JobStatus.DRAFT, null, "Hà Nội", 20, 20, 1, yesterday, 12)).status());
        assertEquals(JobStatus.PUBLISHED, service.create(request(JobStatus.PUBLISHED, null, "Hà Nội", 10, 20, 1, tomorrow, 1)).status());
    }

    @Test
    void cannotReopenOverdueJobWithoutNewDeadline() {
        loginAs(10, AccountType.COMPANY);
        Job overdue = Job.builder().id(5).company(ACTIVE_CO).title("Dev").status(JobStatus.CLOSED)
                .deadline(LocalDateTime.now().minusDays(1)).build();
        when(jobRepo.findById(5)).thenReturn(Optional.of(overdue));
        assertThrows(ApiException.class, () -> service.updateStatus(5, "PUBLISHED"));
        assertEquals(JobStatus.CLOSED, overdue.getStatus());
        assertEquals(JobStatus.PUBLISHED, service.renew(5, null).status());
    }

    @Test
    void chosenCityIsKeptWhenAddressIsFilledIn() {
        loginAs(10, AccountType.COMPANY);
        when(myCompany.require()).thenReturn(ACTIVE_CO);
        var saved = service.create(request(JobStatus.DRAFT, "Số 5 Lê Lợi", "Đà Nẵng", null, null, 1, null, 5));
        assertEquals("Số 5 Lê Lợi", saved.location());
        assertEquals("Đà Nẵng", saved.city());
        when(jobRepo.findById(9)).thenReturn(Optional.of(Job.builder().id(9).company(ACTIVE_CO).title("Dev")
                .status(JobStatus.PUBLISHED).workLocation("Quận 1, TP.HCM").build()));
        assertEquals("TP. Hồ Chí Minh", service.getById(9).city());   // tin cũ chưa có cột city
    }
}
