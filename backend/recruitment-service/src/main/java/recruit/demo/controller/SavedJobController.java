package recruit.demo.controller;

import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;
import recruit.demo.dto.BaseResponse;
import recruit.demo.dto.SavedJobDtos.SavedJobResponse;
import recruit.demo.service.SavedJobService;

import java.util.List;

@RestController
@RequestMapping("/api/saved-jobs")
@RequiredArgsConstructor
public class SavedJobController {

    private final SavedJobService savedJobService;

    @GetMapping
    @PreAuthorize("hasAnyAuthority('CAN_SAVED_JOBS:VIEW', 'CAN_HOME:VIEW')")
    public BaseResponse<List<SavedJobResponse>> listMine() {
        return BaseResponse.success(savedJobService.listMine());
    }

    @PostMapping("/{jobId}")
    @PreAuthorize("hasAuthority('CAN_SAVED_JOBS:EDIT')")
    public BaseResponse<SavedJobResponse> save(@PathVariable Integer jobId) {
        return BaseResponse.success(savedJobService.save(jobId));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasAuthority('CAN_SAVED_JOBS:DELETE')")
    public ResponseEntity<Void> unsave(@PathVariable Integer id) {
        savedJobService.unsave(id);
        return ResponseEntity.noContent().build();
    }
}
