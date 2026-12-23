package io.github.onebyte.portfolio;

import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

class ReplayTest {
    @Test
    void duplicateNeverReachesTheSecondWrite() {
        var store = Mockito.mock(StockRepository.class);
        when(store.apply(any(), eq("A"), eq(10))).thenReturn(1);
        when(store.finish(any())).thenReturn(9);
        var result = new ReplayService(store).deduct("AA");
        assertThat(result.steps()).isEqualTo(List.of("A:1", "A:skip"));
        verify(store).apply(any(UUID.class), eq("A"), eq(10));
    }

    @Test
    void eventTimeWinsForEachPropertyInAllOrders() {
        var service = new ReplayService(mock(StockRepository.class));
        int stale = 0;
        for (String order : List.of("123", "132", "213", "231", "312", "321")) {
            var snapshot = service.snapshot(order);
            assertThat(snapshot.latest().get("battery").value()).isEqualTo(70);
            assertThat(snapshot.latest().get("signal").time()).isEqualTo("10:01");
            if (!snapshot.lastBatch().time().equals("10:02")) stale++;
        }
        assertThat(stale).isEqualTo(4);
    }
}
