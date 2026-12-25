"""Bước 5 của luồng CV: tìm kỹ năng và gán mã kỹ năng theo knowledge base.

Độ tin `ev` theo nơi kỹ năng xuất hiện (nhiều nơi thì lấy cao nhất):
    mô tả công việc / dự án                         -> 1,0
    danh sách công nghệ của công việc / dự án       -> 0,8
    mục kỹ năng, giới thiệu bản thân, chứng chỉ     -> 0,6   (chỉ liệt kê, chưa thấy dùng)
Mỗi kỹ năng lưu: `source_field` (nơi cho độ tin cao nhất, xuất hiện đầu tiên), `evidence_snippet` (đoạn chữ làm bằng
chứng), `bullet_ref` (gạch đầu dòng chứa bằng chứng, nếu có), `last_used` (tháng kết thúc của việc gần nhất có kỹ năng).
Mục trong `skills` / `technologies` không khớp tên nào trong KB -> `unknown_skills` (kỹ năng lạ).
"""

from __future__ import annotations

import re

from cvmatch.shared.text_tools.normalize import normalize
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import SECTIONS, split_description
from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, CvRecord, SkillFound, UnknownSkill

_UNKNOWN_MAX_WORDS = 4
_UNKNOWN_MAX_CHARS = 40


def _looks_like_skill_name(text: str) -> bool:
    """Chuỗi ngắn (<= 4 từ, <= 40 ký tự) mới có thể là tên kỹ năng lạ; câu dài thì bỏ qua."""
    return 0 < len(text) <= _UNKNOWN_MAX_CHARS and len(re.findall(r"\w+", text)) <= _UNKNOWN_MAX_WORDS


class _Collector:
    """Gom kỹ năng tìm thấy: mỗi kỹ năng giữ bằng chứng có độ tin cao nhất."""

    def __init__(self) -> None:
        self.best: dict[str, SkillFound] = {}
        self.last_used: dict[str, str] = {}
        self.unknown: dict[str, UnknownSkill] = {}

    def add(self, skill_id: str, ev: float, source: str, snippet: str | None,
            ref: tuple[str, int, int] | None = None) -> None:
        current = self.best.get(skill_id)
        if current is None or ev > current.ev:  # bằng nhau -> giữ nơi xuất hiện trước
            self.best[skill_id] = SkillFound(skill_id=skill_id, ev=ev, source_field=source,
                                             evidence_snippet=snippet, bullet_ref=ref)

    def used(self, skill_id: str, end_ym: str | None) -> None:
        if end_ym and end_ym > self.last_used.get(skill_id, ""):
            self.last_used[skill_id] = end_ym

    def unknown_item(self, item_norm: str, example: str) -> None:
        if _looks_like_skill_name(item_norm) and item_norm not in self.unknown:
            self.unknown[item_norm] = UnknownSkill(text=item_norm, example=example)


def find_cv_skills(record: CvRecord, context: CvContext) -> CvRecord:
    ev = context.settings.prep.ev
    matcher = context.matcher
    cv = record.anon_json or {}
    cv_raw = record.anon_raw or {}
    collector = _Collector()
    min_words = context.settings.prep.bullet.min_words

    # 1) mô tả + danh sách công nghệ của kinh nghiệm / dự án
    for section, key in SECTIONS:
        items, items_raw = cv.get(key) or [], cv_raw.get(key) or []
        recency = {src: idx for idx, src in enumerate(record.item_order.get(section, []))}
        for src, item in enumerate(items):
            end_ym = item.get("end")
            for part in split_description(items_raw[src].get("description"), min_words):
                text = normalize(part.raw)
                ref = (section, recency[src], part.pos) if part.kept else None
                for skill_id in matcher.find_ids(text):
                    collector.add(skill_id, ev.in_description, f"{key}[{src}].{part.path}", text, ref)
                    collector.used(skill_id, end_ym)
            for position, tech in enumerate(item.get("technologies") or []):
                if not isinstance(tech, str):
                    continue
                matches = matcher.match_list_item(tech)
                if not matches:
                    collector.unknown_item(normalize(tech).strip(" ,;."), f"{key}[{src}].technologies: {tech}")
                for match in matches:
                    collector.add(match.skill_id, ev.in_technologies, f"{key}[{src}].technologies[{position}]",
                                  normalize(tech))
                    collector.used(match.skill_id, end_ym)

    # 2) chỉ liệt kê: mục kỹ năng, giới thiệu bản thân, chứng chỉ
    for position, skill_text in enumerate(cv.get("skills") or []):
        if not isinstance(skill_text, str):
            continue
        matches = matcher.match_list_item(skill_text)
        if not matches:
            collector.unknown_item(normalize(skill_text).strip(" ,;."), f"skills[{position}]: {skill_text}")
        for match in matches:
            collector.add(match.skill_id, ev.listed_only, f"skills[{position}]", normalize(skill_text))
    summary = cv.get("summary")
    if isinstance(summary, str):
        for skill_id in matcher.find_ids(summary):
            collector.add(skill_id, ev.listed_only, "summary", summary)
    for position, certificate in enumerate(cv.get("certificates") or []):
        if isinstance(certificate, str):
            text = certificate
        else:
            text = " ".join(str(v) for v in (certificate or {}).values() if isinstance(v, str))
        for skill_id in matcher.find_ids(normalize(text)):
            collector.add(skill_id, ev.listed_only, f"certificates[{position}]", normalize(text))

    found = []
    for skill_id, skill in collector.best.items():
        skill.last_used = collector.last_used.get(skill_id)
        found.append(skill)
    found.sort(key=lambda skill: (-skill.ev, skill.skill_id))
    record.skills_found = found
    record.unknown_skills = list(collector.unknown.values())
    return record
