"""Bước 7 của luồng JD: tách JD thành danh sách TIÊU CHÍ để bước chấm điểm so với CV. Không đụng database hay model.

Đọc lần lượt:
    1. chức danh        -> một tiêu chí `title_level` (kèm nhóm nghề JD tuyển, xem step07_role_groups.py)
    2. danh sách kỹ năng recruiter nhập -> các tiêu chí `skill_group` (xem step07_skill_options.py)
    3. từng dòng trách nhiệm -> mỗi câu một tiêu chí `responsibility` (câu dài có thể tách thành nhiều câu)
    4. từng dòng yêu cầu / ưu tiên:
         - có số liệu (số năm, bằng cấp, ngoại ngữ, chứng chỉ, lĩnh vực) -> tiêu chí có cấu trúc
           (xem step07_structured_requirements.py)
         - mô tả việc đã làm ("Có kinh nghiệm xây dựng...") -> `responsibility`
         - liệt kê kỹ năng -> `skill_group`
         - còn lại -> `responsibility`
    5. số năm tối thiểu gửi riêng -> `experience_relevant`; ngoại ngữ gửi riêng -> `language`

Mỗi tiêu chí có mã ổn định theo loại và thứ tự: T (chức danh), R01, R02 (trách nhiệm), S01 (nhóm kỹ năng), XT (tổng
số năm), XS01 (số năm kỹ năng)... Mã phải ổn định vì nhãn dữ liệu train / đánh giá tham chiếu theo mã.

Kèm theo: `skill_requirements` (kỹ năng theo nhóm, cho nhánh tìm theo kỹ năng) và `query_text_v2` (văn bản để tính
vector JD).
"""

from __future__ import annotations

import re
from collections import Counter

from cvmatch.shared.text_tools.education_and_languages import language_requirements
from cvmatch.shared.text_tools.normalize import normalize, to_raw
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import n_words, split_sentences, strip_marker
from cvmatch.stage1_prepare_documents.jd.jd_input_schema import JdSkillIn, as_list
from cvmatch.stage1_prepare_documents.jd.jd_record import JdCriterion, JdRecord, JdSkillRequirement, PrepContext
from cvmatch.stage1_prepare_documents.jd.step01_check_and_normalize import skill_name
from cvmatch.stage1_prepare_documents.jd.step07_role_groups import target_groups
from cvmatch.stage1_prepare_documents.jd.step07_skill_options import skill_options
from cvmatch.stage1_prepare_documents.jd.step07_structured_requirements import structured_criteria
from cvmatch.stage1_prepare_documents.jd.step07_text_patterns import (
    ACTIVITY, ACTIVITY_LEAD, CLAUSE_SEPARATOR, CRITERION_ID_PREFIX, FOLLOW_UP, GERUND, NO_TENURE, PREFERRED,
    PREFERRED_HEADER, PREFERRED_PREFIX, REQUIRED_HEADER, SKILL_INTRO, SKILL_SEPARATOR, SKILL_SUFFIX, SKIP_HEADER,
    fold, noise_patterns,
)


def _clean_lines(record: JdRecord, source: str, context: PrepContext):
    """Các dòng dùng được của một phần JD -> (vị trí dòng, chữ gốc, bắt buộc hay không).

    Bỏ: dòng tiêu đề, cả phần sau tiêu đề "Phúc lợi" / "Giới thiệu công ty", câu quảng cáo, câu chung chung.
    Dòng dưới tiêu đề "Ưu tiên" hoặc có chữ "ưu tiên / lợi thế" -> không bắt buộc.
    """
    required = source != "preferred"
    skip = False
    noise = noise_patterns(context.settings.pattern_path("jd_noise"))
    for index, entry in enumerate(record.raw_json.get(source) or []):
        for line in to_raw(entry).splitlines():
            raw = strip_marker(line)
            folded = fold(raw).strip(" :")
            if SKIP_HEADER.fullmatch(folded):          # tiêu đề phần không phải yêu cầu -> bỏ cả phần phía sau
                skip = True
                continue
            if SKIP_HEADER.fullmatch(folded.partition(":")[0].strip()):   # "Phúc lợi: lương tháng 13" -> bỏ dòng
                continue
            preferred_header = bool(PREFERRED_HEADER.fullmatch(folded))
            if REQUIRED_HEADER.fullmatch(folded) or preferred_header:
                skip = False
                required = source != "preferred" and not preferred_header
                continue
            generic = context.patterns.generic_resp.search(fold(raw))
            # Đoạn văn dài (sẽ tách câu sau): lọc câu quảng cáo theo từng câu, không bỏ cả đoạn chỉ vì một câu
            limit = context.settings.prep.jd.split_min_words
            paragraph = source == "responsibilities" and limit is not None and n_words(raw) > limit
            if not raw or skip or (raw in noise and not paragraph) or (generic and generic == folded.rstrip(".!")):
                continue
            yield index, raw, required and not PREFERRED.search(folded)


def _split_into_tasks(raw: str, context: PrepContext) -> list[str]:
    """Tách một câu trách nhiệm có nhiều việc thành nhiều câu, mỗi câu bắt đầu bằng một động từ.

    "Xây dựng REST API, viết unit test và tối ưu truy vấn" -> ["Xây dựng REST API", "viết unit test",
    "tối ưu truy vấn"]. Chỉ tách khi mỗi phần có ít nhất 3 từ và bắt đầu bằng động từ.
    """
    action = context.helpers.lex.action

    def starts_with_verb(text: str) -> bool:
        head = ACTIVITY_LEAD.sub("", PREFERRED_PREFIX.sub("", fold(text)))
        if re.match(r"^QA\b", text):
            return False
        if FOLLOW_UP.match(head):
            return True
        return 0 in action._mc.first_positions(head).values()     # có động từ đứng ngay ở vị trí 0

    if not starts_with_verb(raw):
        return [raw]
    parts = []
    end = len(raw)
    # đi từ dấu ngăn cuối về đầu, cắt phần bên phải nếu đủ điều kiện
    for separator in reversed(list(CLAUSE_SEPARATOR.finditer(raw))):
        left = raw[:separator.start()].strip()
        right = raw[separator.end():end].strip()
        if n_words(left) >= 3 and n_words(right) >= 3 and starts_with_verb(right):
            parts.append(right)
            end = separator.start()
    return [raw[:end].strip(), *reversed(parts)]


def build_jd_criteria(record: JdRecord, context: PrepContext) -> JdRecord:
    """Điền `criteria`, `skill_requirements`, `target_groups` và `query_text_v2` cho phiếu JD."""
    counts = Counter()              # số tiêu chí đã có theo loại (để đánh mã R01, R02...)
    seen = set()                    # chống tiêu chí trùng
    skill_seen = set()              # kỹ năng đã có trong một nhóm nào đó
    criteria = []
    postings = []
    lexicons = context.helpers.lex

    def add(kind: str, raw: str, required: bool, fields: dict, concepts=None):
        """Thêm một tiêu chí (bỏ qua nếu trùng hệt một tiêu chí cùng loại đã có, trừ trách nhiệm)."""
        if kind != "responsibility":
            key_fields = {k: v for k, v in fields.items() if k not in ("text", "source")}
            key = (kind, repr(key_fields))
            if key in seen:
                return
            seen.add(key)
        counts[kind] += 1
        group_no = counts[kind] if kind == "skill_group" else None
        criterion_id = CRITERION_ID_PREFIX[kind]
        if kind not in ("title_level", "experience_total"):        # hai loại này chỉ có một, không cần số
            criterion_id += f"{counts[kind]:02d}"
        criteria.append(JdCriterion(
            jd_id=record.jd_id, version=record.version, criterion_id=criterion_id, type=kind, required=required,
            text_raw=raw, group_no=group_no, fields=fields,
            object_concepts=context.matcher.find_ids(normalize(raw)) if concepts is None else concepts,
        ))
        if group_no is not None:
            postings.extend(JdSkillRequirement(concept_id=o["concept_id"], group_no=group_no, required=required)
                            for o in fields["options"] if "concept_id" in o)

    def skills(raw: str, required: bool, source: str, *, seen=None):
        """Thêm các nhóm kỹ năng của dòng. Trả về True nếu dòng là "dòng kỹ năng" (chỉ liệt kê kỹ năng).

        `seen` khác None: chạy thử (không thêm tiêu chí), chỉ cập nhật `seen`, để biết dòng có phải dòng kỹ năng không.
        """
        start = len(criteria)
        terms, added = [], False
        for text, options in skill_options(raw, context, explicit=source == "skills"):
            terms.append(text)
            pool = skill_seen if seen is None else seen
            new_options = [o for o in options if next(iter(o.items())) not in pool]
            if new_options:
                pool.update(next(iter(o.items())) for o in new_options)
                added = True
                if seen is None:
                    concepts = list(dict.fromkeys([*context.matcher.find_ids(normalize(text)),
                                                   *(o["concept_id"] for o in options if "concept_id" in o)]))
                    add("skill_group", text, required, {"options": new_options, "source": source}, concepts=concepts)
        if len(criteria) > start or added:
            return True
        if not terms:
            return False
        # Kỹ năng đều đã có ở nhóm khác: dòng vẫn là dòng kỹ năng nếu bỏ tên kỹ năng đi thì không còn nội dung gì
        remainder = SKILL_SUFFIX.sub("", raw)
        remainder = SKILL_INTRO.sub("", PREFERRED_PREFIX.sub("", remainder))
        for text in terms:
            remainder = remainder.replace(text, " ", 1)
        return not SKILL_SEPARATOR.sub(" ", remainder).strip(" \t.,;:()")

    def responsibility(raw: str, required: bool, source: str, line_index: int):
        for part, text in enumerate(_split_into_tasks(raw, context)):
            add("responsibility", text, required, {"source": source, "line": line_index, "part": part})

    lines = {src: list(_clean_lines(record, src, context)) for src in ("responsibilities", "requirements", "preferred")}

    # 1) chức danh
    title = to_raw(record.raw_json["title"], keep_newlines=False)
    record.target_groups = target_groups(title, [r for _, r, _ in lines["responsibilities"]], context)
    add("title_level", title, True, {"title": title, "level": record.meta.level_rank,
                                     "target_groups": record.target_groups})
    query = {"title": [title], "level": [], "responsibilities": [], "required": [], "preferred": []}
    if level := to_raw(record.raw_json.get("level"), keep_newlines=False):
        query["level"].append(level)
    elif record.meta.level_rank is not None:
        query["level"].append(str(record.meta.level_rank))

    # 2) danh sách kỹ năng. JD có danh sách này (recruiter nhập) -> nhóm kỹ năng CHỈ lấy từ đây; dòng yêu cầu vẫn sinh
    #    tiêu chí số năm, bằng cấp, ngoại ngữ, trách nhiệm nhưng không sinh nhóm kỹ năng nữa.
    has_skills = False
    deferred, shadow_seen = [], set()
    for skill in record.raw_json.get("skills") or []:
        raw = to_raw(skill_name(skill), keep_newlines=False)
        if raw and not context.patterns.is_generic_resp(raw):
            required = JdSkillIn.model_validate(skill).required if isinstance(skill, dict) else True
            query["required" if required else "preferred"].append(raw)
            has_skills = skills(raw, required, "skills") or has_skills

    # 3) + 4) trách nhiệm, yêu cầu, ưu tiên
    for source in ("responsibilities", "requirements", "preferred"):
        for line_index, raw, required in lines[source]:
            label = ("responsibilities" if source == "responsibilities" else "required") if required else "preferred"
            query[label].append(raw)
            if source == "responsibilities":
                limit = context.settings.prep.jd.split_min_words
                sentences = split_sentences(raw) if limit is not None and n_words(raw) > limit else [raw]
                noise = noise_patterns(context.settings.pattern_path("jd_noise"))
                for sentence in sentences:
                    if sentence in noise:
                        continue
                    long_enough = n_words(sentence) >= context.settings.prep.bullet.min_words
                    if long_enough and not context.patterns.is_generic_resp(sentence):
                        responsibility(sentence, required, source, line_index)
                continue
            if NO_TENURE.search(fold(raw)):
                continue     # "Không yêu cầu kinh nghiệm": không sinh tiêu chí nào
            if structured := structured_criteria(record, raw, context):
                for kind, fields in structured:
                    if kind == "experience_total" and counts[kind]:     # chỉ giữ một tiêu chí tổng số năm
                        continue
                    add(kind, raw, required, fields)
                continue
            folded = fold(PREFERRED_PREFIX.sub("", raw))
            tail = ACTIVITY_LEAD.sub("", folded)
            if ACTIVITY.search(folded) and (lexicons.action.classify(tail) != "none" or GERUND.match(tail)):
                responsibility(raw, required, source, line_index)
            elif has_skills:
                # Dòng mà cách đoán từ văn bản coi là dòng kỹ năng -> thành trách nhiệm, nhưng đánh số SAU các tiêu chí
                # khác để mã tiêu chí cũ (nhãn dữ liệu đã có) không đổi; dòng khác giữ như cũ
                if skills(raw, required, source, seen=shadow_seen):
                    deferred.append((raw, required, {"source": source, "line": line_index, "part": 0,
                                                     "skill_line": True}))
                else:
                    add("responsibility", raw, required, {"source": source, "line": line_index, "part": 0})
            elif not skills(raw, required, source):
                add("responsibility", raw, required, {"source": source, "line": line_index, "part": 0})

    for raw, required, fields in deferred:
        add("responsibility", raw, required, fields)

    # Số năm tối thiểu gửi riêng (ô "Kinh nghiệm tối thiểu" của form). Dòng yêu cầu bắt buộc đã nói số năm thì thôi, để
    # không tính hai lần.
    min_years = record.raw_json.get("min_years")
    if min_years and not any(c.required and c.fields.get("min_months") for c in criteria):
        groups = [g["group"] for g in record.target_groups]
        text = f"Kinh nghiệm tối thiểu {float(min_years):g} năm"
        fields = {"min_months": round(float(min_years) * 12), "max_months": None, "source": "min_years"}
        if groups:
            add("experience_relevant", f"{text} đúng nghề", True, dict(role_groups=groups, **fields))
        else:
            add("experience_total", text, True, fields)

    # 5) ngoại ngữ gửi riêng
    for raw in as_list(record.raw_json.get("language_required")):
        if context.language_tests and isinstance(raw, str):
            for fields in language_requirements([raw], context.language_tests):
                add("language", to_raw(raw, keep_newlines=False), True,
                    {k: fields[k] for k in ("lang", "cefr", "text")})
    # `description` (đoạn "Mô tả công việc" tự do của HireLens): chỉ thêm vào văn bản truy vấn, KHÔNG sinh tiêu chí.
    # Đoạn văn tự do lẫn câu giới thiệu / đội ngũ / phúc lợi, không tách chắc chắn thành yêu cầu được; yêu cầu lấy từ
    # các ô có cấu trúc.
    if description := to_raw(record.raw_json.get("description") or "", keep_newlines=False).strip():
        query["description"] = [description]
    record.criteria = criteria
    record.skill_requirements = postings
    record.query_text_v2 = "\n".join(f"{label}: {' · '.join(dict.fromkeys(values))}" for label, values in query.items())
    return record
