package recruit.demo.cvimport;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import java.time.LocalDateTime;

@Entity
@Table(name = "cv_import_runs")
@Getter @Setter @NoArgsConstructor @AllArgsConstructor @Builder
public class CvImportRun {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "batch_id", nullable = false)
    private CvImportBatch batch;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 16)
    private CvImportRunStatus status;
    @Builder.Default @Column(name = "total_jobs", nullable = false)
    private int totalJobs = 0;
    @Builder.Default @Column(name = "done_jobs", nullable = false)
    private int doneJobs = 0;
    @Builder.Default @Column(name = "skipped_items", nullable = false)
    private int skippedItems = 0;
    @Column(name = "created_by", nullable = false)
    private Integer createdBy;
    @CreationTimestamp @Column(name = "started_at", nullable = false, updatable = false)
    private LocalDateTime startedAt;
    @Column(name = "finished_at")
    private LocalDateTime finishedAt;
}
