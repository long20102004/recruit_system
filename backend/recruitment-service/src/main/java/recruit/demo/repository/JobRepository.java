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

    /** Nạp sẵn công ty: Job.isOpenForApplications() cần trạng thái công ty, kể cả khi gọi ngoài transaction (ghép CV theo đợt). */
    @Override
    @org.springframework.data.jpa.repository.EntityGraph(attributePaths = "company")
    java.util.Optional<Job> findById(Integer id);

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

    @Query(value = """
            SELECT j FROM Job j JOIN FETCH j.company
            WHERE j.company.id = :companyId AND (:status IS NULL OR j.status = :status)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%')))
            ORDER BY j.createdAt DESC
            """, countQuery = """
            SELECT count(j) FROM Job j WHERE j.company.id = :companyId
              AND (:status IS NULL OR j.status = :status)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%')))
            """)
    Page<Job> searchMine(@Param("companyId") Integer companyId, @Param("status") JobStatus status,
                         @Param("keyword") String keyword, Pageable pageable);

    @Query("""
            SELECT j.status, count(j) FROM Job j WHERE j.company.id = :companyId
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%')))
            GROUP BY j.status
            """)
    List<Object[]> countMine(@Param("companyId") Integer companyId, @Param("keyword") String keyword);

    @Query("SELECT j.id FROM Job j WHERE j.company.id = :companyId AND j.status = recruit.demo.enums.JobStatus.PUBLISHED")
    List<Integer> findPublishedIds(@Param("companyId") Integer companyId);

    long countByCompanyIdAndStatus(Integer companyId, JobStatus status);

    @Query("SELECT j.id FROM Job j WHERE j.company.id = :companyId")
    List<Integer> findIdsByCompanyId(@Param("companyId") Integer companyId);

    long countByStatus(JobStatus status);

    List<Job> findByStatusAndDeadlineBefore(JobStatus status, LocalDateTime now);

    List<Job> findByCompanyIdAndStatusAndDeadlineBetweenOrderByDeadlineAsc(
            Integer companyId, JobStatus status, LocalDateTime start, LocalDateTime end);

    List<Job> findByStatus(JobStatus status);

    /*
     * Điều kiện lọc của trang tìm việc. Thành phố, cấp bậc và hình thức so với đúng giá trị mà API trả ra
     * (cột city, tin cũ thì JobServiceImpl.deriveCity / deriveLevel, nhãn hình thức ở frontend), để lọc phía server khớp với
     * giá trị người dùng thấy trong ô lọc. :city vẫn nhận chuỗi tự do (LIKE trên địa điểm) như trước.
     */
    String SEARCH_WHERE = """
            WHERE (:status IS NULL OR j.status = :status)
              AND j.lockedAt IS NULL AND j.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.description) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.company.name) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.workLocation) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(j.city) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR EXISTS (SELECT 1 FROM JobSkill js WHERE js.job = j
                              AND LOWER(js.skill.name) LIKE LOWER(CONCAT('%', :keyword, '%'))))
              AND (:city IS NULL
                   OR (j.city IS NULL AND LOWER(j.workLocation) LIKE LOWER(CONCAT('%', :city, '%')))
                   OR (CASE
                         WHEN j.city IS NOT NULL THEN j.city
                         WHEN LOWER(j.workLocation) LIKE '%hà nội%' OR LOWER(j.workLocation) LIKE '%ha noi%' THEN 'Hà Nội'
                         WHEN LOWER(j.workLocation) LIKE '%hồ chí minh%' OR LOWER(j.workLocation) LIKE '%hcm%'
                              OR LOWER(j.workLocation) LIKE '%sài gòn%' THEN 'TP. Hồ Chí Minh'
                         WHEN LOWER(j.workLocation) LIKE '%đà nẵng%' OR LOWER(j.workLocation) LIKE '%da nang%' THEN 'Đà Nẵng'
                         WHEN LOWER(j.workLocation) LIKE '%remote%' THEN 'Remote'
                         ELSE j.workLocation END) = :city)
              AND (:minSalary IS NULL OR COALESCE(j.salaryMax, j.salaryMin, 0) >= :minSalary)
              AND (:level IS NULL OR LOWER(CASE
                     WHEN j.level IS NOT NULL AND TRIM(j.level) <> '' THEN j.level
                     WHEN LOWER(j.title) LIKE '%intern%' OR LOWER(j.title) LIKE '%thực tập%' THEN 'Intern'
                     WHEN LOWER(j.title) LIKE '%junior%' OR LOWER(j.title) LIKE '%fresher%' THEN 'Junior'
                     WHEN LOWER(j.title) LIKE '%senior%' OR LOWER(j.title) LIKE '%lead%' THEN 'Senior'
                     WHEN LOWER(j.title) LIKE '%mid%' THEN 'Mid'
                     ELSE 'Junior' END) = LOWER(:level))
              AND (:workType IS NULL OR LOWER(CASE
                     WHEN j.employmentType IS NULL OR TRIM(j.employmentType) = '' THEN 'Hybrid'
                     WHEN UPPER(TRIM(j.employmentType)) = 'FULL_TIME' THEN 'Toàn thời gian'
                     WHEN UPPER(TRIM(j.employmentType)) = 'PART_TIME' THEN 'Bán thời gian'
                     WHEN UPPER(TRIM(j.employmentType)) = 'INTERNSHIP' THEN 'Thực tập'
                     WHEN UPPER(TRIM(j.employmentType)) = 'CONTRACT' THEN 'Hợp đồng'
                     WHEN UPPER(TRIM(j.employmentType)) = 'FREELANCE' THEN 'Freelance'
                     WHEN UPPER(TRIM(j.employmentType)) = 'REMOTE' THEN 'Remote'
                     WHEN UPPER(TRIM(j.employmentType)) = 'HYBRID' THEN 'Hybrid'
                     WHEN UPPER(TRIM(j.employmentType)) = 'ONSITE' THEN 'Tại văn phòng'
                     ELSE j.employmentType END) = LOWER(:workType))
            """;

    @Query(value = "SELECT j FROM Job j JOIN FETCH j.company " + SEARCH_WHERE
            + " ORDER BY j.postedAt DESC, j.createdAt DESC, j.id DESC",
            countQuery = "SELECT count(j) FROM Job j " + SEARCH_WHERE)
    Page<Job> search(@Param("keyword") String keyword,
                     @Param("city") String city,
                     @Param("status") JobStatus status,
                     @Param("minSalary") BigDecimal minSalary,
                     @Param("level") String level,
                     @Param("workType") String workType,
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
            SELECT j.status, count(j) FROM Job j JOIN j.company c
            WHERE (:companyId IS NULL OR c.id = :companyId)
              AND (:keyword IS NULL OR LOWER(j.title) LIKE LOWER(CONCAT('%', :keyword, '%'))
                   OR LOWER(c.name) LIKE LOWER(CONCAT('%', :keyword, '%')))
            GROUP BY j.status
            """)
    List<Object[]> countAdmin(@Param("companyId") Integer companyId, @Param("keyword") String keyword);

    @Query("SELECT DISTINCT c.id, c.name FROM Job j JOIN j.company c ORDER BY c.name, c.id")
    List<Object[]> adminCompanyOptions();

    /**
     * Các cột để dựng bộ lọc của trang tìm việc: city, workLocation, level, title, employmentType, số tin.
     * Điều kiện tin đang tuyển phải khớp với SEARCH_WHERE.
     */
    @Query("""
            SELECT j.city, j.workLocation, j.level, j.title, j.employmentType, count(j) FROM Job j
            WHERE j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND j.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            GROUP BY j.city, j.workLocation, j.level, j.title, j.employmentType
            """)
    List<Object[]> openFilterRows();

    /** Kỹ năng bắt buộc xuất hiện nhiều nhất trong các tin đang tuyển: tên, số tin. */
    @Query("""
            SELECT js.skill.name, count(j) FROM JobSkill js JOIN js.job j
            WHERE js.required = true AND j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND j.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            GROUP BY js.skill.name
            ORDER BY count(j) DESC, js.skill.name
            """)
    List<Object[]> openPopularSkills(Pageable pageable);

    @Query("""
            SELECT js.job.id FROM JobSkill js
            WHERE js.job.id <> :jobId AND js.job.status = :status AND js.job.lockedAt IS NULL
                AND js.job.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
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
              AND j.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            ORDER BY j.postedAt DESC, j.id DESC
            """)
    Page<Job> companyJobs(@Param("companyId") int companyId, @Param("status") JobStatus status, Pageable pageable);

    @Query("""
            SELECT j FROM Job j WHERE j.company.id = :companyId
              AND j.status = recruit.demo.enums.JobStatus.PUBLISHED AND j.lockedAt IS NULL
              AND j.company.status <> recruit.demo.enums.CompanyStatus.LOCKED
              AND (j.deadline IS NULL OR j.deadline > CURRENT_TIMESTAMP)
            ORDER BY j.postedAt DESC, j.id DESC
            """)
    List<Job> openJobsOfCompany(@Param("companyId") Integer companyId);

    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT j FROM Job j WHERE j.id = :id")
    java.util.Optional<Job> findForUpdate(@Param("id") Integer id);
}
