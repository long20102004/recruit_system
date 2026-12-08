package recruit.demo.cvimport;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;

@Data
@ConfigurationProperties(prefix = "app.cv-import")
public class CvImportProperties {
    private int maxItemsPerBatch = 50;
    private int maxPages = 10;
    private int retentionDays = 90;
    private Extract extract = new Extract();
    private Match match = new Match();
    private Cleanup cleanup = new Cleanup();

    @Data
    public static class Extract {
        private long pollMs = 3000;
        private int maxAttempts = 3;
        private int backoffBaseSeconds = 30;
        private int staleLockMinutes = 10;
        private int candidateWaitMaxSeconds = 120;
    }

    @Data
    public static class Match {
        private int chunkSize = 25;
    }

    @Data
    public static class Cleanup {
        private long intervalMs = 3600000;
    }
}
