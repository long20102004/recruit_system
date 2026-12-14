package recruit.demo.cvimport;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.time.LocalDateTime;
import java.util.Optional;

public interface CvImportRunRepository extends JpaRepository<CvImportRun, Integer> {
    boolean existsByBatchIdAndBatchCompanyIdAndStatus(Integer batchId, Integer companyId, CvImportRunStatus status);
    @Modifying
    @Query("DELETE FROM CvImportRun r WHERE r.batch.id = :batchId AND r.batch.companyId = :companyId")
    int deleteForBatch(@Param("batchId") Integer batchId, @Param("companyId") Integer companyId);
    Optional<CvImportRun> findByIdAndBatchCompanyId(Integer id, Integer companyId);
    Optional<CvImportRun> findFirstByBatchIdAndBatchCompanyIdOrderByIdDesc(Integer batchId, Integer companyId);

    Optional<CvImportRun> findFirstByBatchIdAndStatus(Integer batchId, CvImportRunStatus status);

    @Modifying
    @Query("""
            UPDATE CvImportRun r SET r.status = recruit.demo.cvimport.CvImportRunStatus.FAILED, r.finishedAt = :now
            WHERE r.status = recruit.demo.cvimport.CvImportRunStatus.RUNNING
            """)
    int failRunning(@Param("now") LocalDateTime now);
}
