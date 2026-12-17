package recruit.demo.service;

import recruit.demo.dto.FileLinkDto;
import org.springframework.data.domain.Pageable;
import recruit.demo.dto.ApplicationDtos.*;
import recruit.demo.dto.PageResponse;

import java.util.List;
import java.util.Map;

public interface ApplicationService {
    ApplicationResponse apply(Integer jobId, ApplyRequest request);
    PageResponse<ApplicationResponse> myApplications(Pageable pageable);
    PageResponse<ApplicationResponse> myApplications(String status, String sort, Pageable pageable);
    Map<String, Long> myApplicationCounts();
    PageResponse<ApplicationResponse> recruiterApplications(Pageable pageable);
    PageResponse<ApplicationResponse> recruiterApplications(String status, Integer jobId, Integer minMatchScore, Pageable pageable);
    PageResponse<ApplicationResponse> recruiterApplications(String status, Integer jobId, Integer minMatchScore, Pageable pageable,
                                                            boolean rank, boolean resultsOnly);

    ApplicationResponse recruiterApplication(Integer id);
    recruit.demo.dto.ServiceDtos.InterviewResult latestInterview(Integer id);
    ApplicationMatch applicationMatch(Integer id);
    ApplicationResponse updateRecruiterStatus(Integer id, recruit.demo.enums.ApplicationStatus status);
    ReviewDetails review(Integer id);
    void updateReview(Integer id, ReviewRequest request);

    ApplicationDetailResponse getDetail(Integer id);
    ApplicationDetailResponse updateStatus(Integer id, String statusRaw, String note);
    List<ApplicationResponse> bulkUpdateStatus(List<Integer> applicationIds, String statusRaw, String note);
    ApplicationDetailResponse withdraw(Integer id);
    ApplicationDetailResponse saveNote(Integer id, int rating, String internalNote);
    List<ApplicationHistoryDto> history(Integer id);
    /** Link ký tạm tới PDF CV đính kèm đơn (specs/008-r2-storage). */
    FileLinkDto loadCvFile(Integer id);
}
