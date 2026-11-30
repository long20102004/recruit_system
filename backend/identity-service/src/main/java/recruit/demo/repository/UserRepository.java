package recruit.demo.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import recruit.demo.entity.User;
import recruit.demo.enums.AccountType;
import recruit.demo.enums.UserStatus;

import java.time.LocalDateTime;
import java.util.Optional;

public interface UserRepository extends JpaRepository<User, Integer> {
    Optional<User> findByEmailIgnoreCase(String email);
    Optional<User> findByGoogleSub(String googleSub);
    boolean existsByEmailIgnoreCase(String email);
    long countByCreatedAtAfter(LocalDateTime since);
    long countByAccountType(AccountType accountType);
    long countByStatus(UserStatus status);

    /** Tìm theo email / họ tên (chứa, không phân biệt hoa thường) và trạng thái; tham số null = bỏ qua. */
    @Query("""
            SELECT u FROM User u
            WHERE (:q IS NULL OR LOWER(u.email) LIKE LOWER(CONCAT('%', :q, '%'))
                              OR LOWER(u.fullName) LIKE LOWER(CONCAT('%', :q, '%')))
              AND (:status IS NULL OR u.status = :status)
            """)
    Page<User> search(@Param("q") String q, @Param("status") UserStatus status, Pageable pageable);

    @org.springframework.data.jpa.repository.Modifying(clearAutomatically = true, flushAutomatically = true)
    @org.springframework.data.jpa.repository.Query("UPDATE User u SET u.companyId = :companyId WHERE u.id = :id "
            + "AND u.companyId IS NULL AND u.accountType = recruit.demo.enums.AccountType.COMPANY")
    int linkCompany(@org.springframework.data.repository.query.Param("id") Integer id,
                    @org.springframework.data.repository.query.Param("companyId") Integer companyId);

    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @org.springframework.data.jpa.repository.Query("SELECT u FROM User u WHERE u.id = :id")
    java.util.Optional<User> findForUpdate(@org.springframework.data.repository.query.Param("id") Integer id);
}
