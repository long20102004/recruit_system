"""B6. Tach trach nhiem cua JD thanh tung cau (+ co chung chung) (thiet ke 05 B6)."""

from __future__ import annotations

from cvmatch.shared.text_tools.normalize import normalize, to_raw
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import _split_text, n_words
from cvmatch.stage1_prepare_documents.jd.jd_record import JdRecord, PrepContext, Responsibility


def _lines(record: JdRecord, context: PrepContext) -> list[str]:
    """Dong trach nhiem cua JD. V-05 (prep.jd.split_min_words): dong dai (JD nhap mot doan van tren form) -> tach cau
    bang cung ham tach gach cua A7, de BERTScore co tung cau de so voi gach CV."""
    lines = [x for x in (record.raw_json.get("responsibilities") or []) if isinstance(x, str)]
    limit = context.settings.prep.jd.split_min_words
    if limit is None:
        return lines
    out: list[str] = []
    for line in lines:
        out.extend(_split_text(line, sentences=True) if n_words(line) > limit else [line])
    return out


def split_jd_responsibilities(record: JdRecord, context: PrepContext) -> JdRecord:
    title = (record.norm_json or {}).get("title") or ""
    out = []
    for line in _lines(record, context):
        text_raw = to_raw(line, keep_newlines=False)
        if n_words(text_raw) < context.settings.prep.bullet.min_words:
            continue
        text = normalize(text_raw)
        out.append(Responsibility(idx=len(out), text=text, text_raw=text_raw,
                                  context_text=f"{title}: {text}" if title else text,
                                  is_generic=context.patterns.is_generic_resp(text)))
    record.responsibilities = out
    return record
