package recruit.demo.repository;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import recruit.demo.entity.InterviewQuestion;

import java.util.List;

public interface InterviewQuestionRepository extends JpaRepository<InterviewQuestion, Integer> {
    @Query("select q.questionText from InterviewQuestion q where q.archived = false")
    List<String> findUnarchivedQuestionTexts();
    Page<InterviewQuestion> findByArchivedFalseOrderByIdDesc(Pageable pageable);

    @Query(value = """
            SELECT q FROM InterviewQuestion q
            WHERE q.archived = false
              AND (:q IS NULL OR LOWER(q.questionText) LIKE LOWER(CONCAT('%', :q, '%')))
              AND (:topic IS NULL OR COALESCE(q.topic, q.skill, 'Khác') = :topic)
              AND (:level IS NULL OR COALESCE(q.seniority, 'Junior') = :level)
              AND (:reviewed IS NULL OR q.reviewed = :reviewed)
            ORDER BY q.id DESC
            """,
            countQuery = """
            SELECT COUNT(q) FROM InterviewQuestion q
            WHERE q.archived = false
              AND (:q IS NULL OR LOWER(q.questionText) LIKE LOWER(CONCAT('%', :q, '%')))
              AND (:topic IS NULL OR COALESCE(q.topic, q.skill, 'Khác') = :topic)
              AND (:level IS NULL OR COALESCE(q.seniority, 'Junior') = :level)
              AND (:reviewed IS NULL OR q.reviewed = :reviewed)
            """)
    Page<InterviewQuestion> searchAdmin(@Param("q") String q, @Param("topic") String topic,
            @Param("level") String level, @Param("reviewed") Boolean reviewed, Pageable pageable);

    @Query("""
            SELECT DISTINCT COALESCE(q.topic, q.skill, 'Khác')
            FROM InterviewQuestion q
            WHERE q.archived = false
            ORDER BY COALESCE(q.topic, q.skill, 'Khác') ASC
            """)
    List<String> findDistinctAdminTopics();

    @org.springframework.data.jpa.repository.Lock(jakarta.persistence.LockModeType.PESSIMISTIC_WRITE)
    @org.springframework.data.jpa.repository.Query("select q from InterviewQuestion q where q.id = :id and q.archived = false")
    java.util.Optional<InterviewQuestion> findEditable(@org.springframework.data.repository.query.Param("id") Integer id);

    List<InterviewQuestion> findByActiveTrueOrderByIdAsc();
    Page<InterviewQuestion> findByActiveTrueOrderByIdAsc(Pageable pageable);

    @Query(value = """
            SELECT q FROM InterviewQuestion q
            WHERE q.active = true
              AND (:q IS NULL OR LOWER(q.questionText) LIKE LOWER(CONCAT('%', :q, '%')))
              AND (:topic IS NULL OR q.topic = :topic)
              AND (:level IS NULL OR q.difficulty = :level)
            ORDER BY q.id ASC
            """,
            countQuery = """
            SELECT COUNT(q) FROM InterviewQuestion q
            WHERE q.active = true
              AND (:q IS NULL OR LOWER(q.questionText) LIKE LOWER(CONCAT('%', :q, '%')))
              AND (:topic IS NULL OR q.topic = :topic)
              AND (:level IS NULL OR q.difficulty = :level)
            """)
    Page<InterviewQuestion> searchActive(@Param("q") String q, @Param("topic") String topic,
            @Param("level") String level, Pageable pageable);

    @Query("""
            SELECT DISTINCT q.topic
            FROM InterviewQuestion q
            WHERE q.active = true AND q.topic IS NOT NULL AND q.topic <> ''
            ORDER BY q.topic ASC
            """)
    List<String> findDistinctActiveTopics();

    long countByActiveTrue();
}
