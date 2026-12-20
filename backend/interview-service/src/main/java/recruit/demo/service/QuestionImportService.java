package recruit.demo.service;

import jakarta.validation.Validator;
import lombok.RequiredArgsConstructor;
import org.apache.poi.ss.usermodel.*;
import org.apache.poi.ss.util.CellRangeAddressList;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.multipart.MultipartFile;
import recruit.demo.dto.QuestionBankDtos.Criterion;
import recruit.demo.dto.QuestionBankDtos.Input;
import recruit.demo.dto.QuestionImportDtos.ImportResult;
import recruit.demo.dto.QuestionImportDtos.RowError;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.InterviewQuestionRepository;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.*;

@Service
@RequiredArgsConstructor
public class QuestionImportService {
    private static final String[] QUESTION_HEADERS = {"Mã câu", "Câu hỏi", "Chủ đề", "Cấp độ", "Loại", "Đáp án mẫu"};
    private static final String[] CRITERION_HEADERS = {"Mã câu", "Tên tiêu chí", "Trọng số", "Ý cần có", "Từ khoá", "Hiểu sai thường gặp"};
    private static final int MAX_ERRORS = 200;
    private static final String[] GUIDE = {
            "Sheet CauHoi: mỗi dòng một câu hỏi. Sheet TieuChi: mỗi dòng một tiêu chí chấm, nối với câu hỏi bằng Mã câu.",
            "Mã câu: tự đặt, không trùng trong file (ví dụ CH01). Chỉ dùng để nối hai sheet, không lưu vào hệ thống.",
            "Chủ đề: nên dùng đúng tên kỹ năng trong tin tuyển dụng (Java, Spring Boot...) để câu hỏi được chọn đúng tin.",
            "Cấp độ: Intern, Junior, Middle, Senior. Loại: Kiến thức, Áp dụng, Tình huống.",
            "Trọng số: số nguyên từ 1 đến 100. Tổng trọng số các tiêu chí của một câu phải bằng 100, tối đa 20 tiêu chí.",
            "Ý cần có và Hiểu sai thường gặp: mỗi ý một dòng trong cùng ô (Alt+Enter). Từ khoá: cách nhau bằng dấu phẩy.",
            "Không dùng công thức. Tối đa 500 câu, file tối đa 2 MB. Xoá câu ví dụ CH01 trước khi nhập.",
    };
    private final InterviewQuestionRepository questions;
    private final QuestionBankService bank;
    private final Validator validator;

    public byte[] template() {
        try (var workbook = new XSSFWorkbook(); var out = new ByteArrayOutputStream()) {
            var guide = workbook.createSheet("HuongDan");
            for (int i = 0; i < GUIDE.length; i++) row(guide, i, GUIDE[i]);
            guide.setColumnWidth(0, 110 * 256);
            var questionSheet = workbook.createSheet("CauHoi");
            row(questionSheet, 0, QUESTION_HEADERS);
            row(questionSheet, 1, "CH01", "Dependency Injection là gì?", "Java", "Junior", "Kiến thức", "Cung cấp phụ thuộc từ bên ngoài.");
            var criteria = workbook.createSheet("TieuChi");
            row(criteria, 0, CRITERION_HEADERS);
            row(criteria, 1, "CH01", "Khái niệm", "50", "Giải thích phụ thuộc", "dependency", "");
            row(criteria, 2, "CH01", "Lợi ích", "50", "Giảm phụ thuộc", "loosely coupled", "");
            widths(questionSheet, 10, 60, 18, 12, 14, 60);
            widths(criteria, 10, 36, 12, 50, 32, 50);
            dropdown(questionSheet, 3, new String[]{"Intern", "Junior", "Middle", "Senior"});
            dropdown(questionSheet, 4, new String[]{"Kiến thức", "Áp dụng", "Tình huống"});
            workbook.write(out);
            return out.toByteArray();
        } catch (IOException e) {
            throw new IllegalStateException("Không tạo được file mẫu", e);
        }
    }

    @Transactional
    public ImportResult importQuestions(MultipartFile file, boolean dryRun, boolean approve) {
        if (file.getSize() > 2 * 1024 * 1024) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "File Excel không được vượt quá 2 MB");
        }
        XSSFWorkbook workbook;
        try (var stream = file.getInputStream()) {
            workbook = new XSSFWorkbook(stream);
        } catch (IOException | RuntimeException e) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "File Excel không đọc được");
        }
        try (workbook) {
            return process(workbook, dryRun, approve);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "File Excel không đọc được");
        }
    }

    private ImportResult process(Workbook workbook, boolean dryRun, boolean approve) {
        var errors = new ArrayList<RowError>();
        var formatter = new DataFormatter();
        if (!header(workbook, "CauHoi", QUESTION_HEADERS, formatter, errors)
                || !header(workbook, "TieuChi", CRITERION_HEADERS, formatter, errors)) {
            return new ImportResult(0, 0, errors);
        }
        var entries = new LinkedHashMap<String, Entry>();
        var allEntries = new ArrayList<Entry>();
        var texts = new HashSet<String>();
        var bankTexts = new HashSet<String>();
        for (String text : questions.findUnarchivedQuestionTexts()) if (text != null) bankTexts.add(normalize(text));
        int total = 0;
        var sheet = workbook.getSheet("CauHoi");
        for (Row r : sheet) {
            if (r.getRowNum() == 0 || blank(r, formatter)) continue;
            total++;
            var values = values(r, QUESTION_HEADERS, formatter, errors);
            int line = r.getRowNum() + 1;
            if (total > 500) {
                if (total == 501) error(errors, "CauHoi", line, "Mã câu", "Tối đa 500 câu hỏi");
                continue;
            }
            String code = values[0].trim();
            if (code.isEmpty()) error(errors, "CauHoi", line, "Mã câu", "Mã câu không được để trống");
            else if (entries.containsKey(code)) error(errors, "CauHoi", line, "Mã câu", "Mã câu bị trùng");
            if (!values[1].isBlank()) {
                String text = normalize(values[1]);
                if (bankTexts.contains(text)) error(errors, "CauHoi", line, "Câu hỏi", "Câu hỏi đã có trong ngân hàng");
                else if (!texts.add(text)) error(errors, "CauHoi", line, "Câu hỏi", "Câu hỏi bị trùng trong file");
            }
            var entry = new Entry(line, values);
            allEntries.add(entry);
            if (!code.isEmpty()) entries.putIfAbsent(code, entry);
        }
        sheet = workbook.getSheet("TieuChi");
        for (Row r : sheet) {
            if (r.getRowNum() == 0 || blank(r, formatter)) continue;
            var values = values(r, CRITERION_HEADERS, formatter, errors);
            int line = r.getRowNum() + 1;
            var entry = entries.get(values[0].trim());
            if (values[0].isBlank() || entry == null) {
                error(errors, "TieuChi", line, "Mã câu", "Mã câu không tồn tại trong sheet CauHoi");
                continue;
            }
            int weight;
            try { weight = Integer.parseInt(values[2].trim()); }
            catch (NumberFormatException e) {
                weight = 0;
                error(errors, "TieuChi", line, "Trọng số", "Trọng số phải là số nguyên");
            }
            var criterion = new Criterion(values[1], weight, values[3], values[4], values[5]);
            validateCriterion(criterion, line, errors);
            entry.criteria.add(criterion);
        }
        var inputs = new ArrayList<Input>();
        for (var entry : allEntries) {
            var v = entry.values;
            var input = new Input(v[1], v[2], v[3], v[4], v[5], entry.criteria);
            validateInput(input, entry.line, errors);
            if (!QuestionBankService.LEVELS.contains(v[3])) error(errors, "CauHoi", entry.line, "Cấp độ", "Cấp độ không hợp lệ");
            if (!QuestionBankService.TYPES.contains(v[4])) error(errors, "CauHoi", entry.line, "Loại", "Loại không hợp lệ");
            if (!entry.criteria.isEmpty() && entry.criteria.stream().mapToInt(Criterion::weight).sum() != 100)
                error(errors, "CauHoi", entry.line, "Mã câu", "Tổng trọng số tiêu chí phải bằng 100");
            inputs.add(input);
        }
        if (!dryRun && errors.isEmpty()) for (var input : inputs) bank.save(null, input, approve);
        return new ImportResult(total, !dryRun && errors.isEmpty() ? inputs.size() : 0, errors);
    }

    private void validateInput(Input input, int line, List<RowError> errors) {
        String[] properties = {"questionText", "topic", "level", "type", "referenceAnswer", "rubric"};
        String[] columns = {"Câu hỏi", "Chủ đề", "Cấp độ", "Loại", "Đáp án mẫu", "Mã câu"};
        for (int i = 0; i < properties.length; i++) {
            for (var violation : validator.validateProperty(input, properties[i]))
                error(errors, "CauHoi", line, columns[i], message(columns[i], violation.getConstraintDescriptor().getAnnotation().annotationType().getSimpleName()));
        }
    }

    private void validateCriterion(Criterion criterion, int line, List<RowError> errors) {
        String[] properties = {"name", "weight", "points", "keywords", "misconceptions"};
        for (int i = 0; i < properties.length; i++) {
            for (var violation : validator.validateProperty(criterion, properties[i]))
                error(errors, "TieuChi", line, CRITERION_HEADERS[i + 1], message(CRITERION_HEADERS[i + 1], violation.getConstraintDescriptor().getAnnotation().annotationType().getSimpleName()));
        }
    }

    private String message(String column, String constraint) {
        return switch (constraint) {
            case "NotBlank", "NotEmpty", "NotNull" -> column + " không được để trống";
            case "Size" -> column + " vượt giới hạn cho phép";
            default -> column + " không hợp lệ";
        };
    }

    private boolean header(Workbook workbook, String name, String[] expected, DataFormatter formatter, List<RowError> errors) {
        var sheet = workbook.getSheet(name);
        if (sheet == null) { error(errors, name, 1, "", "Thiếu sheet " + name); return false; }
        var row = sheet.getRow(0);
        for (int i = 0; i < expected.length; i++) {
            var cell = row == null ? null : row.getCell(i);
            if (cell == null || cell.getCellType() == CellType.FORMULA || !expected[i].equals(formatter.formatCellValue(cell))) {
                error(errors, name, 1, expected[i], "Tiêu đề cột không hợp lệ");
                return false;
            }
        }
        if (row.getLastCellNum() > expected.length) {
            for (int i = expected.length; i < row.getLastCellNum(); i++) {
                var cell = row.getCell(i);
                if (cell != null && (cell.getCellType() == CellType.FORMULA || !formatter.formatCellValue(cell).isBlank())) {
                    error(errors, name, 1, "", "Tiêu đề cột không hợp lệ"); return false;
                }
            }
        }
        return true;
    }

    private String[] values(Row row, String[] headers, DataFormatter formatter, List<RowError> errors) {
        String[] result = new String[headers.length];
        for (int i = 0; i < headers.length; i++) {
            var cell = row.getCell(i);
            if (cell != null && cell.getCellType() == CellType.FORMULA) {
                error(errors, row.getSheet().getSheetName(), row.getRowNum() + 1, headers[i], "Không chấp nhận công thức");
                result[i] = "";
            } else result[i] = cell == null ? "" : formatter.formatCellValue(cell).trim();
        }
        for (int i = headers.length; i < row.getLastCellNum(); i++) {
            var cell = row.getCell(i);
            if (cell != null && cell.getCellType() == CellType.FORMULA)
                error(errors, row.getSheet().getSheetName(), row.getRowNum() + 1,
                        org.apache.poi.ss.util.CellReference.convertNumToColString(i), "Không chấp nhận công thức");
        }
        return result;
    }

    private boolean blank(Row row, DataFormatter formatter) {
        for (Cell cell : row) if (cell.getCellType() == CellType.FORMULA || !formatter.formatCellValue(cell).isBlank()) return false;
        return true;
    }
    private static String normalize(String value) { return value.strip().replaceAll("(?U)\\s+", " ").toLowerCase(Locale.ROOT); }
    private static void error(List<RowError> errors, String sheet, int row, String column, String message) {
        if (errors.size() < MAX_ERRORS) errors.add(new RowError(sheet, row, column, message));
    }
    private static void row(Sheet sheet, int index, String... values) {
        var row = sheet.createRow(index);
        for (int i = 0; i < values.length; i++) row.createCell(i).setCellValue(values[i]);
    }
    private static void widths(Sheet sheet, int... characters) {
        for (int i = 0; i < characters.length; i++) sheet.setColumnWidth(i, characters[i] * 256);
        sheet.createFreezePane(0, 1);
    }
    private static void dropdown(Sheet sheet, int column, String[] values) {
        var helper = sheet.getDataValidationHelper();
        var validation = helper.createValidation(helper.createExplicitListConstraint(values), new CellRangeAddressList(1, 500, column, column));
        validation.setShowErrorBox(true);
        sheet.addValidationData(validation);
    }
    private static class Entry {
        final int line;
        final String[] values;
        final List<Criterion> criteria = new ArrayList<>();
        Entry(int line, String[] values) { this.line = line; this.values = values; }
    }
}
