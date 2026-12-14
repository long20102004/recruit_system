package recruit.demo.cvimport;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import java.time.LocalDateTime;

@Entity
@Table(name = "cv_import_batches")
@Getter @Setter @NoArgsConstructor @AllArgsConstructor @Builder
public class CvImportBatch {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;
    @Column(name = "company_id", nullable = false)
    private Integer companyId;
    @Column(nullable = false)
    private String name;
    @Column(name = "consent_at", nullable = false)
    private LocalDateTime consentAt;
    @Column(name = "created_by", nullable = false)
    private Integer createdBy;
    @CreationTimestamp @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;
}
