package recruit.demo.service;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.PageRequest;
import recruit.demo.client.RecruitmentServiceClient;
import recruit.demo.dto.Paging;
import recruit.demo.entity.InterviewQuestion;
import recruit.demo.repository.*;
import recruit.demo.service.impl.InterviewServiceImpl;
import recruit.demo.service.impl.QuestionSelectionServiceImpl;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class QuestionBankServiceTest {

    private final InterviewQuestionRepository questions = mock(InterviewQuestionRepository.class);
    private final EvaluationRubricRepository rubrics = mock(EvaluationRubricRepository.class);

    private QuestionBankService bankService() {
        return new QuestionBankService(questions, rubrics);
    }

    private InterviewServiceImpl interviewService() {
        return new InterviewServiceImpl(
                questions,
                rubrics,
                mock(InterviewSessionRepository.class),
                mock(InterviewSessionQuestionRepository.class),
                mock(InterviewResponseRepository.class),
                mock(EvaluationResultRepository.class),
                mock(AiScoringClient.class),
                new QuestionSelectionServiceImpl(),
                mock(RecruitmentServiceClient.class));
    }

    @Test
    void adminListNormalizesFiltersAndMapsPage() {
        var pageable = Paging.of(0, 10);
        var entity = InterviewQuestion.builder()
                .id(12)
                .questionText("Giải thích Dependency Injection")
                .topic("Spring")
                .seniority("Middle")
                .questionType("KNOWLEDGE")
                .reviewed(true)
                .active(true)
                .build();
        when(questions.searchAdmin("di", "Spring", "Middle", Boolean.TRUE, pageable))
                .thenReturn(new PageImpl<>(List.of(entity), pageable, 1));
        when(rubrics.findByQuestionId(12)).thenReturn(List.of());

        var result = bankService().list("  di ", " Spring ", "Middle", "approved", pageable);

        assertEquals(1, result.getTotalElements());
        assertEquals(1, result.getContent().size());
        assertEquals("Spring", result.getContent().get(0).topic());
        assertEquals("Middle", result.getContent().get(0).level());
        assertEquals(true, result.getContent().get(0).approved());
        verify(questions).searchAdmin("di", "Spring", "Middle", Boolean.TRUE, pageable);
    }

    @Test
    void adminListTreatsAllAndBlankAsUnfilteredAndParsesPendingReview() {
        var pageable = PageRequest.of(1, 10);
        when(questions.searchAdmin(null, null, null, Boolean.FALSE, pageable))
                .thenReturn(new PageImpl<>(List.of(), pageable, 0));

        var result = bankService().list("   ", "ALL", "", "pending", pageable);

        assertEquals(0, result.getTotalElements());
        verify(questions).searchAdmin(null, null, null, Boolean.FALSE, pageable);
    }

    @Test
    void adminTopicsReturnsDistinctSortedTopics() {
        when(questions.findDistinctAdminTopics()).thenReturn(List.of("Java", "SQL"));
        assertEquals(List.of("Java", "SQL"), bankService().topics());
    }

    @Test
    void recruiterListQuestionsNormalizesFiltersAndMatchesDifficulty() {
        var pageable = Paging.of(0, 10);
        var entity = InterviewQuestion.builder()
                .id(5)
                .topic("Database")
                .difficulty("Medium")
                .skill("SQL")
                .questionText("Index hoạt động thế nào?")
                .active(true)
                .build();
        when(questions.searchActive("index", "Database", "Medium", pageable))
                .thenReturn(new PageImpl<>(List.of(entity), pageable, 1));
        when(rubrics.findByQuestionId(5)).thenReturn(List.of());

        var result = interviewService().listQuestions(" index ", "Database", "Medium", pageable);

        assertEquals(1, result.getTotalElements());
        assertEquals("Medium", result.getContent().get(0).difficulty());
        verify(questions).searchActive("index", "Database", "Medium", pageable);
    }

    @Test
    void recruiterListQuestionsTreatsAllAndBlankAsNull() {
        var pageable = Paging.of(0, 10);
        when(questions.searchActive(null, null, null, pageable))
                .thenReturn(new PageImpl<>(List.of(), pageable, 0));

        interviewService().listQuestions("", "all", "  ", pageable);

        verify(questions).searchActive(null, null, null, pageable);
    }

    @Test
    void recruiterQuestionTopicsReturnsDistinctActiveTopics() {
        when(questions.findDistinctActiveTopics()).thenReturn(List.of("Backend", "Java"));
        assertEquals(List.of("Backend", "Java"), interviewService().questionTopics());
    }
}
