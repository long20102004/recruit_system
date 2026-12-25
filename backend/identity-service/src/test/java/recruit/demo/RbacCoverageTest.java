package recruit.demo;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** specs/012 FR-003: quét mã nguồn mọi service, mọi API phải khai báo ô màn hình:hành động còn trong các migration. */
class RbacCoverageTest {

    /** Công khai hoặc chỉ cần đăng nhập, service tự giới hạn vào dữ liệu của người gọi. */
    private static final List<String> OPEN_PREFIXES = List.of(
            "/api/auth", "/api/account", "/api/notifications", "/api/companies", "/health");
    private static final Set<String> OPEN = Set.of("GET /api/jobs", "GET /api/jobs/filters", "GET /api/jobs/{id:\\d+}", "GET /api/jobs/{id}",
            "GET /api/invitations/token/{token}");
    private static final Set<String> LOGIN_ONLY = Set.of("GET /api/jobs/{id}/similar",
            "GET /api/recruiter/companies", "POST /api/company/leave", "GET /api/invitations/mine",
            "POST /api/invitations/{id}/accept", "POST /api/invitations/{id}/decline");

    private static final Pattern BASE = Pattern.compile("@RequestMapping\\(\"([^\"]*)\"");
    private static final Pattern ENDPOINT = Pattern.compile(
            "@(Get|Post|Put|Patch|Delete)Mapping(?:\\(([^\\n]*?)\\))?[ \\t]*\\r?\\n(\\s*@PreAuthorize\\(\"([^\\n]*)\"\\))?");
    private static final Pattern CELL = Pattern.compile("'([A-Z_]+:[A-Z]+)'");

    @Test
    void everyEndpointDeclaresKnownScreenAction() throws IOException {
        Set<String> seeded = seededCells();
        assertEquals(59, seeded.size());
        List<String> problems = new ArrayList<>();
        int guarded = 0;
        for (Path file : sources("Controller.java")) {
            if (file.getFileName().toString().startsWith("Internal")) continue;
            String src = Files.readString(file);
            Matcher b = BASE.matcher(src);
            String base = b.find() ? b.group(1) : "";
            Matcher m = ENDPOINT.matcher(src);
            while (m.find()) {
                String args = m.group(2) == null ? "" : m.group(2);
                Matcher p = Pattern.compile("^(?:value\\s*=\\s*|path\\s*=\\s*)?\"([^\"]*)\"").matcher(args);
                String api = m.group(1).toUpperCase() + " " + base + (p.find() ? p.group(1) : "");
                String expr = m.group(4);
                if (expr == null) {
                    if (!OPEN.contains(api) && OPEN_PREFIXES.stream().noneMatch(api.split(" ")[1]::startsWith))
                        problems.add(api + ": thiếu @PreAuthorize");
                    continue;
                }
                guarded++;
                if (expr.equals("isAuthenticated()")) {
                    if (!LOGIN_ONLY.contains(api)) problems.add(api + ": chỉ kiểm tra đăng nhập");
                    continue;
                }
                Matcher c = CELL.matcher(expr);
                boolean any = false;
                while (c.find()) {
                    any = true;
                    if (!seeded.contains(c.group(1))) problems.add(api + ": ô không có trong seed " + c.group(1));
                }
                if (!any || !expr.startsWith("has")) problems.add(api + ": biểu thức lạ " + expr);
            }
        }
        assertTrue(problems.isEmpty(), String.join("\n", problems));
        assertTrue(guarded >= 125, "chỉ quét được " + guarded + " API");
    }

    /** ADMIN nay là chủ công ty: kiểm tra theo ROLE_* sẽ trao nhầm quyền nếu ROLE_* được phát lại. */
    @Test
    void noRoleBasedChecksRemain() throws IOException {
        List<String> bad = new ArrayList<>();
        for (Path file : sources(".java")) {
            String src = Files.readString(file);
            if (src.contains("hasRole(") || src.contains("hasAnyRole(") || src.contains("\"ROLE_")) bad.add(file.toString());
        }
        assertEquals(List.of(), bad);
    }

    /** Ô khu SYSTEM không bao giờ đi một mình với ô khu khác ở API ghi của quản trị nền tảng. */
    @Test
    void adminPathsOnlyAcceptSystemCells() throws IOException {
        List<String> bad = new ArrayList<>();
        for (Path file : sources("Controller.java")) {
            String src = Files.readString(file);
            Matcher b = BASE.matcher(src);
            if (!b.find() || !(b.group(1).startsWith("/api/admin") || b.group(1).contains("/admin/"))) continue;
            Matcher c = CELL.matcher(src);
            while (c.find()) if (!c.group(1).startsWith("SYS_")) bad.add(file.getFileName() + " " + c.group(1));
        }
        assertEquals(List.of(), bad);
    }

    /** Ô được thêm trong migration, trừ ô của những màn hình bị migration khác xoá. */
    private static Set<String> seededCells() throws IOException {
        Set<String> out = new HashSet<>();
        Set<String> removedScreens = new HashSet<>();
        Pattern removed = Pattern.compile("DELETE FROM screens WHERE code = '([A-Z_]+)'", Pattern.CASE_INSENSITIVE);
        Pattern block = Pattern.compile("INSERT\\s+(?:IGNORE\\s+)?INTO\\s+screen_actions\\b([^;]*);", Pattern.CASE_INSENSITIVE);
        Pattern cell = Pattern.compile("SELECT '([A-Z_]+)' AS c, '([A-Z]+)' AS a");
        try (Stream<Path> migrations = Files.list(Path.of("src/main/resources/db/migration"))) {
            for (Path file : migrations.filter(p -> p.getFileName().toString().matches("V\\d+__.*\\.sql")).toList()) {
                String sql = Files.readString(file);
                Matcher rm = removed.matcher(sql);
                while (rm.find()) removedScreens.add(rm.group(1));
                Matcher bm = block.matcher(sql);
                while (bm.find()) {
                    Matcher m = cell.matcher(bm.group(1));
                    while (m.find()) out.add(m.group(1) + ":" + m.group(2));
                }
            }
        }
        out.removeIf(c -> removedScreens.contains(c.substring(0, c.indexOf(':'))));
        return out;
    }

    private static List<Path> sources(String suffix) throws IOException {
        List<Path> out = new ArrayList<>();
        try (Stream<Path> modules = Files.list(Path.of(".."))) {
            for (Path module : modules.filter(p -> Files.isDirectory(p.resolve("src/main/java"))).toList()) {
                try (Stream<Path> files = Files.walk(module.resolve("src/main/java"))) {
                    files.filter(p -> p.toString().endsWith(suffix)).forEach(out::add);
                }
            }
        }
        return out;
    }
}
