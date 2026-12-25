package recruit.demo.service;

import com.fasterxml.jackson.annotation.JsonCreator;
import recruit.demo.entity.Job;

import java.text.Normalizer;
import java.util.*;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/** Chỉ dùng địa điểm của tin và lựa chọn tài khoản, không đọc địa chỉ trong CV. */
public enum WorkLocation {
    HCM("TP. Hồ Chí Minh"),
    HN("Hà Nội"),
    DN("Đà Nẵng"),
    HP("Hải Phòng"),
    CT("Cần Thơ"),
    HUE("Huế"),
    QN("Quảng Ninh"),
    DNA("Đồng Nai"),
    AG("An Giang"),
    BN("Bắc Ninh"),
    CM("Cà Mau"),
    CB("Cao Bằng"),
    DLK("Đắk Lắk"),
    DB("Điện Biên"),
    DT("Đồng Tháp"),
    GL("Gia Lai"),
    HT("Hà Tĩnh"),
    HY("Hưng Yên"),
    KH("Khánh Hòa"),
    LC("Lai Châu"),
    LS("Lạng Sơn"),
    LCA("Lào Cai"),
    LD("Lâm Đồng"),
    NA("Nghệ An"),
    NB("Ninh Bình"),
    PT("Phú Thọ"),
    QNG("Quảng Ngãi"),
    QT("Quảng Trị"),
    SL("Sơn La"),
    TNI("Tây Ninh"),
    TNG("Thái Nguyên"),
    TH("Thanh Hóa"),
    TQ("Tuyên Quang"),
    VL("Vĩnh Long"),
    BH("Biên Hòa"),
    NT("Nha Trang"),
    DLA("Đà Lạt"),
    VT("Vũng Tàu"),
    VINH("Vinh"),
    BMT("Buôn Ma Thuột"),
    HL("Hạ Long"),
    QNH("Quy Nhơn"),
    TDM("Thủ Dầu Một"),
    PQ("Phú Quốc"),
    PL("Pleiku"),
    PTH("Phan Thiết"),
    HA("Hội An"),
    BG("Bắc Giang"),
    BK("Bắc Kạn"),
    BL("Bắc Liêu"),
    BLO("Bảo Lộc"),
    BR("Bà Rịa"),
    BTR("Bến Tre"),
    BD("Bình Dương"),
    BDA("Bình Định"),
    BP("Bình Phước"),
    BT("Bình Thuận"),
    CP("Cẩm Phả"),
    CR("Cam Ranh"),
    CL("Cao Lãnh"),
    CD("Châu Đốc"),
    DA("Dĩ An"),
    DBP("Điện Biên Phủ"),
    DH("Đông Hà"),
    DHO("Đồng Hới"),
    DX("Đồng Xoài"),
    GN("Gia Nghĩa"),
    HG("Hà Giang"),
    HNA("Hà Nam"),
    HTI("Hà Tiên"),
    HD("Hải Dương"),
    HBI("Hòa Bình"),
    HLU("Hoa Lư"),
    KG("Kiên Giang"),
    KT("Kon Tum"),
    LK("Long Khánh"),
    LX("Long Xuyên"),
    LA("Long An"),
    MC("Móng Cái"),
    MT("Mỹ Tho"),
    ND("Nam Định"),
    NTH("Ninh Thuận"),
    PR("Phan Rang – Tháp Chàm"),
    PH("Phủ Lý"),
    PY("Phú Yên"),
    QB("Quảng Bình"),
    QNA("Quảng Nam"),
    RG("Rạch Giá"),
    SD("Sa Đéc"),
    SS("Sầm Sơn"),
    ST("Sóc Trăng"),
    TA("Tân An"),
    TK("Tam Kỳ"),
    TB("Thái Bình"),
    TDU("Thủ Đức"),
    TAN("Thuận An"),
    TG("Tiền Giang"),
    TV("Trà Vinh"),
    TU("Từ Sơn"),
    THO("Tuy Hòa"),
    UB("Uông Bí"),
    VTR("Việt Trì"),
    VP("Vĩnh Phúc"),
    VY("Vĩnh Yên"),
    YB("Yên Bái"),
    DNO("Đắk Nông"),
    BRV("Bà Rịa – Vũng Tàu"),
    HGI("Hậu Giang"),
    VTH("Vị Thanh"),
    NBY("Ngã Bảy"),
    TDI("Tam Điệp"),
    BC("Bến Cát"),
    TUY("Tân Uyên"),
    PM("Phú Mỹ"),
    PN("Phổ Yên"),
    SC("Sông Công"),
    TL("Thủy Nguyên"),
    DTR("Đông Triều"),
    CS("Chí Linh"),
    HB("Hồng Ngự"),
    GCO("Gò Công"),
    CLY("Cai Lậy"),
    PS("Phúc Yên"),
    REMOTE("Remote");

    private final String label;

    WorkLocation(String label) {
        this.label = label;
    }

    public record Option(String code, String label) {}

    public static final List<Option> OPTIONS = Arrays.stream(values())
            .map(location -> new Option(location.name(), location.label)).toList();

    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern SEPARATORS = Pattern.compile("[^a-z0-9]+");
    private static final Pattern PREFIX = Pattern.compile("^(?:thanh pho|tp|tinh) +");
    private static final Map<String, WorkLocation> BY_NAME = buildIndex();

    private static Map<String, WorkLocation> buildIndex() {
        Map<String, WorkLocation> index = new HashMap<>();
        for (WorkLocation place : values()) index.put(key(place.label), place);
        for (String alias : List.of("HCM", "TPHCM", "Sài Gòn", "HCMC", "Hồ Chí Minh City"))
            index.put(key(alias), HCM);
        index.put("hn", HN);
        index.put("thuathienhue", HUE);
        index.put("phanrang", PR);
        index.put("buonmethuot", BMT);
        index.put("tuxa", REMOTE);
        index.put("remotetoanquoc", REMOTE);
        return Map.copyOf(index);
    }

    private static String key(String value) {
        String lower = value.toLowerCase(Locale.ROOT).replace('đ', 'd');
        String unaccented = MARKS.matcher(Normalizer.normalize(lower, Normalizer.Form.NFD)).replaceAll("");
        String words = SEPARATORS.matcher(unaccented).replaceAll(" ").trim();
        return PREFIX.matcher(words).replaceFirst("").replace(" ", "");
    }

    // JSON chỉ nhận tên mã, tránh việc số 0 bị hiểu là phần tử đầu của enum.
    @JsonCreator
    public static WorkLocation fromCode(String code) {
        return valueOf(code);
    }

    public static String encode(List<WorkLocation> locations) {
        return locations.isEmpty() ? null : locations.stream().distinct().sorted()
                .map(Enum::name).collect(Collectors.joining(","));
    }

    public static List<WorkLocation> decode(String stored) {
        if (stored == null || stored.isBlank()) return List.of();
        return Arrays.stream(stored.split(",")).map(WorkLocation::valueOf).toList();
    }

    private static WorkLocation identify(String value) {
        if (value == null || value.isBlank()) return null;
        // Tên ghép như Bà Rịa – Vũng Tàu phải được tra nguyên cụm trước.
        WorkLocation exact = BY_NAME.get(key(value));
        if (exact != null) return exact;
        // Địa chỉ cũ thường theo thứ tự đường, thành phố, tỉnh. Tránh nhầm Vinh với Vĩnh Long.
        for (String part : value.split("[,;]|\\s+[-–—]\\s+")) {
            WorkLocation match = BY_NAME.get(key(part));
            if (match != null) return match;
        }
        return null;
    }

    public static String deriveCity(String address) {
        if (address == null || address.isBlank()) return null;
        WorkLocation location = identify(address);
        return location == null ? address.trim() : location.label;
    }

    public static WorkLocation of(String city, String address, String employmentType) {
        if ("remote".equalsIgnoreCase(employmentType) || "từ xa".equalsIgnoreCase(employmentType)) return REMOTE;
        return identify(city == null || city.isBlank() ? address : city);
    }

    public static WorkLocation of(Job job) {
        return of(job.getCity(), job.getWorkLocation(), job.getEmploymentType());
    }

    public static boolean accepts(String stored, Job job) {
        List<WorkLocation> selected = decode(stored);
        if (selected.isEmpty()) return true;
        WorkLocation location = of(job);
        return location != null && selected.contains(location);
    }
}
