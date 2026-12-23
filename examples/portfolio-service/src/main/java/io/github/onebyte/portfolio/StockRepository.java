package io.github.onebyte.portfolio;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class StockRepository {
    private final JdbcTemplate jdbc;

    StockRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void start(UUID run) {
        jdbc.update("insert into stock(run_id, units) values (?, 10)", run);
    }

    int apply(UUID run, String key, int before) {
        jdbc.update("insert into ledger(run_id, delivery) values (?, ?)", run, key);
        int rows = jdbc.update("update stock set units = units - 1 where run_id = ? and units = ?", run, before);
        int status = rows == 1 ? 1 : 2;
        jdbc.update("update ledger set status = ? where run_id = ? and delivery = ?", status, run, key);
        return status;
    }

    int finish(UUID run) {
        int units = jdbc.queryForObject("select units from stock where run_id = ?", Integer.class, run);
        // Each HTTP request owns one synthetic SKU. Cascade its ledger before commit.
        jdbc.update("delete from stock where run_id = ?", run);
        return units;
    }
}
