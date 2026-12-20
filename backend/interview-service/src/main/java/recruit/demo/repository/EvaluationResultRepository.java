package recruit.demo.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import recruit.demo.entity.EvaluationResult;

import java.time.LocalDateTime;
import java.util.Optional;

public interface EvaluationResultRepository extends JpaRepository<EvaluationResult, Integer> {
    Optional<EvaluationResult> findByResponseId(Integer responseId);

    @Query("SELECT AVG(e.predictedScore) FROM EvaluationResult e")
    Double averageScoreAll();

    @Query("""
            SELECT AVG(e.predictedScore) FROM EvaluationResult e
            JOIN e.response r
            JOIN r.sessionQuestion sq
            JOIN sq.session s
            WHERE s.jobId IN :jobIds
              AND s.applicationId IS NOT NULL
              AND s.status = recruit.demo.enums.SessionStatus.COMPLETED
              AND s.completedAt >= :since
            """)
    Double averageScoreForJobs(@Param("jobIds") java.util.Collection<Integer> jobIds,
                               @Param("since") LocalDateTime since);
}
