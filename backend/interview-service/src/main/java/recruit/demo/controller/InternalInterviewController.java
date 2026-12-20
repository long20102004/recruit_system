package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.ServiceDtos.InterviewAdminStats;
import recruit.demo.dto.ServiceDtos.QuestionCount;
import recruit.demo.dto.ServiceDtos.RecruiterInterviewStats;
import recruit.demo.enums.SessionStatus;
import recruit.demo.repository.EvaluationResultRepository;
import recruit.demo.repository.InterviewQuestionRepository;
import recruit.demo.repository.InterviewSessionRepository;

import java.time.LocalDateTime;

@RestController
@RequiredArgsConstructor
public class InternalInterviewController {
    private final InterviewQuestionRepository questions;
    private final InterviewSessionRepository sessions;
    private final EvaluationResultRepository evaluations;
    private final recruit.demo.service.InterviewService interviews;

    @GetMapping("/internal/interviews/latest-result")
    public recruit.demo.dto.ServiceDtos.InterviewResult latestResult(
            @RequestParam Integer applicationId,
            @RequestParam Integer jobId,
            @RequestParam Integer candidateUserId) {
        return interviews.latestResult(applicationId, jobId, candidateUserId);
    }

    @GetMapping("/internal/interviews/question-count")
    public QuestionCount count() {
        return new QuestionCount(questions.countByActiveTrue());
    }

    @GetMapping("/internal/interviews/admin-stats")
    public InterviewAdminStats adminStats() {
        long activeQuestions = questions.countByActiveTrue();
        long totalQuestions = questions.count();
        long completedSessions = sessions.countByStatus(SessionStatus.COMPLETED);
        Double avg = evaluations.averageScoreAll();
        return new InterviewAdminStats(totalQuestions, Math.max(0, totalQuestions - activeQuestions), completedSessions, avg);
    }

    /** Thống kê phỏng vấn của các tin thuộc một công ty. */
    @PostMapping("/internal/interviews/recruiter-stats")
    public RecruiterInterviewStats recruiterStats(@RequestBody recruit.demo.dto.ServiceDtos.RecruiterStatsRequest request) {
        if (request.jobIds() == null || request.jobIds().isEmpty()) return new RecruiterInterviewStats(0, null);
        LocalDateTime since = LocalDateTime.now().minusDays(Math.max(1, request.days()));
        long completed = sessions.countByJobIdInAndApplicationIdIsNotNullAndStatusAndCompletedAtGreaterThanEqual(
                request.jobIds(), SessionStatus.COMPLETED, since);
        Double avg = evaluations.averageScoreForJobs(request.jobIds(), since);
        return new RecruiterInterviewStats(completed, avg);
    }
}
