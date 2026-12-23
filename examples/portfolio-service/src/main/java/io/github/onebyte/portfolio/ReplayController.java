package io.github.onebyte.portfolio;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

@RestController
@RequestMapping("/api")
class ReplayController {
    record Rank(@NotNull @Min(1) @Max(100) Integer k) {}
    record Delivery(@NotNull @Pattern(regexp = "[AB]{1,8}") String order) {}
    record Device(@NotNull @Pattern(regexp = "123|132|213|231|312|321") String order) {}

    private final ReplayService replay;
    private final StreamService streams;

    ReplayController(ReplayService replay, StreamService streams) {
        this.replay = replay;
        this.streams = streams;
    }

    @PostMapping("/rank")
    ReplayService.Ranking rank(@Valid @RequestBody Rank request) {
        return replay.rank(request.k());
    }

    @PostMapping("/stock")
    ReplayService.Stock stock(@Valid @RequestBody Delivery request) {
        return replay.deduct(request.order());
    }

    @PostMapping("/device")
    ReplayService.Snapshot device(@Valid @RequestBody Device request) {
        return replay.snapshot(request.order());
    }

    @GetMapping(value = "/stream/{task}", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    SseEmitter connect(@PathVariable UUID task) throws IOException {
        return streams.connect(task);
    }

    @PostMapping("/notify/{task}")
    StreamService.Receipt publish(@PathVariable UUID task) throws IOException {
        return streams.publish(task);
    }
}
