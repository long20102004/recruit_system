package recruit.demo.service.cv;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.http.HttpStatus;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import recruit.demo.client.AiJsonClient;
import recruit.demo.exception.ApiException;
import recruit.demo.extraction.docx.DocxTextExtractor;
import recruit.demo.extraction.pdf.PdfTextExtractor;
import tools.jackson.databind.JsonNode;
import java.io.IOException;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.LongSupplier;
@Service
public class CvExtractionModule {
    private static final Logger log = LoggerFactory.getLogger(CvExtractionModule.class);
    private final AiJsonClient http;
    private final String url;
    private final AtomicInteger candidates = new AtomicInteger();
    private final long waitNanos;
    private final LongSupplier clock;
    private final Sleeper sleeper;

    @FunctionalInterface
    interface Sleeper { void sleep(long millis) throws InterruptedException; }

    public CvExtractionModule(AiJsonClient http, @Value("${app.cv-extraction.base-url}") String url) {
        this(http, url, 120, System::nanoTime, Thread::sleep);
    }
    @Autowired
    public CvExtractionModule(AiJsonClient http, @Value("${app.cv-extraction.base-url}") String url,
                              @Value("${app.cv-import.extract.candidate-wait-max-seconds:120}") long waitSeconds) {
        this(http, url, waitSeconds, System::nanoTime, Thread::sleep);
    }
    CvExtractionModule(AiJsonClient http, String url, long waitSeconds, LongSupplier clock, Sleeper sleeper) {
        this.http = http; this.url = url;
        this.waitNanos = TimeUnit.SECONDS.toNanos(Math.max(0, waitSeconds));
        this.clock = clock; this.sleeper = sleeper;
    }

    public JsonNode extract(byte[] pdf) {
        return extract(pdf, CvFileType.PDF);
    }

    public JsonNode extract(byte[] bytes, CvFileType type) {
        candidates.incrementAndGet();
        try {
            return extractUncounted(bytes, type == null ? CvFileType.PDF : type);
        } finally {
            candidates.decrementAndGet();
        }
    }

    public JsonNode extractBackground(byte[] pdf) {
        long start = clock.getAsLong();
        while (candidates.get() > 0) {
            long remaining = waitNanos - (clock.getAsLong() - start);
            if (remaining <= 0) {
                log.warn("Maximum wait for candidate CV extraction reached; starting background extraction");
                break;
            }
            try {
                sleeper.sleep(Math.max(1, Math.min(1000, TimeUnit.NANOSECONDS.toMillis(remaining))));
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new ApiException(HttpStatus.SERVICE_UNAVAILABLE, "AI call interrupted");
            }
        }
        return extractUncounted(pdf, CvFileType.PDF);
    }

    private JsonNode extractUncounted(byte[] bytes, CvFileType type) {
        return callExtractionApi(extractText(bytes, type));
    }

    private String extractText(byte[] bytes, CvFileType type) {
        if (type == CvFileType.DOCX) {
            String text;
            try {
                text = new DocxTextExtractor().extract(bytes);
            } catch (IOException ex) {
                throw new ApiException(HttpStatus.BAD_REQUEST, "File DOCX không hợp lệ hoặc bị hỏng");
            }
            if (text == null || text.strip().length() < PdfTextExtractor.MIN_TEXT_CHARS) {
                throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "File DOCX không có nội dung chữ đọc được");
            }
            return text;
        }
        String text;
        try {
            text = new PdfTextExtractor().extract(bytes).fullText();
        } catch (IOException | IllegalArgumentException ex) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "Invalid PDF or too many pages");
        }
        if (text == null || text.strip().length() < PdfTextExtractor.MIN_TEXT_CHARS) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "PDF has no readable text; OCR is required for scanned CVs");
        }
        return text;
    }

    private JsonNode callExtractionApi(String text) {
        var response = http.post(url + "/api/v1/extract-cv?include=kg", Map.of("cv_text", text));
        var data = response.get("data");
        if (data == null || !data.isObject() || data.isEmpty())
            throw new ApiException(HttpStatus.BAD_GATEWAY, "Extraction service returned no profile");
        return data;
    }
}
