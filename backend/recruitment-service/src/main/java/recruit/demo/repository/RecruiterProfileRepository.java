package recruit.demo.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import recruit.demo.entity.RecruiterProfile;

import java.util.List;
import java.util.Optional;

public interface RecruiterProfileRepository extends JpaRepository<RecruiterProfile, Integer> {
    @org.springframework.data.jpa.repository.Modifying
    @org.springframework.data.jpa.repository.Query(value="INSERT IGNORE INTO recruiter_profiles (user_id, company_id, position) VALUES (:userId, :companyId, 'Nhà tuyển dụng')", nativeQuery=true)
    void insertIfAbsent(@org.springframework.data.repository.query.Param("userId") Integer userId,
        @org.springframework.data.repository.query.Param("companyId") Integer companyId);


    Optional<RecruiterProfile> findFirstByUserIdOrderByCreatedAtAsc(Integer userId);

    /** Người chưa báo công ty sang identity-service. */
    @Query("SELECT DISTINCT rp.userId FROM RecruiterProfile rp WHERE rp.linked = false")
    List<Integer> findUnlinkedUserIds();
}
