package recruit.demo.cvimport;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.CreationTimestamp;
import org.hibernate.annotations.UpdateTimestamp;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;
import java.time.LocalDateTime;
import java.util.Map;

@Entity
@Table(name = "cv_import_items")
@Getter @Setter @NoArgsConstructor @AllArgsConstructor @Builder
public class CvImportItem {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Integer id;
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "batch_id", nullable = false)
    private CvImportBatch batch;
    @Column(name = "company_id", nullable = false)
    private Integer companyId;
    @Column(name = "file_name", nullable = false)
    private String fileName;
    @Column(name = "file_key", length = 512)
    private String fileKey;
    @Column(name = "file_size", nullable = false)
    private long fileSize;
    @Column(name = "file_sha256", nullable = false, length = 64, columnDefinition = "char(64)")
    private String fileSha256;
    @Enumerated(EnumType.STRING) @Column(nullable = false, length = 16)
    private CvImportItemStatus status;
    @Enumerated(EnumType.STRING) @Column(name = "error_code", length = 32)
    private CvImportErrorCode errorCode;
    @Builder.Default @Column(nullable = false)
    private int attempts = 0;
    @Column(name = "next_attempt_at")
    private LocalDateTime nextAttemptAt;
    @Column(name = "locked_at")
    private LocalDateTime lockedAt;
    @Column(name = "full_name")
    private String fullName;
    private String email;
    @Column(length = 50)
    private String phone;
    @JdbcTypeCode(SqlTypes.JSON) @Column(name = "profile_json", columnDefinition = "json")
    private Map<String, Object> profileJson;
    @Column(name = "cvmatch_cv_id", length = 64)
    private String cvmatchCvId;
    @Builder.Default @Enumerated(EnumType.STRING) @Column(name = "sync_status", nullable = false, length = 16)
    private CvImportSyncStatus syncStatus = CvImportSyncStatus.PENDING;
    @ManyToOne(fetch = FetchType.LAZY) @JoinColumn(name = "matched_run_id")
    private CvImportRun matchedRun;
    @CreationTimestamp @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;
    @UpdateTimestamp @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;
    @Column(name = "expires_at", nullable = false)
    private LocalDateTime expiresAt;
}
