package recruit.demo.cvimport;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.Optional;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface CvImportBatchRepository extends JpaRepository<CvImportBatch, Integer> {
    Optional<CvImportBatch> findByIdAndCompanyId(Integer id, Integer companyId);
    Page<CvImportBatch> findByCompanyId(Integer companyId, Pageable pageable);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT b FROM CvImportBatch b WHERE b.id = :id AND b.companyId = :companyId")
    Optional<CvImportBatch> findByIdForUpdate(@Param("id") Integer id, @Param("companyId") Integer companyId);
}
