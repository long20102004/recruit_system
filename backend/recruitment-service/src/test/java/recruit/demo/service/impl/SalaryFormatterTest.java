package recruit.demo.service.impl;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SalaryFormatterTest {

    private static String vnd(String min, String max) {
        return SalaryFormatter.format(min == null ? null : new BigDecimal(min),
                max == null ? null : new BigDecimal(max), "VND");
    }

    @Test
    void showsMillions() {
        assertEquals("50 – 70 triệu VND", vnd("50000000.00", "70000000.00"));
        assertEquals("12,5 – 1.000 triệu VND", vnd("12500000", "1000000000"));
        assertEquals("0 – 5 triệu VND", vnd("0", "5000000"));
        assertEquals("Từ 10 triệu VND", vnd("10000000", null));
        assertEquals("Đến 20 triệu VND", vnd(null, "20000000"));
    }

    @Test
    void keepsPlainAmountForSmallValuesAndOtherCurrencies() {
        assertEquals("500.000 – 2.000.000 VND", vnd("500000", "2000000"));
        assertEquals("1.000 – 2.000 USD",
                SalaryFormatter.format(new BigDecimal("1000"), new BigDecimal("2000"), "USD"));
        assertEquals("Thỏa thuận", vnd(null, null));
    }
}
