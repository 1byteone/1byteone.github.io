package io.github.onebyte.portfolio;

import java.io.IOException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
class ApiErrors {
    record Failure(String code) {}

    @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class,
                       MethodArgumentTypeMismatchException.class})
    ResponseEntity<Failure> invalid() {
        return ResponseEntity.badRequest().body(new Failure("invalid_input"));
    }

    @ExceptionHandler(StreamService.NoSubscriber.class)
    ResponseEntity<Failure> absent() {
        return ResponseEntity.status(409).body(new Failure("no_subscriber"));
    }

    @ExceptionHandler(IOException.class)
    ResponseEntity<Failure> disconnected() {
        return ResponseEntity.status(503).body(new Failure("stream_closed"));
    }
}
