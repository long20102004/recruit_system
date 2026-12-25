package recruit.demo.cvimport;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import recruit.demo.client.CvMatchApi;
import recruit.demo.cvimport.dto.CvImportDtos.MatchDto;
import recruit.demo.cvimport.dto.CvImportDtos.JobSummaryDto;
import recruit.demo.dto.MatchingDtos;
import recruit.demo.dto.PageResponse;
import recruit.demo.entity.MatchJdLink;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.MatchJdLinkRepository;
import recruit.demo.service.impl.CompanyScope;
import tools.jackson.databind.ObjectMapper;

@Service
@RequiredArgsConstructor
public class CvImportResultService {
    private final CompanyScope companyScope;
    private final CvImportBatchRepository batches;
    private final CvImportMatchRepository matches;
    private final MatchJdLinkRepository jdLinks;
    private final CvMatchApi api;
    private final ObjectMapper mapper;

    @Transactional(readOnly = true)
    public List<JobSummaryDto> matchSummary(Integer batchId) {
        Integer companyId = companyScope.require().getId();
        batches.findByIdAndCompanyId(batchId, companyId).orElseThrow(CvImportResultService::notFound);
        return matches.summarizeResults(companyId, batchId, LocalDateTime.now());
    }

    @Transactional(readOnly = true)
    public PageResponse<MatchDto> matches(Integer batchId, Integer jobId, Integer itemId, List<String> bands, Pageable pageable) {
        Integer companyId = companyScope.require().getId();
        batches.findByIdAndCompanyId(batchId, companyId).orElseThrow(CvImportResultService::notFound);
        boolean filter = bands != null && !bands.isEmpty();
        var page = matches.findResults(companyId, batchId, jobId, itemId, filter,
                filter ? bands : List.of(""), LocalDateTime.now(), pageable);
        Map<Integer, MatchJdLink> links = jdLinks.findAllById(page.getContent().stream()
                .map(m -> m.getJob().getId()).distinct().toList()).stream()
                .collect(Collectors.toMap(MatchJdLink::getJobId, link -> link));
        return PageResponse.toPageResponse(page, m -> {
            MatchJdLink link = links.get(m.getJob().getId());
            return new MatchDto(m.getId(), m.getItem().getId(), m.getItem().getFileName(), m.getItem().getFullName(),
                    m.getJob().getId(), m.getJob().getTitle(), m.getScore().intValue(), m.getBand(), m.isCapApplied(),
                    list(m.getMet()), list(m.getPartial()), list(m.getMissing()),
                    link == null || !Objects.equals(m.getJdHash(), link.getContentHash()));
        });
    }

    @Transactional
    public MatchingDtos.ExplanationResponse explanation(Integer matchId) {
        Integer companyId = companyScope.require().getId();
        CvImportMatch match = matches.findByIdAndItemCompanyIdAndItemStatusNot(matchId, companyId, CvImportItemStatus.DELETING)
                .orElseThrow(CvImportResultService::notFound);
        Map<String, Object> explanation;
        try {
            explanation = fetchExplanation(match);
        } catch (ApiException ex) {
            explanation = match.getExplanationJson();      // cvmatch khong tra loi: dung ban da luu
            if (explanation == null) throw ex;
        }
        Object score = explanation.get("score");
        return new MatchingDtos.ExplanationResponse(match.getId(), "hr", (String) explanation.get("band"),
                (String) explanation.get("band_label"), score instanceof Number n ? n.intValue() : null,
                (Boolean) explanation.get("cap_applied"), (String) explanation.get("text"), explanation.get("sections"),
                explanation.get("criteria"), explanation.get("contributions"));
    }

    /** Hoi cvmatch (ben do da luu theo phien ban mau), luu lai khi noi dung doi. */
    @SuppressWarnings("unchecked")
    private Map<String, Object> fetchExplanation(CvImportMatch match) {
            if (match.getCvmatchRunId() == null || match.getItem().getCvmatchCvId() == null)
                throw new ApiException(HttpStatus.CONFLICT, "Kết quả chưa có giải thích; hãy chạy lại ghép hồ sơ");
            CvMatchApi.Response response;
            try {
                response = api.explainForHr(match.getCvmatchRunId(), match.getItem().getCvmatchCvId());
            } catch (CvMatchApi.CvMatchUnavailableException ex) {
                throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "Dịch vụ ghép hồ sơ đang tạm ngưng, vui lòng thử lại sau");
            }
            if (response.status() == 404)
                throw new ApiException(HttpStatus.CONFLICT, "Kết quả ghép đã cũ (dữ liệu AI đã dựng lại); hãy chạy lại ghép hồ sơ");
            if (!response.ok() || response.body() == null)
                throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "Dịch vụ ghép hồ sơ đang tạm ngưng, vui lòng thử lại sau");
            Map<String, Object> fresh = mapper.convertValue(response.body(), Map.class);
            if (!fresh.equals(match.getExplanationJson())) {
                match.setExplanationJson(fresh);
                matches.save(match);
            }
            return fresh;
    }

    private static List<String> list(List<String> value) { return value == null ? List.of() : value; }
    private static ApiException notFound() { return new ApiException(HttpStatus.NOT_FOUND, "Không tìm thấy kết quả"); }
}
