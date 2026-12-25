package recruit.demo.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import recruit.demo.entity.MatchCvLink;
import recruit.demo.enums.SyncStatus;

import java.util.Collection;
import java.util.List;
import java.util.Optional;

public interface MatchCvLinkRepository extends JpaRepository<MatchCvLink, Integer> {
    /** Không loại người đã chủ động nộp đơn. Mã rỗng là tin chưa xác định được địa điểm. */
    @org.springframework.data.jpa.repository.Query("""
        select link.cvId from MatchCvLink link join CandidateProfile c on c.id = link.candidateId
        where link.cvId is not null and c.preferredWorkLocations is not null
          and locate(concat(',', :code, ','), concat(',', c.preferredWorkLocations, ',')) = 0
          and not exists (select a.id from JobApplication a where a.job.id = :jobId and a.candidate.id = c.id)
        """)
    List<String> excludedByLocation(@org.springframework.data.repository.query.Param("jobId") Integer jobId,
        @org.springframework.data.repository.query.Param("code") String code);

    List<MatchCvLink> findByStatusIn(Collection<SyncStatus> statuses);

    @org.springframework.data.jpa.repository.Query("""
        select link from MatchCvLink link where link.status = :status and link.contentHash is not null
            and link.candidateId > :afterId
            and (link.suggestionCvHash is null or link.suggestionCvHash <> link.contentHash
                or link.suggestionCatalogHash is null or link.suggestionCatalogHash <> :catalogHash)
        order by link.candidateId
        """)
    List<MatchCvLink> staleSuggestions(@org.springframework.data.repository.query.Param("status") SyncStatus status,
        @org.springframework.data.repository.query.Param("catalogHash") String catalogHash,
        @org.springframework.data.repository.query.Param("afterId") Integer afterId,
        org.springframework.data.domain.Pageable pageable);

    @org.springframework.data.jpa.repository.Modifying
    @org.springframework.transaction.annotation.Transactional
    @org.springframework.data.jpa.repository.Query("""
        update MatchCvLink link set link.suggestionCvHash = :cvHash, link.suggestionCatalogHash = :catalogHash
        where link.candidateId = :candidateId and link.contentHash = :cvHash
          and exists (select c.id from CandidateProfile c where c.id = link.candidateId
              and coalesce(c.preferredWorkLocations, '') = coalesce(:locations, ''))
        """)
    void recordSuggestionFingerprint(@org.springframework.data.repository.query.Param("candidateId") Integer candidateId,
        @org.springframework.data.repository.query.Param("cvHash") String cvHash,
        @org.springframework.data.repository.query.Param("catalogHash") String catalogHash,
        @org.springframework.data.repository.query.Param("locations") String locations);

    Optional<MatchCvLink> findByCvId(String cvId);

    List<MatchCvLink> findByCandidateIdIn(Collection<Integer> candidateIds);
}
