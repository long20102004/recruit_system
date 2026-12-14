package recruit.demo.cvimport;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.Lock;
import jakarta.persistence.LockModeType;
import org.springframework.data.repository.query.Param;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

public interface CvImportItemRepository extends JpaRepository<CvImportItem, Integer> {
    @Query("SELECT i.cvmatchCvId FROM CvImportItem i WHERE i.cvmatchCvId IS NOT NULL")
    List<String> findAllCvmatchCvIds();
    Optional<CvImportItem> findByIdAndCompanyId(Integer id, Integer companyId);
    long countByBatchIdAndStatusNot(Integer batchId, CvImportItemStatus status);
    Optional<CvImportItem> findByCompanyIdAndFileSha256(Integer companyId, String fileSha256);
    Optional<CvImportItem> findByCompanyIdAndFileSha256AndStatusNot(Integer companyId, String fileSha256, CvImportItemStatus status);
    Optional<CvImportItem> findByIdAndBatchIdAndCompanyIdAndStatusNot(Integer id, Integer batchId, Integer companyId, CvImportItemStatus status);
    Optional<CvImportItem> findByIdAndCompanyIdAndStatusNot(Integer id, Integer companyId, CvImportItemStatus status);
    long countByBatchIdAndCompanyIdAndStatusNot(Integer batchId, Integer companyId, CvImportItemStatus status);
    List<CvImportItem> findByBatchIdAndCompanyIdAndStatusNotOrderByIdAsc(Integer batchId, Integer companyId, CvImportItemStatus status);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT i FROM CvImportItem i WHERE i.batch.id = :batchId AND i.companyId = :companyId AND i.status <> :status")
    List<CvImportItem> findActiveForUpdate(@Param("batchId") Integer batchId, @Param("companyId") Integer companyId, @Param("status") CvImportItemStatus status);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    List<CvImportItem> findByBatchIdAndStatusOrderByIdAsc(Integer batchId, CvImportItemStatus status);

    List<CvImportItem> findByMatchedRunIdOrderByIdAsc(Integer runId);

    List<CvImportItem> findByExpiresAtBefore(LocalDateTime now);

    @Query("SELECT i FROM CvImportItem i JOIN FETCH i.batch WHERE i.expiresAt < :now OR i.status = recruit.demo.cvimport.CvImportItemStatus.DELETING")
    List<CvImportItem> findCleanupCandidates(@Param("now") LocalDateTime now);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT i FROM CvImportItem i WHERE i.id = :id AND i.batch.id = :batchId AND i.companyId = :companyId")
    Optional<CvImportItem> findForCleanup(@Param("id") Integer id, @Param("batchId") Integer batchId, @Param("companyId") Integer companyId);

    List<CvImportItem> findByBatchIdAndCompanyIdOrderByIdAsc(Integer batchId, Integer companyId);
    long countByBatchIdAndCompanyId(Integer batchId, Integer companyId);

    @Query("SELECT i FROM CvImportItem i WHERE i.status = recruit.demo.cvimport.CvImportItemStatus.QUEUED AND (i.nextAttemptAt IS NULL OR i.nextAttemptAt <= :now) ORDER BY i.id ASC LIMIT 1")
    Optional<CvImportItem> findNextQueued(@Param("now") LocalDateTime now);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT i FROM CvImportItem i WHERE i.id = :id AND i.status = recruit.demo.cvimport.CvImportItemStatus.EXTRACTING AND i.lockedAt = :lockedAt")
    Optional<CvImportItem> findClaimedForUpdate(@Param("id") Integer id, @Param("lockedAt") LocalDateTime lockedAt);

    @Modifying
    @Query("UPDATE CvImportItem i SET i.status = recruit.demo.cvimport.CvImportItemStatus.EXTRACTING, i.lockedAt = :now WHERE i.id = :id AND i.status = recruit.demo.cvimport.CvImportItemStatus.QUEUED")
    int claim(@Param("id") Integer id, @Param("now") LocalDateTime now);

    @Modifying
    @Query("UPDATE CvImportItem i SET i.status = recruit.demo.cvimport.CvImportItemStatus.QUEUED, i.lockedAt = NULL WHERE i.status = recruit.demo.cvimport.CvImportItemStatus.EXTRACTING AND i.lockedAt < :cutoff")
    int releaseStaleLocks(@Param("cutoff") LocalDateTime cutoff);
}
