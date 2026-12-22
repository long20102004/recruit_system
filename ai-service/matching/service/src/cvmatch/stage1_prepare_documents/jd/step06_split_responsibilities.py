"""Bước 6 của luồng JD: tách phần trách nhiệm thành từng câu, đánh dấu câu chung chung ("làm việc nhóm")."""

from __future__ import annotations

from cvmatch.shared.text_tools.normalize import normalize, to_raw
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import split_text, n_words
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext, Responsibility


def _lines(record: JdRecord, context: PrepContext) -> list[str]:
    """Các dòng trách nhiệm của JD.

    Dòng dài hơn `split_min_words` từ (HR gõ cả một đoạn văn vào ô trách nhiệm) -> tách thành từng câu bằng cùng hàm
    tách gạch đầu dòng của CV, để BERTScore có từng câu mà so với từng gạch của CV.
    """
    lines = [x for x in (record.raw_json.get("responsibilities") or []) if isinstance(x, str)]
    limit = context.settings.prep.jd.split_min_words
    if limit is None:
        return lines
    sentences: list[str] = []
    for line in lines:
        sentences.extend(split_text(line, sentences=True) if n_words(line) > limit else [line])
    return sentences


def split_jd_responsibilities(record: JdRecord, context: PrepContext) -> JdRecord:
    title = (record.norm_json or {}).get("title") or ""
    responsibilities = []
    for line in _lines(record, context):
        text_raw = to_raw(line, keep_newlines=False)
        if n_words(text_raw) < context.settings.prep.bullet.min_words:      # câu quá ngắn -> bỏ
            continue
        text = normalize(text_raw)
        responsibilities.append(Responsibility(idx=len(responsibilities), text=text, text_raw=text_raw,
                                               context_text=f"{title}: {text}" if title else text,
                                               is_generic=context.patterns.is_generic_resp(text)))
    record.responsibilities = responsibilities
    return record
