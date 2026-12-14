package recruit.demo.cvimport;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import recruit.demo.entity.Job;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

@Entity
@Table(name = "cv_import_matches")
@Getter @Setter @NoArgsConstructor @AllArgsConstructor @Builder
public class CvImportMatch {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "item_id", nullable = false)
    private CvImportItem item;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "job_id", nullable = false)
    private Job job;
    @ManyToOne(fetch = FetchType.LAZY, optional = false) @JoinColumn(name = "run_id", nullable = false)
    private CvImportRun run;
    @Column(nullable = false, precision = 6, scale = 2)
    private BigDecimal score;
    @Column(nullable = false, length = 8)
    private String band;
    @Column(name = "cap_applied", nullable = false)
    private boolean capApplied;
    @JdbcTypeCode(SqlTypes.JSON) @Column(columnDefinition = "json")
    private List<String> met;
    @JdbcTypeCode(SqlTypes.JSON) @Column(columnDefinition = "json")
    private List<String> partial;
    @JdbcTypeCode(SqlTypes.JSON) @Column(columnDefinition = "json")
    private List<String> missing;
    @Column(name = "jd_hash", nullable = false, length = 64)
    private String jdHash;
    @Column(name = "cvmatch_run_id", nullable = false, length = 64)
    private String cvmatchRunId;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "explanation_json", columnDefinition = "json")
    private Map<String, Object> explanationJson;
}
