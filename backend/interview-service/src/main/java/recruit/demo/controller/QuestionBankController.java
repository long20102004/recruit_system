package recruit.demo.controller;

import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import recruit.demo.dto.PageResponse;
import recruit.demo.dto.Paging;
import recruit.demo.dto.QuestionBankDtos.*;
import recruit.demo.service.QuestionBankService;
import recruit.demo.service.QuestionImportService;
import recruit.demo.dto.QuestionImportDtos.ImportResult;

import java.util.List;

@RestController
@RequestMapping("/api/interviews/admin/questions")
@RequiredArgsConstructor
public class QuestionBankController {
    private final QuestionBankService bank;
    private final QuestionImportService importer;

    @GetMapping("/import/template")
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:EDIT')")
    public ResponseEntity<byte[]> template() {
        return ResponseEntity.ok().header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=question-template.xlsx")
                .contentType(MediaType.parseMediaType("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"))
                .body(importer.template());
    }

    @PostMapping(value = "/import", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:EDIT')")
    public ImportResult importQuestions(@RequestParam("file") MultipartFile file,
            @RequestParam(defaultValue = "true") boolean dryRun,
            @RequestParam(defaultValue = "false") boolean approve) {
        return importer.importQuestions(file, dryRun, approve);
    }

    @GetMapping
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:VIEW')")
    public PageResponse<Question> list(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) String topic,
            @RequestParam(required = false) String level,
            @RequestParam(required = false) String review,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "10") int size) {
        return bank.list(q, topic, level, review, Paging.of(page, size));
    }

    @GetMapping("/topics")
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:VIEW')")
    public List<String> topics() {
        return bank.topics();
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:EDIT')")
    public Question create(@Valid @RequestBody Input input) {
        return bank.save(null, input);
    }

    @PutMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:EDIT')")
    public Question update(@PathVariable Integer id, @Valid @RequestBody Input input) {
        return bank.save(id, input);
    }

    @PatchMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:EDIT')")
    public Question changeState(@PathVariable Integer id, @RequestBody State state) {
        return bank.changeState(id, state);
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('SYS_QUESTIONS:DELETE')")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void archive(@PathVariable Integer id) {
        bank.archive(id);
    }
}
