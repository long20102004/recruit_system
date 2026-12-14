"""Map the winning Recall alignment to words in the original JD and CV."""

from cvmatch.rerank.bertscore.align import word_spans
from cvmatch.rerank.bertscore.prepare import Prepared, prepare


def prepare_text(raw, bertscore, matcher=None):
    return prepare(raw, matcher, canonicalize_aliases=bertscore.canonicalize_aliases,
                   mask_numbers=bertscore.mask_numbers)


def _groups(prepared: Prepared, words):
    """Join neighboring selected words in the raw text."""
    groups: list[list[int]] = []
    for start, end in words:
        start, end = prepared.to_raw_span(start, end)
        if groups and (start <= groups[-1][1] or prepared.raw[groups[-1][1]:start].isspace()):
            groups[-1][1] = max(end, groups[-1][1])
        else:
            groups.append([start, end])
    return groups


def highlight_alignment(jd: Prepared, cv: Prepared, jd_offsets, cv_offsets, align, *,
                        cv_token_min=0.6, jd_uncovered_max=0.5) -> tuple[list[list[int]], list[str]]:
    """Use half-open character offsets and the best subword match for each JD word."""
    if len(align) != len(jd_offsets):
        raise ValueError("alignment length differs from JD token count")
    linked = [cv_offsets[i] for i, sim in align if 0 <= i < len(cv_offsets) and sim >= cv_token_min]
    highlights = _groups(cv, ((s, e) for s, e in word_spans(cv.text)
                              if any(a < e and s < b and b > a for a, b in linked)))
    uncovered = []
    for start, end in word_spans(jd.text):
        sims = [sim for (a, b), (_, sim) in zip(jd_offsets, align) if a < end and start < b and b > a]
        if sims and max(sims) < jd_uncovered_max:
            uncovered.append((start, end))
    return highlights, list(dict.fromkeys(jd.raw[a:b] for a, b in _groups(jd, uncovered)))
