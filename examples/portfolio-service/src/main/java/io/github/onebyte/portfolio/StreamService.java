package io.github.onebyte.portfolio;

import java.io.IOException;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@Service
class StreamService {
    record Receipt(UUID task, String stage) {}
    static class NoSubscriber extends RuntimeException {}

    private final ConcurrentHashMap<UUID, SseEmitter> active = new ConcurrentHashMap<>();

    SseEmitter connect(UUID task) throws IOException {
        var next = new SseEmitter(30_000L);
        Runnable cleanup = () -> active.remove(task, next);
        next.onCompletion(cleanup);
        next.onTimeout(cleanup);
        next.onError(error -> cleanup.run());
        next.send(SseEmitter.event().name("ready").data(task.toString()));
        SseEmitter old = active.put(task, next);
        if (old != null) {
            old.complete(); // Its late callback must not evict the replacement.
        }
        return next;
    }

    Receipt publish(UUID task) throws IOException {
        SseEmitter current = active.remove(task);
        if (current == null) throw new NoSubscriber();
        var receipt = new Receipt(task, "outline");
        try {
            current.send(SseEmitter.event().name("progress").data(receipt));
            current.complete();
            return receipt;
        } catch (IllegalStateException closed) {
            throw new NoSubscriber();
        }
    }
}
