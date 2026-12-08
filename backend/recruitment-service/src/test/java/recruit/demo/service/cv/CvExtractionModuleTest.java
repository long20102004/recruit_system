package recruit.demo.service.cv;
import org.junit.jupiter.api.Test;
import org.apache.pdfbox.pdmodel.*;
import org.apache.pdfbox.pdmodel.font.*;
import org.apache.poi.xwpf.usermodel.XWPFDocument;
import recruit.demo.client.AiJsonClient;
import tools.jackson.databind.*;
import java.io.ByteArrayOutputStream;
import java.util.Map;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import static org.junit.jupiter.api.Assertions.*;
class CvExtractionModuleTest {
    private byte[] readablePdf() throws Exception {
        try (PDDocument doc = new PDDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            PDPage page = new PDPage(); doc.addPage(page);
            try (PDPageContentStream content = new PDPageContentStream(doc, page)) {
                content.beginText(); content.setFont(new PDType1Font(Standard14Fonts.FontName.HELVETICA), 12);
                content.newLineAtOffset(30, 700);
                content.showText("Test Candidate with experience in Java Spring Boot MySQL Docker and REST API development.");
                content.endText();
            }
            doc.save(out); return out.toByteArray();
        }
    }

    @Test void backgroundWaitsForCandidateAndStopsWaitingAtTimeout() throws Exception {
        var entered = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var calls = new AtomicInteger();
        var now = new AtomicLong();
        var sleeps = new AtomicInteger();
        var mapper = new ObjectMapper();
        var fake = new AiJsonClient(mapper) {
            @Override public JsonNode post(String url, Object body) {
                if (calls.incrementAndGet() == 1) {
                    entered.countDown();
                    try { if (!release.await(5, TimeUnit.SECONDS)) throw new AssertionError("candidate timed out"); }
                    catch (InterruptedException ex) { Thread.currentThread().interrupt(); throw new AssertionError(ex); }
                }
                return mapper.readTree("{\"data\":{\"ok\":true}}");
            }
        };
        var module = new CvExtractionModule(fake, "http://extract", 2, now::get, millis -> {
            sleeps.incrementAndGet(); now.addAndGet(TimeUnit.MILLISECONDS.toNanos(millis));
        });
        byte[] pdf = readablePdf();
        var executor = Executors.newSingleThreadExecutor();
        try {
            var candidate = executor.submit(() -> module.extract(pdf));
            assertTrue(entered.await(5, TimeUnit.SECONDS));
            assertTrue(module.extractBackground(pdf).path("ok").asBoolean());
            assertEquals(2, sleeps.get());
            release.countDown();
            candidate.get(5, TimeUnit.SECONDS);
            module.extractBackground(pdf);
            assertEquals(2, sleeps.get());
        } finally { release.countDown(); executor.shutdownNow(); }
    }

    @Test void backgroundDoesNotCountAsCandidate() throws Exception {
        var mapper = new ObjectMapper();
        var entered = new CountDownLatch(1);
        var release = new CountDownLatch(1);
        var calls = new AtomicInteger();
        var sleeps = new AtomicInteger();
        var now = new AtomicLong();
        var fake = new AiJsonClient(mapper) {
            @Override public JsonNode post(String url, Object body) {
                if (calls.incrementAndGet() == 1) {
                    entered.countDown();
                    try { if (!release.await(5, TimeUnit.SECONDS)) throw new AssertionError("background timed out"); }
                    catch (InterruptedException ex) { Thread.currentThread().interrupt(); throw new AssertionError(ex); }
                }
                return mapper.readTree("{\"data\":{\"ok\":true}}");
            }
        };
        var module = new CvExtractionModule(fake, "http://extract", 2, now::get, millis -> {
            sleeps.incrementAndGet(); now.addAndGet(TimeUnit.MILLISECONDS.toNanos(millis));
        });
        byte[] pdf = readablePdf();
        var executor = Executors.newSingleThreadExecutor();
        try {
            var first = executor.submit(() -> module.extractBackground(pdf));
            assertTrue(entered.await(5, TimeUnit.SECONDS));
            assertTrue(module.extractBackground(pdf).path("ok").asBoolean());
            assertEquals(0, sleeps.get());
            release.countDown(); first.get(5, TimeUnit.SECONDS);
        } finally { release.countDown(); executor.shutdownNow(); }
    }
    @Test void readablePdfReachesExtractionApiAndReturnsStructuredProfile() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AiJsonClient fake = new AiJsonClient(mapper) {
            @Override public JsonNode post(String url, Object body) {
                assertEquals("http://extract/api/v1/extract-cv?include=kg", url);
                assertTrue(((Map<?,?>)body).get("cv_text").toString().contains("Java Spring Boot"));
                return mapper.readTree("{\"data\":{\"skills\":[\"Java\"]}}");
            }
        };
        byte[] bytes;
        try (PDDocument doc = new PDDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            PDPage page = new PDPage(); doc.addPage(page);
            try (PDPageContentStream content = new PDPageContentStream(doc, page)) {
                content.beginText(); content.setFont(new PDType1Font(Standard14Fonts.FontName.HELVETICA), 12);
                content.newLineAtOffset(30, 700);
                content.showText("Test Candidate with experience in Java Spring Boot MySQL Docker and REST API development.");
                content.endText();
            }
            doc.save(out); bytes = out.toByteArray();
        }
        assertEquals("Java", new CvExtractionModule(fake, "http://extract").extract(bytes).path("skills").get(0).asString());
    }
    @Test void scanLikePdfRequestsOcrInsteadOfCallingModel() throws Exception {
        byte[] bytes;
        try (PDDocument doc = new PDDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            doc.addPage(new PDPage()); doc.save(out); bytes = out.toByteArray();
        }
        var module = new CvExtractionModule(null, "http://unused");
        byte[] pdf = bytes;
        var error = assertThrows(recruit.demo.exception.ApiException.class, () -> module.extract(pdf));
        assertEquals(422, error.getStatus().value());
    }

    @Test void readableDocxReachesExtractionApiWithParagraphsAndTables() throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        AiJsonClient fake = new AiJsonClient(mapper) {
            @Override public JsonNode post(String url, Object body) {
                assertEquals("http://extract/api/v1/extract-cv?include=kg", url);
                String text = ((Map<?,?>) body).get("cv_text").toString();
                assertTrue(text.contains("Java Spring Boot"));
                assertTrue(text.contains("MySQL"));
                return mapper.readTree("{\"data\":{\"skills\":[\"Java\",\"MySQL\"]}}");
            }
        };
        byte[] bytes;
        try (XWPFDocument doc = new XWPFDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            doc.createParagraph().createRun().setText(
                    "Test Candidate with solid experience in Java Spring Boot and REST API development.");
            var table = doc.createTable(1, 1);
            table.getRow(0).getCell(0).setText("MySQL");
            doc.write(out);
            bytes = out.toByteArray();
        }
        var result = new CvExtractionModule(fake, "http://extract").extract(bytes, CvFileType.DOCX);
        assertEquals("Java", result.path("skills").get(0).asString());
    }

    @Test void emptyDocxReturns422WithoutCallingModel() throws Exception {
        byte[] bytes;
        try (XWPFDocument doc = new XWPFDocument(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            doc.createParagraph();
            doc.write(out);
            bytes = out.toByteArray();
        }
        var module = new CvExtractionModule(null, "http://unused");
        var error = assertThrows(recruit.demo.exception.ApiException.class,
                () -> module.extract(bytes, CvFileType.DOCX));
        assertEquals(422, error.getStatus().value());
    }

    @Test void invalidDocxBytesReturns400() {
        var module = new CvExtractionModule(null, "http://unused");
        var error = assertThrows(recruit.demo.exception.ApiException.class,
                () -> module.extract(new byte[]{1, 2, 3}, CvFileType.DOCX));
        assertEquals(400, error.getStatus().value());
    }
}
