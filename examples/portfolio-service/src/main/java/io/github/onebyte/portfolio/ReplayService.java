package io.github.onebyte.portfolio;

import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReplayService {
    record Ranking(double a, double b, String first) {}
    record Stock(int remaining, List<String> steps) {}
    record Reading(String property, int value, String time) {}
    record Snapshot(Reading lastBatch, Map<String, Reading> latest) {}

    private static final Map<Character, Reading> D7 = Map.of(
        '1', new Reading("battery", 71, "10:00"),
        '2', new Reading("signal", 9, "10:01"),
        '3', new Reading("battery", 70, "10:02")
    );

    private final StockRepository stock;

    ReplayService(StockRepository stock) {
        this.stock = stock;
    }

    Ranking rank(int k) {
        double a = 0.5 / (k + 1) + 0.5 / (k + 10);
        double b = 0.5 / (k + 3) + 0.5 / (k + 4);
        return new Ranking(a, b, a > b ? "A" : "B");
    }

    @Transactional
    public Stock deduct(String order) {
        UUID run = UUID.randomUUID();
        stock.start(run);
        Set<String> seen = new HashSet<>();
        List<String> steps = new ArrayList<>();
        for (String key : order.split("")) {
            if (!seen.add(key)) {
                steps.add(key + ":skip");
                continue;
            }
            int status = stock.apply(run, key, key.equals("A") ? 10 : 9);
            steps.add(key + ":" + status);
        }
        return new Stock(stock.finish(run), steps);
    }

    Snapshot snapshot(String order) {
        Map<String, Reading> latest = new TreeMap<>();
        Reading last = null;
        for (char id : order.toCharArray()) {
            last = D7.get(id);
            latest.merge(last.property(), last, (a, b) -> a.time().compareTo(b.time()) > 0 ? a : b);
        }
        return new Snapshot(last, latest);
    }
}
