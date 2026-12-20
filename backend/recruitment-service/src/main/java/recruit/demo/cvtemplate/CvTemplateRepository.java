package recruit.demo.cvtemplate;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface CvTemplateRepository extends JpaRepository<CvTemplate, Integer> {

    List<CvTemplate> findAllByOrderByDefaultTemplateDescIdAsc();

    List<CvTemplate> findByStatusOrderByDefaultTemplateDescIdAsc(CvTemplateStatus status);

    Optional<CvTemplate> findFirstByDefaultTemplateTrue();

    /** Khoá mọi mẫu theo thứ tự id, để việc đổi mẫu mặc định chạy lần lượt. */
    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @org.springframework.data.jpa.repository.Query("SELECT t FROM CvTemplate t ORDER BY t.id")
    List<CvTemplate> lockAll();

    boolean existsByNameIgnoreCase(String name);

    boolean existsByNameIgnoreCaseAndIdNot(String name, Integer id);
}
