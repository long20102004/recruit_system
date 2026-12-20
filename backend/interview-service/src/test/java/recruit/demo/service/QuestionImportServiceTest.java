package recruit.demo.service;

import jakarta.validation.Validation;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import recruit.demo.dto.QuestionBankDtos.Input;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.InterviewQuestionRepository;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.util.List;
import java.util.function.Consumer;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class QuestionImportServiceTest {
    private final InterviewQuestionRepository questions = mock(InterviewQuestionRepository.class);
    private final QuestionBankService bank = mock(QuestionBankService.class);
    private final QuestionImportService service = new QuestionImportService(questions, bank,
            Validation.buildDefaultValidatorFactory().getValidator());

    private MockMultipartFile file(byte[] bytes) { return new MockMultipartFile("file", "test.xlsx", "application/octet-stream", bytes); }
    private MockMultipartFile modified(Consumer<XSSFWorkbook> edit) throws Exception {
        try (var workbook = new XSSFWorkbook(new ByteArrayInputStream(service.template())); var out = new ByteArrayOutputStream()) {
            edit.accept(workbook);
            workbook.write(out);
            return file(out.toByteArray());
        }
    }

    @Test void templateDryRunAndApproval() {
        var file = file(service.template());
        var preview = service.importQuestions(file, true, false);
        assertEquals(1, preview.total());
        assertEquals(0, preview.imported());
        assertTrue(preview.errors().isEmpty(), preview.errors().toString());
        verifyNoInteractions(bank);
        var result = service.importQuestions(file, false, true);
        assertEquals(1, result.imported());
        verify(bank).save(isNull(), any(Input.class), eq(true));
    }

    @Test void pendingByDefault() {
        assertEquals(1, service.importQuestions(file(service.template()), false, false).imported());
        verify(bank).save(isNull(), any(Input.class), eq(false));
    }

    @Test void errorsAreCollectedAndNothingSaved() throws Exception {
        var input = modified(w -> {
            w.getSheet("CauHoi").getRow(1).getCell(3).setCellValue("Sai");
            w.getSheet("CauHoi").getRow(1).getCell(4).setCellFormula("1+1");
            w.getSheet("TieuChi").getRow(2).getCell(2).setCellValue("abc");
        });
        var result = service.importQuestions(input, false, false);
        assertEquals(0, result.imported());
        assertTrue(result.errors().stream().anyMatch(e -> e.sheet().equals("CauHoi") && e.row() == 2 && e.column().equals("Loại") && e.message().contains("công thức")));
        assertTrue(result.errors().stream().anyMatch(e -> e.sheet().equals("TieuChi") && e.row() == 3 && e.column().equals("Trọng số")));
        assertTrue(result.errors().stream().anyMatch(e -> e.column().equals("Cấp độ")));
        verifyNoInteractions(bank);
    }

    @Test void badHeaderStopsRowValidation() throws Exception {
        var input = modified(w -> w.getSheet("CauHoi").getRow(0).getCell(1).setCellValue("Sai"));
        var result = service.importQuestions(input, false, false);
        assertEquals(1, result.errors().size());
        assertEquals(1, result.errors().get(0).row());
        assertEquals("Câu hỏi", result.errors().get(0).column());
        verifyNoInteractions(bank, questions);
    }

    @Test void duplicateNormalizedAgainstBank() {
        when(questions.findUnarchivedQuestionTexts()).thenReturn(List.of("  DEPENDENCY   INJECTION LÀ GÌ?  "));
        var result = service.importQuestions(file(service.template()), false, false);
        assertTrue(result.errors().stream().anyMatch(e -> e.row() == 2 && e.column().equals("Câu hỏi")));
        verifyNoInteractions(bank);
    }

    @Test void badFileAndOversizeAreRejected() {
        assertThrows(ApiException.class, () -> service.importQuestions(file(new byte[0]), false, false));
        assertThrows(ApiException.class, () -> service.importQuestions(file(new byte[]{1, 2, 3}), false, false));
        assertThrows(ApiException.class, () -> service.importQuestions(file(new byte[2 * 1024 * 1024 + 1]), false, false));
        verifyNoInteractions(bank);
    }

    @Test void duplicateInFileAndTooManyCriteria() throws Exception {
        var input = modified(w -> {
            var sheet = w.getSheet("CauHoi");
            var row = sheet.createRow(2);
            String[] values = {"CH02", "  dependency  injection là gì? ", "Java", "Junior", "Kiến thức", "Đáp án"};
            for (int i = 0; i < values.length; i++) row.createCell(i).setCellValue(values[i]);
            var criteria = w.getSheet("TieuChi");
            for (int i = 3; i <= 21; i++) {
                var criterion = criteria.createRow(i);
                criterion.createCell(0).setCellValue("CH01");
                criterion.createCell(1).setCellValue("Tiêu chí " + i);
                criterion.createCell(2).setCellValue(1);
            }
        });
        var result = service.importQuestions(input, false, false);
        assertTrue(result.errors().stream().anyMatch(e -> e.row() == 3 && e.column().equals("Câu hỏi")));
        assertTrue(result.errors().stream().anyMatch(e -> e.row() == 2 && e.column().equals("Mã câu")));
        verifyNoInteractions(bank);
    }

    @Test void missingSheetStopsValidation() throws Exception {
        var input = modified(w -> w.removeSheetAt(w.getSheetIndex("TieuChi")));
        var result = service.importQuestions(input, false, false);
        assertEquals(1, result.errors().size());
        assertEquals("TieuChi", result.errors().get(0).sheet());
        verifyNoInteractions(bank, questions);
    }

    @Test void moreThanFiveHundredQuestionsIsRejected() throws Exception {
        var input = modified(w -> {
            var sheet = w.getSheet("CauHoi");
            for (int i = 2; i <= 501; i++) {
                var row = sheet.createRow(i);
                row.createCell(0).setCellValue("CH" + i);
                row.createCell(1).setCellValue("Câu " + i);
            }
        });
        var result = service.importQuestions(input, false, false);
        assertEquals(501, result.total());
        assertEquals(0, result.imported());
        assertTrue(result.errors().stream().anyMatch(e -> e.row() == 502 && e.message().contains("500")));
        assertEquals(200, result.errors().size());
        verifyNoInteractions(bank);
    }
}
