package recruit.demo.service;

import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import recruit.demo.config.AppProperties;
import recruit.demo.dto.AiScoringDtos;
import recruit.demo.exception.ApiException;
import tools.jackson.databind.ObjectMapper;

import java.net.InetSocketAddress;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class AiScoringClientTokenTest {
    private HttpServer server;
    private final AtomicReference<String> seenToken = new AtomicReference<>("<unset>");

    @BeforeEach void start() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/v1/interview/evaluate", ex -> {
            seenToken.set(ex.getRequestHeaders().getFirst("X-Service-Token"));
            ex.sendResponseHeaders(500, -1);
            ex.close();
        });
        server.start();
    }

    @AfterEach void stop() { server.stop(0); }

    private void call(String token) {
        AppProperties props = new AppProperties();
        props.getAi().setBaseUrl("http://127.0.0.1:" + server.getAddress().getPort());
        props.getAi().setServiceToken(token);
        var criterion = new AiScoringDtos.CriterionIn("c1", "Ý chính", 1.0, List.of(), List.of(), List.of());
        var client = new AiScoringClient(props, new ObjectMapper());
        assertThrows(ApiException.class, () -> client.evaluate("answer", "question", "reference", List.of(criterion), "q1"));
    }

    @Test void sendsServiceTokenWhenConfigured() {
        call("svc-token");
        assertEquals("svc-token", seenToken.get());
    }

    @Test void omitsHeaderWhenTokenMissing() {
        call(null);
        assertNull(seenToken.get());
    }
}
