package recruit.demo.service.impl;

import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.util.Locale;

/** Chuỗi lương hiển thị. DB lưu lương theo đơn vị đồng; từ 1 triệu trở lên hiển thị theo triệu. */
final class SalaryFormatter {

    private static final BigDecimal MILLION = BigDecimal.valueOf(1_000_000);

    private SalaryFormatter() {
    }

    static String format(BigDecimal min, BigDecimal max, String currency) {
        if (min == null && max == null) {
            return "Thỏa thuận";
        }
        String unit = currency != null ? currency : "VND";
        boolean inMillions = "VND".equalsIgnoreCase(unit)
                && (min == null || min.signum() == 0 || min.compareTo(MILLION) >= 0)
                && (max == null || max.compareTo(MILLION) >= 0)
                && !(max == null && min.signum() == 0);
        String suffix = (inMillions ? " triệu " : " ") + unit;
        if (min != null && max != null) {
            return number(min, inMillions) + " – " + number(max, inMillions) + suffix;
        }
        return min != null ? "Từ " + number(min, inMillions) + suffix : "Đến " + number(max, inMillions) + suffix;
    }

    private static String number(BigDecimal value, boolean inMillions) {
        // Kiểu Việt Nam: dấu chấm phân cách hàng nghìn, dấu phẩy thập phân.
        DecimalFormatSymbols symbols = new DecimalFormatSymbols(Locale.US);
        symbols.setGroupingSeparator('.');
        symbols.setDecimalSeparator(',');
        return inMillions
                ? new DecimalFormat("#,##0.######", symbols).format(value.movePointLeft(6))
                : new DecimalFormat("#,##0", symbols).format(value);
    }
}
