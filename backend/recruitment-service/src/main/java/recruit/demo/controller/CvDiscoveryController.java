package recruit.demo.controller;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import recruit.demo.entity.CandidateProfile;
import recruit.demo.exception.ApiException;
import recruit.demo.repository.CandidateProfileRepository;
import recruit.demo.security.SecurityUtils;

@RestController
@RequestMapping("/api/cvs")
@RequiredArgsConstructor
public class CvDiscoveryController {
    private final CandidateProfileRepository candidates;

    public record Visibility(@NotNull Boolean open) {}

    @GetMapping("/visibility")
    @PreAuthorize("hasAuthority('CAN_CV:VIEW')")
    @Transactional(readOnly = true)
    public Visibility visibility() {
        return new Visibility(candidate().isOpenForJob());
    }

    @PutMapping("/visibility")
    @PreAuthorize("hasAuthority('CAN_CV:EDIT')")
    @Transactional
    public Visibility updateVisibility(@Valid @RequestBody Visibility input) {
        candidate().setOpenForJob(input.open());
        return input;
    }

    private CandidateProfile candidate() {
        return candidates.findByUserId(SecurityUtils.currentUser().getId())
            .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Candidate profile not found"));
    }
}
