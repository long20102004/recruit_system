package recruit.demo.controller;

import org.springframework.security.access.prepost.PreAuthorize;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.InterviewDtos;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.service.InterviewService;

import java.util.List;

@RestController
@RequestMapping("/api/interviews")
@RequiredArgsConstructor
public class InterviewController {

    private final InterviewService interviewService;

    @GetMapping("/questions")
    @PreAuthorize("hasAnyAuthority('COM_QUESTIONS:VIEW', 'SYS_QUESTIONS:VIEW')")
    public BaseResponse<PageResponse<InterviewDtos.QuestionResponse>> listQuestions(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) String topic,
            @RequestParam(required = false) String level,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size
    ) {
        return BaseResponse.success(interviewService.listQuestions(q, topic, level, Paging.of(page, size)));
    }

    @GetMapping("/questions/topics")
    @PreAuthorize("hasAnyAuthority('COM_QUESTIONS:VIEW', 'SYS_QUESTIONS:VIEW')")
    public BaseResponse<List<String>> questionTopics() {
        return BaseResponse.success(interviewService.questionTopics());
    }

    @PostMapping("/sessions")
    @PreAuthorize("hasAuthority('CAN_INTERVIEW:EDIT')")
    public InterviewDtos.SessionResponse createSession(@RequestBody(required = false) InterviewDtos.CreateSessionRequest request) {
        return interviewService.createSession(request != null ? request : new InterviewDtos.CreateSessionRequest(null, null, null, null));
    }

    @GetMapping("/sessions/mine")
    @PreAuthorize("hasAuthority('CAN_INTERVIEW:VIEW')")
    public BaseResponse<PageResponse<InterviewDtos.SessionResponse>> mine(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size
    ) {
        return BaseResponse.success(interviewService.mySessions(Paging.of(page, size)));
    }

    @GetMapping("/sessions/{id}/summary")
    @PreAuthorize("hasAnyAuthority('CAN_INTERVIEW:VIEW', 'COM_INTERVIEW_RESULTS:VIEW', 'SYS_DATA_ACCESS:VIEW')")
    public InterviewDtos.SessionSummary summary(@PathVariable Integer id) { return interviewService.summary(id); }

    @GetMapping("/sessions/{id}")
    @PreAuthorize("hasAnyAuthority('CAN_INTERVIEW:VIEW', 'COM_INTERVIEW_RESULTS:VIEW', 'SYS_DATA_ACCESS:VIEW')")
    public InterviewDtos.SessionResponse getSession(@PathVariable Integer id) {
        return interviewService.getSession(id);
    }

    @PostMapping("/sessions/{id}/responses/queued")
    @PreAuthorize("hasAuthority('CAN_INTERVIEW:EDIT')")
    @ResponseStatus(org.springframework.http.HttpStatus.ACCEPTED)
    public InterviewDtos.QueuedEvaluation queueEvaluation(@PathVariable Integer id,
            @Valid @RequestBody InterviewDtos.SubmitResponseRequest request) {
        return interviewService.queueEvaluation(id, request);
    }

    @GetMapping("/sessions/{id}/responses/{questionId}/status")
    @PreAuthorize("hasAuthority('CAN_INTERVIEW:VIEW')")
    public InterviewDtos.QueuedEvaluation evaluationStatus(@PathVariable Integer id, @PathVariable Integer questionId) {
        return interviewService.evaluationStatus(id, questionId);
    }

    @PostMapping("/sessions/{id}/responses")
    @PreAuthorize("hasAuthority('CAN_INTERVIEW:EDIT')")
    public InterviewDtos.EvaluationResponse submitResponse(@PathVariable Integer id,
                                                           @Valid @RequestBody InterviewDtos.SubmitResponseRequest request) {
        return interviewService.submitAndEvaluate(id, request);
    }
}
