package io.github.onebyte.portfolio;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.*;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import static java.net.http.HttpRequest.BodyPublishers.ofString;
import static java.net.http.HttpResponse.BodyHandlers.ofInputStream;
import static org.assertj.core.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Timeout(20)
class HttpContractTest {
    @LocalServerPort int port;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate db;
    @Autowired TransactionTemplate transaction;
    @Autowired StockRepository stock;
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    HttpRequest.Builder api(String path) {
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + port + "/api/" + path))
                .timeout(Duration.ofSeconds(5));
    }

    JsonNode post(String path, String body, int expected) throws Exception {
        var request = api(path).header("Content-Type", "application/json").POST(ofString(body)).build();
        var response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString());
        assertThat(response.statusCode()).as(response.body()).isEqualTo(expected);
        return json.readTree(response.body());
    }

    @Test
    void rankingChangesWithSmoothing() throws Exception {
        var low = post("rank", "{\"k\":1}", 200);
        var high = post("rank", "{\"k\":60}", 200);
        assertThat(low.get("first").asText()).isEqualTo("A");
        assertThat(high.get("first").asText()).isEqualTo("B");
        assertThat(high.get("a").asDouble()).isCloseTo(0.5 / 61 + 0.5 / 70, within(1e-12));
    }

    @ParameterizedTest
    @CsvSource({"AB,8,A:1,B:1", "BA,9,B:2,A:1", "AA,9,A:1,A:skip", "BB,10,B:2,B:skip"})
    void stockLedger(String order, int units, String first, String second) throws Exception {
        var response = post("stock", json.writeValueAsString(Map.of("order", order)), 200);
        assertThat(response.get("remaining").asInt()).isEqualTo(units);
        assertThat(response.get("steps")).isEqualTo(json.<JsonNode>valueToTree(List.of(first, second)));
        assertThat(db.queryForObject("select count(*) from ledger", Integer.class)).isZero();
    }

    @Test
    void parallelRunsDoNotShareStock() throws Exception {
        try (var pool = Executors.newFixedThreadPool(4)) {
            List<Future<JsonNode>> results = new ArrayList<>();
            for (int i = 0; i < 12; i++) {
                results.add(pool.submit(() -> post("stock", "{\"order\":\"AAB\"}", 200)));
            }
            for (var result : results) assertThat(result.get().get("remaining").asInt()).isEqualTo(8);
        }
    }

    @Test
    void transactionRollsBackBothTables() {
        UUID run = UUID.randomUUID();
        assertThatThrownBy(() -> transaction.executeWithoutResult(status -> {
            stock.start(run);
            stock.apply(run, "A", 10);
            assertThat(db.queryForObject("select units from stock where run_id=?", Integer.class, run)).isEqualTo(9);
            assertThat(db.queryForObject("select status from ledger where run_id=?", Integer.class, run)).isOne();
            throw new IllegalStateException("controlled failure");
        })).isInstanceOf(IllegalStateException.class).hasMessage("controlled failure");
        assertThat(db.queryForObject("select count(*) from stock where run_id=?", Integer.class, run)).isZero();
        assertThat(db.queryForObject("select count(*) from ledger where run_id=?", Integer.class, run)).isZero();
    }

    @Test
    void delayedBatteryDoesNotDisplaceANewerReading() throws Exception {
        var result = post("device", "{\"order\":\"321\"}", 200);
        assertThat(result.at("/lastBatch/value").asInt()).isEqualTo(71);
        assertThat(result.at("/latest/battery/value").asInt()).isEqualTo(70);
        assertThat(result.at("/latest/signal/value").asInt()).isEqualTo(9);
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', value = {
        "stock|{\"order\":\"Z\"}", "stock|{\"order\":\"AAAAAAAAA\"}", "device|{\"order\":\"111\"}",
        "rank|{\"k\":0}", "rank|{\"k\":101}", "rank|{\"k\":1.5}", "rank|{}", "device|{"
    })
    void invalidBodies(String path, String body) throws Exception {
        assertThat(post(path, body, 400).get("code").asText()).isEqualTo("invalid_input");
    }

    private BufferedReader open(UUID task) throws Exception {
        var response = CLIENT.send(api("stream/" + task).GET().build(), ofInputStream());
        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.headers().firstValue("content-type").orElse("")).startsWith("text/event-stream");
        var reader = new BufferedReader(new InputStreamReader(response.body()));
        assertThat(reader.readLine()).isEqualTo("event:ready");
        assertThat(reader.readLine()).isEqualTo("data:" + task);
        assertThat(reader.readLine()).isEmpty();
        return reader;
    }

    @Test
    void replacementStillReceivesProgressAfterOldStreamCloses() throws Exception {
        UUID task = UUID.randomUUID();
        try (var old = open(task); var replacement = open(task)) {
            assertThat(old.readLine()).isNull();
            String path = "notify/" + task;
            var receipt = post(path, "", 200);
            assertThat(replacement.readLine()).isEqualTo("event:progress");
            String data = replacement.readLine();
            assertThat(data).startsWith("data:");
            assertThat(json.readTree(data.substring(5))).isEqualTo(receipt);
            assertThat(receipt.get("task").asText()).isEqualTo(task.toString());
            assertThat(receipt.get("stage").asText()).isEqualTo("outline");
            assertThat(post(path, "", 409).get("code").asText()).isEqualTo("no_subscriber");
        }
    }
}
