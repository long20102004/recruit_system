package recruit.demo.client;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import recruit.demo.exception.ApiException;
import tools.jackson.databind.ObjectMapper;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class AiJsonClientTest {
    private HttpServer server;
    private final AtomicReference<String> seenToken = new AtomicReference<>("<unset>");
    private final AtomicInteger status = new AtomicInteger(200);

    @BeforeEach void start() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/extract", ex -> {
            seenToken.set(ex.getRequestHeaders().getFirst(AiJsonClient.TOKEN_HEADER));
            byte[] body = "{\"ok\":true}".getBytes(StandardCharsets.UTF_8);
            ex.sendResponseHeaders(status.get(), body.length);
            ex.getResponseBody().write(body);
            ex.close();
        });
        server.start();
    }

    @AfterEach void stop() { server.stop(0); }

    private String url() { return "http://127.0.0.1:" + server.getAddress().getPort() + "/extract"; }

    @Test void sendsServiceTokenWhenConfigured() {
        var client = new AiJsonClient(new ObjectMapper(), "svc-token");
        assertTrue(client.post(url(), Map.of("text", "cv")).get("ok").asBoolean());
        assertEquals("svc-token", seenToken.get());
    }

    @Test void omitsHeaderWhenTokenBlank() {
        new AiJsonClient(new ObjectMapper(), " ").post(url(), Map.of("text", "cv"));
        assertNull(seenToken.get());
    }

    @Test void mapsAiHttpErrors() {
        var client = new AiJsonClient(new ObjectMapper(), "");
        int[] responses = {503, 500, 413};
        int[] expected = {503, 502, 413};
        String[] messages = {"AI service busy", "AI service failed (HTTP 500)", "CV exceeds model context"};
        for (int i = 0; i < responses.length; i++) {
            status.set(responses[i]);
            var error = assertThrows(ApiException.class, () -> client.post(url(), Map.of()));
            assertEquals(expected[i], error.getStatus().value());
            assertEquals(messages[i], error.getMessage());
        }
    }
}
