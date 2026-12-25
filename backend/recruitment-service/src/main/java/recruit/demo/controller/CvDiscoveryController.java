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
import recruit.demo.repository.MatchCvLinkRepository;
import recruit.demo.service.WorkLocation;
import recruit.demo.security.SecurityUtils;

import java.util.List;

@RestController
@RequestMapping("/api/cvs")
@RequiredArgsConstructor
public class CvDiscoveryController {
    private final CandidateProfileRepository candidates;
    private final MatchCvLinkRepository cvLinks;

    public record Visibility(@NotNull Boolean open) {}
    public record WorkLocations(@NotNull List<@NotNull WorkLocation> locations) {}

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

    @GetMapping("/work-locations")
    @PreAuthorize("hasAuthority('CAN_CV:VIEW')")
    @Transactional(readOnly = true)
    public WorkLocations workLocations() {
        return new WorkLocations(WorkLocation.decode(candidate().getPreferredWorkLocations()));
    }

    @PutMapping("/work-locations")
    @PreAuthorize("hasAuthority('CAN_CV:EDIT')")
    @Transactional
    public WorkLocations updateWorkLocations(@Valid @RequestBody WorkLocations input) {
        CandidateProfile profile = candidate();
        String stored = WorkLocation.encode(input.locations());
        if (!java.util.Objects.equals(profile.getPreferredWorkLocations(), stored)) {
            profile.setPreferredWorkLocations(stored);
            cvLinks.findById(profile.getId()).ifPresent(link -> link.setSuggestionCvHash(null));
        }
        return new WorkLocations(WorkLocation.decode(stored));
    }

    private CandidateProfile candidate() {
        return candidates.findByUserId(SecurityUtils.currentUser().getId())
            .orElseThrow(() -> new ApiException(HttpStatus.NOT_FOUND, "Candidate profile not found"));
    }
}
