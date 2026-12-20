package recruit.demo.dto;

import java.util.List;

public final class QuestionImportDtos {
    private QuestionImportDtos() {}

    public record RowError(String sheet, Integer row, String column, String message) {}
    public record ImportResult(int total, int imported, List<RowError> errors) {}
}
