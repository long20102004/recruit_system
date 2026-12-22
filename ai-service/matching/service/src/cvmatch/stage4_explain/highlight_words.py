"""Map the winning Recall alignment to words in the original JD and CV."""

from cvmatch.shared.bertscore.align_words import word_spans
from cvmatch.shared.bertscore.prepare_text import PreparedText, prepare_for_bertscore


# Tu chuc nang: khop ngu nghia voi tu bat ky ("và" ~ "and") nen to mau / bao thieu chung chi gay nhieu.
_FUNCTION_WORDS = frozenset("""
a an the and or of to in on at for with by from as into via its it is are was were be been this that these those
using use used our their his her my your we i also both each per than then
và hoặc hay của cho với bằng các những một là được có trong trên tại từ để theo khi về như này đó cùng sẽ đã đang
""".split())


def _content(text: str, start: int, end: int) -> bool:
    return text[start:end].lower() not in _FUNCTION_WORDS


def prepare_text(raw, bertscore, matcher=None):
    return prepare_for_bertscore(raw, matcher, canonicalize_aliases=bertscore.canonicalize_aliases,
                   mask_numbers=bertscore.mask_numbers)


def _groups(prepared: PreparedText, words):
    """Join neighboring selected words in the raw text."""
    groups: list[list[int]] = []
    for start, end in words:
        start, end = prepared.to_raw_span(start, end)
        if groups and (start <= groups[-1][1] or prepared.raw[groups[-1][1]:start].isspace()):
            groups[-1][1] = max(end, groups[-1][1])
        else:
            groups.append([start, end])
    return groups


def highlight_alignment(jd: PreparedText, cv: PreparedText, jd_offsets, cv_offsets, align, *,
                        cv_token_min=0.6, jd_uncovered_max=0.5) -> tuple[list[list[int]], list[str]]:
    """Use half-open character offsets and the best subword match for each JD word."""
    if len(align) != len(jd_offsets):
        raise ValueError("alignment length differs from JD token count")
    linked = [cv_offsets[i] for i, sim in align if 0 <= i < len(cv_offsets) and sim >= cv_token_min]
    highlights = _groups(cv, ((s, e) for s, e in word_spans(cv.text)
                              if _content(cv.text, s, e) and any(a < e and s < b and b > a for a, b in linked)))
    uncovered = []
    for start, end in word_spans(jd.text):
        sims = [sim for (a, b), (_, sim) in zip(jd_offsets, align) if a < end and start < b and b > a]
        if sims and max(sims) < jd_uncovered_max and _content(jd.text, start, end):
            uncovered.append((start, end))
    return highlights, list(dict.fromkeys(jd.raw[a:b] for a, b in _groups(jd, uncovered)))
