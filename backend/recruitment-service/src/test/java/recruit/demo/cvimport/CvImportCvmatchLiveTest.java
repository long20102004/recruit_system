package recruit.demo.cvimport;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import recruit.demo.client.CvMatchApi;
import recruit.demo.client.HttpCvMatchClient;
import recruit.demo.service.cvmatch.CvMatchPayloads;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.ObjectMapper;

import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.ThreadLocalRandom;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

/** Live contract only: use a dedicated cvmatch test database. */
class CvImportCvmatchLiveTest {
    private CvMatchApi api;
    private final Set<String> cvs = new LinkedHashSet<>();
    private String jdId;
    private final String run = UUID.randomUUID().toString();
    private final Set<Integer> itemIds = new HashSet<>();

    @BeforeEach
    void setup() {
        String url = System.getenv("CVMATCH_IT_URL");
        assumeTrue(url != null && !url.isBlank(), "dat CVMATCH_IT_URL de chay live test");
        api = new HttpCvMatchClient(new ObjectMapper(), url, Objects.toString(System.getenv("CVMATCH_IT_TOKEN"), ""), 120000);
        assertEquals(200, api.health().status());
    }

    @AfterEach
    void cleanup() {
        if (api == null) return;
        List<String> errors = new ArrayList<>();
        for (String id : cvs) {
            try {
                var response = api.deleteCv(id);
                if (!response.ok() && response.status() != 404) errors.add("delete CV " + id + ": " + response.status());
            } catch (RuntimeException e) { errors.add("delete CV " + id + ": " + e.getClass().getSimpleName()); }
        }
        if (jdId != null) {
            try {
                var response = api.patchJdStatus(jdId, "closed");
                if (!response.ok()) errors.add("close JD " + jdId + ": " + response.status());
            } catch (RuntimeException e) { errors.add("close JD " + jdId + ": " + e.getClass().getSimpleName()); }
        }
        assertTrue(errors.isEmpty(), String.join("; ", errors));
    }

    @Test
    void ac3ImportedEmailDoesNotReplaceCandidate() {
        String email = "cand-" + run + "@x.test";
        Map<String, Object> profile = profile(email);
        String candidate = postCv(CvMatchPayloads.cvPayload(profile, Map.of(), email, null));
        createJd();
        double before = score(match(List.of(candidate)), candidate);
        String imported = postImport(profile);
        assertNotEquals(candidate, imported);
        double after = score(match(List.of(candidate)), candidate);
        assertEquals(before, after);
        System.out.printf("AC3: score before=%.6f after=%.6f%n", before, after);
    }

    @Test
    void ac4IdenticalImportsRemainIndependentAfterDeletion() {
        Map<String, Object> profile = profile("same-" + run + "@x.test");
        String first = postImport(profile);
        String second = postImport(profile);
        assertNotEquals(first, second);
        createJd();
        score(match(List.of(second)), second);
        assertTrue(api.deleteCv(first).ok());
        score(match(List.of(second)), second);
    }

    @Test
    void ac7ExcludedImportsDoNotAppearInPool() {
        Map<String, Object> profile = profile("pool-" + run + "@x.test");
        List<String> imported = List.of(postImport(profile), postImport(profile));
        createJd();
        for (String id : imported) score(match(List.of(id)), id);
        var response = api.matchJd(jdId, Map.of("N", 50, "exclude_cv_ids", imported));
        assertEquals(200, response.status(), response.detail());
        JsonNode items = response.body().path("items");
        assertTrue(items.isArray());
        for (JsonNode item : items) assertFalse(imported.contains(item.path("cv_id").asString()));
        System.out.printf("AC7: excluded=%d pool_results=%d%n", imported.size(), items.size());
    }

    @Test
    void chunkingDoesNotChangePairScore() {
        Map<String, Object> profile = profile("chunk-" + run + "@x.test");
        List<String> ids = new ArrayList<>();
        for (int i = 0; i < 5; i++) ids.add(postImport(profile));
        assertEquals(5, new HashSet<>(ids).size());
        createJd();
        double alone = score(match(List.of(ids.get(0))), ids.get(0));
        JsonNode together = match(ids);
        for (String id : ids) score(together, id);
        double grouped = score(together, ids.get(0));
        assertEquals(alone, grouped);
        System.out.printf("Chunks: single=%.6f group=%.6f group_size=%d%n", alone, grouped, ids.size());
    }

    private Map<String, Object> profile(String email) {
        return Map.of("personal_info", Map.of("full_name", "Gia Lap", "email", email, "phone", "0900000000"),
                "objective", "Backend developer Java", "skills", List.of("Java", "Spring Boot", "PostgreSQL"),
                "experience", List.of(Map.of("company", "Cong ty A", "job_title", "Backend Developer",
                        "start_date", "03/2022", "description", List.of("Thiet ke REST API bang Spring Boot"))),
                "education", List.of(), "personal_projects", List.of(), "certificates", List.of(),
                "honours", List.of(), "languages", List.of());
    }

    private String postImport(Map<String, Object> profile) {
        int id;
        do { id = ThreadLocalRandom.current().nextInt(Integer.MIN_VALUE, 0); } while (!itemIds.add(id));
        CvImportItem item = CvImportItem.builder().id(id).profileJson(profile).phone("0900000000").build();
        return postCv(CvImportMatchWorker.payload(item));
    }

    private String postCv(Map<String, Object> payload) {
        var response = api.postCv(payload);
        if (response.body() != null) {
            String id = response.body().path("cv_id").asString("");
            if (!id.isBlank() && "ok".equals(response.body().path("status").asString())) cvs.add(id);
        }
        assertEquals(200, response.status(), response.detail());
        assertEquals("ok", response.body().path("status").asString(), "CV phai duoc tao moi");
        String id = response.body().path("cv_id").asString("");
        assertFalse(id.isBlank());
        return id;
    }

    private void createJd() {
        var jd = new LinkedHashMap<>(CvMatchPayloads.jdPayload(1, "Java Backend Developer", null, "Ha Noi", "Full-time",
                BigDecimal.ONE, null, "Phat trien API bang Spring Boot", "Thanh thao Java", null,
                List.of(new CvMatchPayloads.JobSkillItem("Java", true), new CvMatchPayloads.JobSkillItem("Spring Boot", true))));
        jdId = "it-cv-import-" + run;
        jd.put("jd_id", jdId);
        jd.put("status", "open");
        var response = api.postJd(jd);
        assertEquals(200, response.status(), response.detail());
    }

    private JsonNode match(List<String> ids) {
        var response = api.matchJd(jdId, Map.of("N", ids.size(), "include_cv_ids", ids));
        assertEquals(200, response.status(), response.detail());
        assertTrue(response.body().path("items").isArray());
        return response.body().path("items");
    }

    private double score(JsonNode items, String id) {
        for (JsonNode item : items) {
            if (id.equals(item.path("cv_id").asString())) {
                assertTrue(item.path("score").isNumber(), "score phai la so");
                return item.path("score").asDouble();
            }
        }
        fail("Khong tim thay CV " + id + " trong ket qua");
        return 0;
    }
}
