package recruit.demo.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public final class MatchingDtos {

    private MatchingDtos() {
    }

    public record MatchResponse(
            Integer id,
            Integer jobId,
            String jobTitle,
            String companyName,
            Integer candidateId,
            String candidateName,
            BigDecimal overallScore,
            BigDecimal semanticSimilarity,
            BigDecimal tfidfSimilarity,
            BigDecimal skillOverlap,
            List<String> matchedSkills,
            List<String> missingSkills,
            List<String> reasons,
            String modelVersion,
            Integer rankPosition,
            LocalDateTime createdAt,
            /** cvmatch: high | mid | low (null voi engine legacy). */
            String band,
            /** ho so bi xep sau vi chua dat yeu cau bat buoc (cvmatch). */
            Boolean capApplied,
            String engine,
            boolean hasExplanation,
            List<String> partialSkills,
            /** cvmatch: chu cua cac yeu cau bat buoc khien ho so bi xep sau. */
            List<String> blockedBy
    ) {
    }

    /** Giai thich cua mot ket qua cvmatch (lay luoi, luu lai). */
    public record ExplanationResponse(
            Integer matchId,
            String audience,
            String band,
            String bandLabel,
            Integer score,
            Boolean capApplied,
            String text,
            Object sections,
            /** tung tieu chi JD: trang thai, bang chung trich tu CV (de giao dien trinh bay cho nguoi doc). */
            Object criteria,
            /** yeu to day diem len / keo xuong (chi HR). */
            Object contributions
    ) {
    }

    public record RefreshJobRequest(String scope) {
    }

    public record RunMatchingRequest(Integer jobId, Integer candidateId) {
    }
}
