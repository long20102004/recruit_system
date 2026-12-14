package recruit.demo.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import recruit.demo.entity.Job;
import recruit.demo.enums.JobStatus;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public interface JobRepository extends JpaRepository<Job, Integer> {

    @Query(value = """
            SELECT j FROM Job j
            JOIN FETCH j.company
            WHERE j.company.id = :companyId
            ORDER BY j.createdAt DESC
            """,
            countQuery = """
            SELECT count(j) FROM Job j
            WHERE j.company.id = :companyId
            """)
    Page<Job> findByCompanyIdOrderByCreatedAtDesc(@Param("companyId") Integer companyId, Pageable pageable);

    long countByCompanyIdAndStatus(Integer companyId, JobStatus status);

    @Query("SELECT j.id FROM Job j WHERE j.company.id = :companyId")
    List<Integer> findIdsByCompanyId(@Param("companyId") Integer companyId);

    long countByStatus(JobStatus status);

    List<Job> findByStatusAndDeadlineBefore(JobStatus status, LocalDateTime now);

    List<Job> findByCompanyIdAndStatusAndDeadlineBetweenOrderByDeadlineAsc(
            Integer companyId, JobStatus status, LocalDateTime start, LocalDateTime end);

    List<Job> findByStatus(JobStatus status);

    @Query(value = """
            SELECT j FROM Job j
            JOIN FETCH j.company
            WHERE (:status IS NULL OR j.status = :status)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.description) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.company.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
              AND (:city IS NULL OR LOWER(j.workLocation) LIKE LOWER(CONCAT('%', :city, '%')))
              AND (:minSalary IS NULL OR COALESCE(j.salaryMax, j.salaryMin, 0) >= :minSalary)
            ORDER BY j.postedAt DESC, j.createdAt DESC
            """,
            countQuery = """
            SELECT count(j) FROM Job j
            WHERE (:status IS NULL OR j.status = :status)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.description) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.company.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
              AND (:city IS NULL OR LOWER(j.workLocation) LIKE LOWER(CONCAT('%', :city, '%')))
              AND (:minSalary IS NULL OR COALESCE(j.salaryMax, j.salaryMin, 0) >= :minSalary)
            """)
    Page<Job> search(@Param("keyword") String keyword,
                     @Param("city") String city,
                     @Param("status") JobStatus status,
                     @Param("minSalary") BigDecimal minSalary,
                     Pageable pageable);

    @Query(value = """
            SELECT j FROM Job j
            JOIN FETCH j.company c
            WHERE (:status IS NULL OR j.status = :status)
              AND (:companyId IS NULL OR c.id = :companyId)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(c.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
            ORDER BY j.createdAt DESC
            """,
            countQuery = """
            SELECT count(j) FROM Job j
            JOIN j.company c
            WHERE (:status IS NULL OR j.status = :status)
              AND (:companyId IS NULL OR c.id = :companyId)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(c.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
            """)
    Page<Job> adminSearch(@Param("status") JobStatus status,
                          @Param("companyId") Integer companyId,
                          @Param("keyword") String keyword,
                          Pageable pageable);

    @Query("""
            SELECT js.job.id FROM JobSkill js
            WHERE js.job.id <> :jobId AND js.job.status = :status AND js.job.lockedAt IS NULL
                AND (js.job.deadline IS NULL OR js.job.deadline > CURRENT_TIMESTAMP)
                AND js.skill.id IN (SELECT source.skill.id FROM JobSkill source WHERE source.job.id = :jobId)
            GROUP BY js.job.id
            ORDER BY COUNT(js.id) DESC, js.job.id DESC
            """)
    List<Integer> findSimilarJobIds(@Param("jobId") Integer jobId,
                                    @Param("status") JobStatus status,
                                    Pageable pageable);

    @Query("""
            SELECT j FROM Job j WHERE j.company.id = :companyId AND j.status = :status AND j.lockedAt IS NULL
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            ORDER BY j.postedAt DESC, j.id DESC
            """)
    Page<Job> companyJobs(@Param("companyId") int companyId, @Param("status") JobStatus status, Pageable pageable);

    @Query("""
            SELECT j FROM Job j WHERE j.company.id = :companyId
              AND j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            ORDER BY j.postedAt DESC, j.id DESC
            """)
    List<Job> openJobsOfCompany(@Param("companyId") Integer companyId);

    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT j FROM Job j WHERE j.id = :id")
    java.util.Optional<Job> findForUpdate(@Param("id") Integer id);
}
