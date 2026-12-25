package recruit.demo.cvimport;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;
import java.util.Optional;
import java.time.LocalDateTime;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import recruit.demo.cvimport.dto.CvImportDtos.JobSummaryDto;

public interface CvImportMatchRepository extends JpaRepository<CvImportMatch, Integer> {
    @Modifying
    @Query("DELETE FROM CvImportMatch m WHERE m.item.id = :itemId AND m.item.companyId = :companyId")
    int deleteForItem(@Param("itemId") Integer itemId, @Param("companyId") Integer companyId);
    Optional<CvImportMatch> findByIdAndItemCompanyId(Integer id, Integer companyId);

    Optional<CvImportMatch> findByIdAndItemCompanyIdAndItemStatusNot(Integer id, Integer companyId, CvImportItemStatus status);

    @Query("""
            SELECT m FROM CvImportMatch m JOIN m.item i JOIN m.job j
            WHERE i.companyId = :companyId AND i.batch.id = :batchId AND j.company.id = :companyId
              AND i.status <> recruit.demo.cvimport.CvImportItemStatus.DELETING
              AND j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND (j.deadline IS NULL OR j.deadline > :now)
              AND (:jobId IS NULL OR j.id = :jobId) AND (:itemId IS NULL OR i.id = :itemId)
              AND (:filterBands = false OR m.band IN :bands)
            ORDER BY m.capApplied ASC, m.score DESC, m.id ASC
            """)
    Page<CvImportMatch> findResults(@Param("companyId") Integer companyId, @Param("batchId") Integer batchId,
            @Param("jobId") Integer jobId, @Param("itemId") Integer itemId, @Param("filterBands") boolean filterBands,
            @Param("bands") List<String> bands, @Param("now") LocalDateTime now, Pageable pageable);

    @Query("""
            SELECT new recruit.demo.cvimport.dto.CvImportDtos$JobSummaryDto(
                j.id, j.title, SUM(CASE WHEN m.band = 'high' THEN 1L ELSE 0L END),
                SUM(CASE WHEN m.band = 'mid' THEN 1L ELSE 0L END),
                SUM(CASE WHEN m.band = 'low' THEN 1L ELSE 0L END), COUNT(m),
                CASE WHEN SUM(CASE WHEN link.jobId IS NULL OR link.contentHash IS NULL
                    OR m.jdHash <> link.contentHash THEN 1L ELSE 0L END) > 0 THEN true ELSE false END)
            FROM CvImportMatch m JOIN m.item i JOIN m.job j
            LEFT JOIN MatchJdLink link ON link.jobId = j.id
            WHERE i.companyId = :companyId AND i.batch.id = :batchId AND j.company.id = :companyId
              AND i.status <> recruit.demo.cvimport.CvImportItemStatus.DELETING
              AND j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND (j.deadline IS NULL OR j.deadline > :now)
            GROUP BY j.id, j.title
            ORDER BY SUM(CASE WHEN m.band = 'high' THEN 1L ELSE 0L END) DESC, j.id ASC
            """)
    List<JobSummaryDto> summarizeResults(@Param("companyId") Integer companyId, @Param("batchId") Integer batchId,
                                         @Param("now") LocalDateTime now);

    List<CvImportMatch> findByJobIdAndItemBatchId(Integer jobId, Integer batchId);

    @Modifying
    @Query("""
            DELETE FROM CvImportMatch m WHERE m.run.id <> :runId
            AND m.item.id IN (SELECT i.id FROM CvImportItem i WHERE i.batch.id = :batchId)
            """)
    int deletePreviousRuns(@Param("batchId") Integer batchId, @Param("runId") Integer runId);
}
