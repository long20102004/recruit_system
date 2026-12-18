package recruit.demo.service;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class SseHubTest {
    @Test
    @SuppressWarnings("unchecked")
    void closeLockedNotifiesAndClosesOnlyTargetStreamsEvenIfOneFails() throws IOException {
        SseHub hub = new SseHub();
        var emitters = (ConcurrentHashMap<Integer, CopyOnWriteArrayList<SseEmitter>>)
                ReflectionTestUtils.getField(hub, "emitters");
        SseEmitter broken = mock(SseEmitter.class);
        SseEmitter first = mock(SseEmitter.class);
        SseEmitter second = mock(SseEmitter.class);
        SseEmitter other = mock(SseEmitter.class);
        emitters.put(7, new CopyOnWriteArrayList<>(java.util.List.of(broken, first, second)));
        emitters.put(8, new CopyOnWriteArrayList<>(java.util.List.of(other)));
        doThrow(new IOException()).when(broken).send(any(SseEmitter.SseEventBuilder.class));

        hub.closeLocked(7);
        assertDoesNotThrow(() -> hub.closeLocked(7));

        var captor = ArgumentCaptor.forClass(SseEmitter.SseEventBuilder.class);
        verify(first).send(captor.capture());
        var data = captor.getValue().build().stream().map(item -> item.getData()).toList();
        assertTrue(data.stream().anyMatch(item -> item instanceof String s && s.contains("event:account-locked")));
        assertTrue(data.contains(Map.of("message", "Tài khoản của bạn đã bị khoá. Vui lòng liên hệ quản trị viên.")));
        verify(second).send(any(SseEmitter.SseEventBuilder.class));
        verify(broken).complete();
        verify(first).complete();
        verify(second).complete();
        verifyNoInteractions(other);
        assertFalse(emitters.containsKey(7));
        assertTrue(emitters.containsKey(8));
    }
}
