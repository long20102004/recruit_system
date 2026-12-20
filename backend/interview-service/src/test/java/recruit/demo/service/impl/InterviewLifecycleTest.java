package recruit.demo.service.impl;
import recruit.demo.service.*;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.SessionStatus;
import recruit.demo.enums.UserStatus;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import recruit.demo.entity.*;
import recruit.demo.repository.*;
import recruit.demo.dto.*;
import recruit.demo.client.RecruitmentServiceClient;
import recruit.demo.exception.ApiException;
import recruit.demo.security.UserPrincipal;
import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.atomic.AtomicReference;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class InterviewLifecycleTest {
    private final InterviewQuestionRepository questions=mock(InterviewQuestionRepository.class);
    private final EvaluationRubricRepository rubrics=mock(EvaluationRubricRepository.class);
    private final InterviewSessionRepository sessions=mock(InterviewSessionRepository.class);
    private final InterviewSessionQuestionRepository items=mock(InterviewSessionQuestionRepository.class);
    private final InterviewResponseRepository responses=mock(InterviewResponseRepository.class);
    private final EvaluationResultRepository evaluations=mock(EvaluationResultRepository.class);
    private final AiScoringClient ai=mock(AiScoringClient.class);
    private final RecruitmentServiceClient http=mock(RecruitmentServiceClient.class);
    private InterviewService service() { return new InterviewServiceImpl(questions,rubrics,sessions,items,responses,evaluations,ai,new QuestionSelectionServiceImpl(),http); }
    private void authenticate() {
        var user=new UserPrincipal(10,"test@example.com","","Test",AccountType.CANDIDATE,UserStatus.ACTIVE);
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(user,null,user.getAuthorities()));
    }
    @Test void sameJobCanBePracticedPrivatelyEvenWithAnInvitation() {
        authenticate();
        try {
            when(questions.findAllById(List.of(2))).thenReturn(List.of(InterviewQuestion.builder().id(2).build()));
            for (Integer applicationId : Arrays.asList(5, null)) {
                when(http.interviewContext(10, 7, applicationId)).thenReturn(new ServiceDtos.InterviewContext(
                        1, 10, 7, "Java", applicationId, List.of("Java"), List.of(), "Junior", 20, null));
                var created = service().createSession(new InterviewDtos.CreateSessionRequest(7, applicationId, List.of(2), null));
                assertEquals(applicationId, created.applicationId());
                assertEquals(7, created.jobId());
            }
            var saved = org.mockito.ArgumentCaptor.forClass(InterviewSession.class);
            verify(sessions, times(2)).save(saved.capture());
            assertEquals(20, saved.getAllValues().get(0).getRecruiterUserId());
            assertNull(saved.getAllValues().get(1).getRecruiterUserId());
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @ParameterizedTest
    @NullSource
    @ValueSource(ints = 5)
    void lastGradedAnswerCompletesSessionButOnlyInvitedResultsArePublished(Integer applicationId) {
        authenticate();
        try {
            var session=InterviewSession.builder().id(1).candidateUserId(10).jobId(7)
                    .applicationId(applicationId).status(SessionStatus.CREATED).build();
            if (applicationId != null) when(http.interviewEligible(10, applicationId)).thenReturn(true);
            var question=InterviewQuestion.builder().id(2).skill("Java").questionText("Java question")
                    .referenceAnswer("Reference").build();
            var item=InterviewSessionQuestion.builder().id(3).session(session).question(question).maxScore(BigDecimal.TEN).build();
            when(sessions.findForUpdate(1)).thenReturn(Optional.of(session));
            when(sessions.findById(1)).thenReturn(Optional.of(session));
            when(items.findBySessionIdAndQuestionId(1,2)).thenReturn(Optional.of(item));
            when(items.findBySessionIdOrdered(1)).thenReturn(List.of(item));
            when(responses.findBySessionQuestionId(3)).thenReturn(Optional.empty());
            when(responses.save(any())).thenAnswer(call -> { InterviewResponse r=call.getArgument(0);r.setId(4);when(responses.findBySessionQuestionId(3)).thenReturn(Optional.of(r));return r; });
            var rubric=EvaluationRubric.builder().id(5).criterionName("Criterion").weight(BigDecimal.ONE).referenceAnswers(List.of("Reference")).build();
            when(rubrics.findByQuestionId(2)).thenReturn(List.of(rubric));
            var result=new AiScoringDtos.EvaluateResult(8.25,"0-10",List.of("Covered"),List.of(),"Feedback","module3-bertscore-rubric-v2","bertscore",.9,.8,.85,.75,List.of());
            when(ai.evaluate(anyString(),any(),any(),anyList(),anyString())).thenReturn(result);
            var saved=new AtomicReference<EvaluationResult>();
            when(evaluations.findByResponseId(4)).thenAnswer(call -> Optional.ofNullable(saved.get()));
            when(evaluations.save(any())).thenAnswer(call -> {EvaluationResult e=call.getArgument(0);e.setId(6);saved.set(e);return e;});
            var dto=service().submitAndEvaluate(1,new InterviewDtos.SubmitResponseRequest(2,"My response"));
            assertEquals(SessionStatus.COMPLETED,session.getStatus());assertNotNull(session.getCompletedAt());
            assertEquals(new BigDecimal("0.8500"),dto.bertscoreF1());
            assertEquals("bertscore",dto.scoringMode());
            assertEquals("BERTSCORE_RUBRIC",saved.get().getEvaluationMethod());
            assertNull(saved.get().getCorrectnessScore());
            assertEquals(1,service().getSession(1).currentIndex());
            assertEquals(new BigDecimal("8.25"),service().summary(1).averageScore());
            assertEquals(applicationId, service().getSession(1).applicationId());
            if (applicationId == null) {
                assertNull(session.getCompletionScore());
                assertNull(service().latestResult(null, 7, 10));
                verifyNoInteractions(http);
            } else {
                assertEquals(new BigDecimal("8.25"), session.getCompletionScore());
                when(sessions.findFirstByApplicationIdAndJobIdAndCandidateUserIdAndStatusOrderByCompletedAtDescIdDesc(
                        applicationId, 7, 10, SessionStatus.COMPLETED)).thenReturn(Optional.of(session));
                var report = service().latestResult(applicationId, 7, 10);
                assertEquals(session.getCompletionScore(), report.averageScore());
                assertEquals(report.averageScore(), report.topicScores().get("Java"));
                assertEquals(List.of(new ServiceDtos.InterviewQuestionResult(2, "Java question",
                        report.averageScore(), List.of("Covered"), List.of(), "Feedback")), report.questions());
            }
            assertEquals(409,assertThrows(ApiException.class,()->service().submitAndEvaluate(1,new InterviewDtos.SubmitResponseRequest(2,"Again"))).getStatus().value());
        } finally { SecurityContextHolder.clearContext(); }
    }
    @Test void candidateCannotSubmitToAnotherCandidatesSession() {
        authenticate();try {
            when(sessions.findForUpdate(1)).thenReturn(Optional.of(InterviewSession.builder().id(1).candidateUserId(99).build()));
            assertEquals(403,assertThrows(ApiException.class,()->service().submitAndEvaluate(1,new InterviewDtos.SubmitResponseRequest(2,"Answer"))).getStatus().value());
            verifyNoInteractions(ai);
        } finally { SecurityContextHolder.clearContext(); }
    }
    @Test void recruiterCannotReadPrivateOrUnfinishedSessionsForTheirOwnJob() {
        var recruiter = new UserPrincipal(20, "recruiter@example.com", "", "Recruiter",
                AccountType.COMPANY, UserStatus.ACTIVE, null, Set.of("COM_INTERVIEW_RESULTS:VIEW")).withCompany(3);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(recruiter, null, recruiter.getAuthorities()));
        try {
            when(sessions.findById(1)).thenReturn(Optional.of(InterviewSession.builder().id(1).candidateUserId(10)
                    .recruiterUserId(20).jobId(7).status(SessionStatus.COMPLETED).build()));
            when(sessions.findById(2)).thenReturn(Optional.of(InterviewSession.builder().id(2).candidateUserId(10)
                    .recruiterUserId(20).jobId(7).applicationId(5).status(SessionStatus.CREATED).build()));
            for (int id : List.of(1, 2)) {
                assertEquals(403, assertThrows(ApiException.class, () -> service().summary(id)).getStatus().value());
                assertEquals(403, assertThrows(ApiException.class, () -> service().getSession(id)).getStatus().value());
            }
            verifyNoInteractions(http, items, responses, evaluations);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @Test void recruiterLosesAccessWhenCompanyMembershipIsRemoved() {
        var recruiter = new UserPrincipal(20, "recruiter@example.com", "", "Recruiter",
                AccountType.COMPANY, UserStatus.ACTIVE, null, Set.of("COM_INTERVIEW_RESULTS:VIEW")).withCompany(3);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(recruiter, null, recruiter.getAuthorities()));
        try {
            var session = InterviewSession.builder().id(1).candidateUserId(10)
                    .recruiterUserId(20).applicationId(5).jobId(7).status(SessionStatus.COMPLETED).build();
            when(sessions.findById(1)).thenReturn(Optional.of(session));
            when(http.canReadInterview(3, 7)).thenReturn(true, false);
            assertEquals(1, service().summary(1).sessionId());
            assertEquals(403, assertThrows(ApiException.class, () -> service().summary(1)).getStatus().value());
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @Test void latestResultUsesOnlyCompletedSessionsLinkedToTheApplication() {
        var session = InterviewSession.builder().id(1).applicationId(5).jobId(7).candidateUserId(10)
                .status(SessionStatus.COMPLETED).build();
        when(sessions.findFirstByApplicationIdAndJobIdAndCandidateUserIdAndStatusOrderByCompletedAtDescIdDesc(
                5, 7, 10, SessionStatus.COMPLETED)).thenReturn(Optional.of(session));

        assertEquals(1, service().latestResult(5, 7, 10).sessionId());
        assertNull(service().latestResult(6, 7, 10));
        verifyNoInteractions(ai);
    }

    @Test void candidateQueuesAnswerWithoutCallingScoringAndDuplicateSubmissionKeepsOriginal() {
        authenticate();
        try {
            var session = InterviewSession.builder().id(1).candidateUserId(10).build();
            var question = InterviewQuestion.builder().id(2).build();
            var item = InterviewSessionQuestion.builder().id(3).session(session).question(question).build();
            when(sessions.findForUpdate(1)).thenReturn(Optional.of(session));
            when(items.findBySessionIdAndQuestionId(1, 2)).thenReturn(Optional.of(item));
            var queued = new AtomicReference<InterviewResponse>();
            when(responses.findBySessionQuestionId(3)).thenAnswer(call -> Optional.ofNullable(queued.get()));
            when(responses.save(any())).thenAnswer(call -> {
                InterviewResponse answer = call.getArgument(0);
                answer.setId(4);
                queued.set(answer);
                return answer;
            });

            assertEquals("PENDING", service().queueEvaluation(1,
                new InterviewDtos.SubmitResponseRequest(2, "First answer")).status());
            assertEquals("PENDING", service().queueEvaluation(1,
                new InterviewDtos.SubmitResponseRequest(2, "Duplicate request")).status());
            assertEquals("First answer", queued.get().getAnswerText());
            verify(responses).save(any());
            verifyNoInteractions(ai);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @Test void duplicateExplicitQuestionsAreRejected() {
        authenticate();try {
            var context=new ServiceDtos.InterviewContext(1,10,null,null,null,List.of(),List.of(),"Junior",null,null);
            when(http.interviewContext(anyInt(),any(),any())).thenReturn(context);
            assertEquals(400,assertThrows(ApiException.class,()->service().createSession(new InterviewDtos.CreateSessionRequest(null,null,List.of(2,2),null))).getStatus().value());
            verify(sessions,never()).save(any());
        } finally { SecurityContextHolder.clearContext(); }
    }

    private int questionsCreated(Integer jobDefault, Integer chosen) {
        reset(items, sessions);
        when(http.interviewContext(anyInt(), any(), any())).thenReturn(
            new ServiceDtos.InterviewContext(1, 10, 20, "Java", null, List.of("Java"), List.of(), "Junior", null, jobDefault));
        when(questions.findByActiveTrueOrderByIdAsc()).thenReturn(java.util.stream.IntStream.rangeClosed(1, 20)
            .mapToObj(i -> InterviewQuestion.builder().id(i).skill("Java").seniority("Junior")
                .questionType("APPLICATION").source("synthetic-ai-v2").active(true).build()).toList());
        service().createSession(new InterviewDtos.CreateSessionRequest(20, null, null, chosen));
        return (int) mockingDetails(items).getInvocations().stream()
            .filter(call -> call.getMethod().getName().equals("save")).count();
    }

    @Test void questionCountFollowsJobSettingUnlessCandidateChooses() {
        authenticate();
        try {
            assertEquals(5, questionsCreated(5, null));
            assertEquals(3, questionsCreated(5, 3));
            assertEquals(6, questionsCreated(null, null));
            assertEquals(12, questionsCreated(20, null));   // tin cũ lưu quá giới hạn
            assertThrows(ApiException.class, () -> questionsCreated(5, 13));
        } finally { SecurityContextHolder.clearContext(); }
    }
}
