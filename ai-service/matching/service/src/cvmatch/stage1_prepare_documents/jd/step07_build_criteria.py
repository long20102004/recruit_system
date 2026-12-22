"""Tach tieu chi JD v2 tu van ban goc, khong truy cap DB hay encoder."""

from __future__ import annotations

import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

from cvmatch.shared.knowledge_base.skill_matcher import Match
from cvmatch.shared.text_tools.education_and_languages import CERT_WORD, IT_MAJOR, certificate_name, degree_level, language_requirements
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics, to_raw
from cvmatch.shared.text_tools.pattern_lists import PatternList, read_pattern_file, refers_to_jd_role
from cvmatch.stage1_prepare_documents.cv.step07_split_bullets import _split_sentences, _strip_marker, n_words
from cvmatch.stage1_prepare_documents.cv.step06_extract_profile import role_by_keywords
from cvmatch.stage1_prepare_documents.jd.step01_check_and_normalize import skill_name
from cvmatch.stage1_prepare_documents.jd.jd_record import JdCriterion, JdRecord, JdSkillRequirement, PrepContext
from cvmatch.stage1_prepare_documents.jd.step05_read_requirements import _MIN_RE, parse_year_span
from cvmatch.stage1_prepare_documents.jd.jd_input_schema import JdSkillIn, _as_list
from cvmatch.stage1_prepare_documents.jd.step04_find_skills import option_groups

_PREFERRED = (r"uu tien|la (?:mot |1 )?loi the|nice[ -]to[ -]have|preferred|preferably|"
              r"a plus|(?:a |an )(?:distinct |strong )?advantage|bonus")
_PREF_RE = re.compile(rf"\b(?:{_PREFERRED})\b")
_PREF_PREFIX = re.compile(rf"^(?:{_PREFERRED}|ưu tiên|là (?:một )?lợi thế)\s*:\s*", re.I)
_PREF_HEADER = re.compile(rf"(?:{_PREFERRED})(?: (?:qualifications|skills|experience))?|strong advantages")
_REQUIRED_HEADER = re.compile(
    r"(?:(?:key |main |job |core )?responsibilities|duties|(?:minimum |mandatory |job )?requirements|"
    r"(?:required )?qualifications|must[ -]have(?: skills)?|required(?: skills)?|"
    r"(?:mo ta|yeu cau) cong viec|trach nhiem(?: chinh)?|nhiem vu(?: chinh)?|yeu cau|bat buoc)"
)
_SKIP_HEADER = re.compile(
    r"about (?:the company|us)|company (?:overview|profile|introduction)|benefits|perks|what we offer|how to apply|"
    r"application instructions|quyen loi(?: ung vien)?|phuc loi|gioi thieu(?: (?:ve )?cong ty)?|"
    r"cach ung tuyen|ho so ung tuyen|thong tin (?:khac|ung tuyen)"
)
_CLAUSE = re.compile(r"[,;]\s*(?:(?:và|and)\s+)?|\s+(?:và|and)\s+", re.I)
_FOLLOW_UP = re.compile(r"^follow up\b", re.I)
_SKILL_SEPARATOR = re.compile(r"[,;/|]|\b(?:và|and|hoặc(?: là)?|hay|or)\b", re.I)
_SKILL_INTRO = re.compile(
    r"^(?:(?:ưu tiên (?:ứng viên )?|bắt buộc |có |good |basic |working |strong |practical |hands-on )*"
    r"(?:có thể đọc truy vấn|hiểu biết|nắm vững|kiến thức|kinh nghiệm|thành thạo|sử dụng|biết|quen|"
    r"knowledge|experience|proficien(?:cy|t)|familiar(?:ity)?|comfortable)"
    r"(?:\s+(?:với|về|dùng|được|cơ bản|sử dụng|thành thạo|công cụ(?: kiểm tra)?|browser|"
    r"in|with|of|using|either|using))*\s+)", re.I
)
_SKILL_SUFFIX = re.compile(
    r"\s+\(?(?:là (?:một )?lợi thế|(?:is )?(?:preferred|a plus|(?:a )?bonus|nice to have)|"
    r"(?:is )?an (?:distinct |strong )?advantage|server administration)\)?\.?$", re.I
)
_RAW_SKILL = re.compile(r"(?=[.A-Za-z0-9+#&/ -]*[A-Za-z])\.?[A-Za-z0-9][A-Za-z0-9.+#&-]*"
                        r"(?:[/ ]+[A-Za-z0-9][A-Za-z0-9.+#&-]*){0,3}")
_ACTIVITY = re.compile(
    r"^(?:(?:bat buoc|required|uu tien|ung vien|nguoi|co|phai|da|tung|hands-on|thuc te|thuc hanh)\s+)*"
    r"(?:kinh nghiem|experience|tung)\b|\b(?:da tung|nguoi tung|experience (?:in )?\w+ing)\b"
)
_ACTIVITY_LEAD = re.compile(
    r"^(?:(?:uu tien|bat buoc|ung vien|nguoi|co|phai|da|tung|lam|kinh nghiem|thuc te|thuc hanh|truc tiep|"
    r"hands-on|experience|with|in|of)\s+)+"
)
_GERUND = re.compile(r"^(?:build|develop|design|operat|test|analy[sz]|implement|maintain|monitor|"
                     r"deliver|manag|deploy|integrat|automat|writ|process|debugg|optim[io]z|troubleshoot)ing\s+")
_EDU = re.compile(r"\b(?:tot nghiep|bang cap|degrees?|graduat(?:ed|es|ion))\b")
_RELATED = re.compile(r"\b(?:nganh lien quan|chuyen nganh lien quan|related (?:field|degree|major|discipline))\b")
_EQUIVALENT = re.compile(r"\b(?:hoac (?:kinh nghiem )?tuong duong|equivalent)\b")
_CERT = re.compile(rf"\b(?:{CERT_WORD})\b")
_DOMAIN_DIRECT = re.compile(r"\b(?:kinh nghiem|experience)\s+(?:(?:trong|ve|in|with|the|lam viec)\s+)*")
_ROLE_TENURE = re.compile(
    r"kinh nghi[ệe]m\s+(?:[ởo]\s+)?(?:vai tr[òo]|v[ịi] tr[íi])\s+(.+)"
    r"|(?:of\s+)?experience\s+in\s+(?:(?:an?|the)\s+)?(.+?)\s+(?:role|position)"
)
_TENURE_INTRO = re.compile(
    r"^(?:(?:of|professional|commercial|working|work|relevant|hands-on|experience|with|in|using|"
    r"kinh nghiem|lam viec|thuc te|voi|ve|su dung|dung|quan tri|trong)\b[ :,-]*)+"
)
_CONTEXT_SUFFIX = re.compile(r"\s+(?:trong|tai|in|at)\s+")
# "lam viec" khong phai cue nghe: "2 nam kinh nghiem lam viec tro len" la tong nam (R-real, 2026-12-13)
_ROLE_CUE = re.compile(r"\b(?:lien quan|vi tri|vai tro|tuong duong|relevant|similar (?:role|position)|"
                       r"as (?:a|an)|software (?:development|engineering))\b")
# Dong noi KHONG can kinh nghiem, hoac chi neu can tren ("duoi 1 nam"): khong phai nguong toi thieu
_NO_TENURE = re.compile(
    r"\b(?:khong (?:yeu cau|can|bat buoc|doi hoi)(?: co)? kinh nghiem|chua can (?:co )?kinh nghiem|"
    r"no (?:prior |previous |work )?experience(?: is)? (?:required|needed|necessary)|experience (?:is )?not required)\b")
_UPPER = re.compile(r"\b(?:duoi|khong qua|toi da|under|less than|fewer than|up to|at most)\s+\d")
_TAIL_SUFFIX = re.compile(r"\s*\b(?:tro len|tro di|hoac hon|or more|or above|and above)\s*$")
_OR = re.compile(r"\b(?:or|hoac|hay)\b|/")
# "lam viec voi Database", "working with Shader": dung cong cu/khai niem -> van la nam ky nang
_USES_TOOL = re.compile(r"^(?:(?:of|kinh nghiem|experience|lam viec|working|work)\s+)*(?:voi|with|using|su dung)\b")
_IDS = {"title_level": "T", "experience_total": "XT", "responsibility": "R", "skill_group": "S",
        "experience_relevant": "XR", "skill_duration": "XS", "context_duration": "XC", "domain": "D",
        "education": "E", "certification": "C", "language": "L"}


def _fold(text: str) -> str:
    return strip_diacritics(normalize(text))


@lru_cache(maxsize=16)
def _noise(path: Path | None) -> PatternList:
    return PatternList(read_pattern_file(path) if path else [])


def _clean_lines(record: JdRecord, source: str, context: PrepContext):
    required = source != "preferred"
    skip = False
    noise = _noise(context.settings.pattern_path("jd_noise"))
    for idx, entry in enumerate(record.raw_json.get(source) or []):
        for line in to_raw(entry).splitlines():
            raw = _strip_marker(line)
            folded = _fold(raw).strip(" :")
            if _SKIP_HEADER.fullmatch(folded):
                skip = True
                continue
            if _SKIP_HEADER.fullmatch(folded.partition(":")[0].strip()):
                continue
            preferred_header = bool(_PREF_HEADER.fullmatch(folded))
            if _REQUIRED_HEADER.fullmatch(folded) or preferred_header:
                skip = False
                required = source != "preferred" and not preferred_header
                continue
            generic = context.patterns.generic_resp.search(_fold(raw))
            # Doan van mo ta (se tach cau o step_criteria): loc nhieu theo tung cau, khong bo ca doan vi mot cau
            limit = context.settings.prep.jd.split_min_words
            paragraph = source == "responsibilities" and limit is not None and n_words(raw) > limit
            if not raw or skip or (raw in noise and not paragraph) or (generic and generic == folded.rstrip(".!")):
                continue
            yield idx, raw, required and not _PREF_RE.search(folded)


def _parts(raw: str, context: PrepContext) -> list[str]:
    action = context.helpers.lex.action
    # Kiem tra cue o dau ve; classify co the nhan dong tu nam sau chu ngu.
    def starts(text: str) -> bool:
        head = _ACTIVITY_LEAD.sub("", _PREF_PREFIX.sub("", _fold(text)))
        if re.match(r"^QA\b", text):
            return False
        if _FOLLOW_UP.match(head):
            return True
        return 0 in action._mc.first_positions(head).values()

    if not starts(raw):
        return [raw]
    parts = []
    end = len(raw)
    for sep in reversed(list(_CLAUSE.finditer(raw))):
        left = raw[:sep.start()].strip()
        right = raw[sep.end():end].strip()
        if n_words(left) >= 3 and n_words(right) >= 3 and starts(right):
            parts.append(right)
            end = sep.start()
    return [raw[:end].strip(), *reversed(parts)]


def _title_group(title: str, context: PrepContext) -> tuple[str | None, float]:
    lookup = context.lookup
    if group := lookup.parse_title(title)[1]:
        return group, 1.0
    spaced = re.sub(r"(?<=\w)[_‐‑–—-](?=\w)", " ", title)
    if group := lookup.parse_title(spaced)[1]:
        return group, 1.0
    # Bo mot cum bo nghia o giua, chi chap nhan alias chinh xac va khong mau thuan.
    _, base = lookup.split_title(re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", spaced))
    words = _fold(base).split()
    groups = {lookup.title_map[alias] for start in range(1, len(words) - 1)
              for end in range(start + 1, min(len(words), start + 4))
              if (alias := " ".join(words[:start] + words[end:])) in lookup.title_map}
    return (groups.pop(), 0.8) if len(groups) == 1 else (None, 0.0)


def _target_groups(title: str, lines: list[str], context: PrepContext) -> list[dict]:
    """Uu tien alias chuc danh, chi them nhom phu khi chiem da so trach nhiem."""
    group, title_conf = _title_group(title, context)
    body = [normalize(line) for line in lines]
    body_keyword, body_conf = role_by_keywords(" ".join(body), context)
    if group:
        out = [{"group": group, "conf": title_conf}]
        # M12 D-2: chuc danh lai ("ML Platform Engineer" -> alias DevOps, tu khoa AI/ML) -> them nhom tu khoa
        title_keyword, _ = role_by_keywords(normalize(title), context)
        if title_keyword and title_keyword != group:
            out.append({"group": title_keyword, "conf": 0.8})
            return out
        if body_keyword and body_keyword != group and body_conf >= 0.5:
            votes = sum(role_by_keywords(line, context)[0] == body_keyword for line in body)
            if votes >= 2 and votes * 2 > len(body):
                out.append({"group": body_keyword, "conf": body_conf})
        return out

    title_text = normalize(title)
    # M12 D-2: tu khoa trong chinh chuc danh manh hon than JD; than JD khac nhom -> nhom phu (JD lai)
    title_keyword, title_conf = role_by_keywords(title_text, context)
    if title_keyword:
        out = [{"group": title_keyword, "conf": title_conf}]
        if body_keyword and body_keyword != title_keyword and body_conf >= 0.5:
            out.append({"group": body_keyword, "conf": body_conf})
        return out
    keyword, conf = role_by_keywords(" ".join([title_text, *body]), context)
    if keyword and conf >= 0.5:
        return [{"group": keyword, "conf": conf}]
    if body_keyword and body_conf >= 0.5:
        return [{"group": body_keyword, "conf": body_conf}]
    return []


def _skill_options(raw: str, context: PrepContext, *, explicit: bool):
    """Dung offset cua SkillMatcher va nhom OR cu, ke ca lua chon nam ngoai KB."""
    norm = normalize(raw)
    matches = context.matcher.match_list_item(norm) if explicit else context.matcher.find(norm)
    tech = context.helpers.lex.symbols
    # Bao ve dau / noi tai ten cong nghe (CI/CD, TCP/IP); dau / con lai la OR.
    protected = [m.span() for m in tech._re.finditer(norm)] + [(m.start, m.end) for m in matches]
    bounds = [(m.start(), m.end()) for m in _SKILL_SEPARATOR.finditer(norm)
              if not any(a <= m.start() < b for a, b in protected)]
    candidates = list(matches)
    begin = 0
    for end, next_begin in [*bounds, (len(raw), len(raw))]:
        chunk = raw[begin:end].strip(" \t,;:()").rstrip(".")
        chunk = _PREF_PREFIX.sub("", chunk)
        chunk = _SKILL_SUFFIX.sub("", _SKILL_INTRO.sub("", chunk)).strip().rstrip(".")
        if chunk and (explicit or _RAW_SKILL.fullmatch(chunk)):
            pos = raw.find(chunk, begin, end)
            if pos >= 0 and not any(pos < m.end and m.start < pos + len(chunk) for m in matches):
                exact = context.matcher.match_list_item(chunk)
                term = exact[0].skill_id if exact else f"raw:{tech.apply(chunk)}"
                candidates.append(Match(term, pos, pos + len(chunk), normalize(chunk)))
        begin = next_begin
    for group in option_groups(norm, sorted(candidates, key=lambda m: m.start)):
        ids = dict.fromkeys(m.skill_id for m in group)
        yield raw[group[0].start:group[-1].end], [
            {"raw_term": sid[4:]} if sid.startswith("raw:") else {"concept_id": sid} for sid in ids
        ]


def _education(folded: str, context: PrepContext) -> dict | None:
    level = degree_level(folded)
    if not level and not _EDU.search(folded):
        return None
    majors = [name for name, rx in (("it", IT_MAJOR), ("related", _RELATED)) if rx.search(folded)]
    equiv = context.settings.rerank.education.equivalent_default_months if _EQUIVALENT.search(folded) else None
    return {"level": level, "majors": majors or ["any"], "equivalent_months": equiv}


def _certification(folded: str) -> dict | None:
    folded = _PREF_PREFIX.sub("", folded).rstrip(".")
    name = certificate_name(folded)
    if name == "aws solutions architect associate":
        return {"name": name, "equivalents": []}
    if not _CERT.search(folded):
        return None
    names = []
    for part in re.split(r"\b(?:or|hoac)\b|/", folded):
        if (name := certificate_name(part)) and name not in {"tuong duong", "equivalent"}:
            names.append(name)
    return {"name": names[0], "equivalents": list(dict.fromkeys(n for n in names[1:] if n != names[0]))} if names else None


def _duration(record: JdRecord, raw: str, folded: str, context: PrepContext, domains: list[str], tail: str, months: dict):
    envs = context.helpers.lex.env.find(raw)
    concepts = context.matcher.find_ids(normalize(raw))
    role = context.lookup.parse_title(raw)[1]
    # Bo cum gioi thieu / boi canh de nhan ten ky nang nam ngoai KB.
    is_or = bool(_OR.search(tail))
    uses_tool = bool(_USES_TOOL.match(tail))
    tail =_TAIL_SUFFIX.sub("", _TENURE_INTRO.sub("", tail)).strip()
    candidate = _CONTEXT_SUFFIX.split(tail, maxsplit=1)[0]
    role = role or next((g for g in context.helpers.role_rel.groups
                         if re.search(rf"(?<!\w){re.escape(normalize(g))}(?!\w)", candidate)), None)
    if not role and not concepts:
        keyword, _ = role_by_keywords(candidate, context)
        role = keyword if keyword and (candidate == normalize(keyword) or _ROLE_CUE.search(folded)) else None
    raw_term = None
    if not concepts and not role and not domains and candidate and _RAW_SKILL.fullmatch(candidate):
        if not (context.helpers.lex.env.find(candidate) or _ROLE_CUE.search(candidate) or _GERUND.match(candidate)):
            exact = context.matcher.match_list_item(candidate)
            concepts = [m.skill_id for m in exact]
            if not concepts:
                raw_term = context.helpers.lex.symbols.apply(candidate)
    if (concepts and not envs and not uses_tool
            and all(context.snapshot.skills[sid].type == "concept" for sid in concepts)):
        # "3 nam Data Analytics", "3 nam phat trien Embedded Firmware", "2,5 nam kiem thu phan mem": concept linh vuc,
        # khong phai cong nghe -> nam theo nghe (dem theo nhom vai tro), khong dem cau nhac dung chu (R-real)
        keyword, _ = role_by_keywords(candidate, context)
        # nhom cua chinh JD truoc: "kiem thu phan mem ... mobile" o JD QA la nam QA, khong phai Mobile
        groups = [g["group"] for g in record.target_groups] or [x for x in (role, keyword) if x][:1]
        if groups:
            return [("experience_relevant", dict(role_groups=groups, **months))]
    if len(concepts) > 1 and is_or:
        # "3+ years in Kubernetes or EKS": mot tieu chi, dat khi du thang voi BAT KY lua chon nao (khong tach thanh AND)
        skills = [{"concept_id": concepts[0], "raw_term": None, "any_of": list(concepts)}]
    else:
        skills = [{"concept_id": sid, "raw_term": None} for sid in concepts]
    skills = skills or [{"concept_id": None, "raw_term": raw_term}]
    if envs:
        return [("context_duration", dict(env_tag=env, **skill, **months)) for env in envs for skill in skills]
    if concepts or raw_term:
        return [("skill_duration", dict(**skill, **months)) for skill in skills]
    if role or tail or _ROLE_CUE.search(folded):
        groups = [role] if role else [g["group"] for g in record.target_groups]
        if groups:
            return [("experience_relevant", dict(role_groups=groups, **months))]
    return [("experience_total", months)]


def _structured(record: JdRecord, raw: str, context: PrepContext):
    norm = normalize(raw)
    folded = strip_diacritics(norm)
    span = parse_year_span(norm, bare=True)
    if span and _UPPER.search(folded) and not _MIN_RE.search(norm):
        span = None          # "kinh nghiem duoi 1,5 nam": can tren, khong phai nguong toi thieu
    if span:
        lo, hi, end = span
        months = {"min_months": round(lo * 12), "max_months": round(hi * 12) if hi is not None else None}
        tail = norm[end:].strip(" .,:")
        if role := _ROLE_TENURE.fullmatch(tail):
            title = role[1] or role[2]
            # "o vi tri tuong duong" / "in a similar role": tro ve chuc danh cua chinh JD
            source = record.target_groups if refers_to_jd_role(title) else _target_groups(title, [], context)
            groups = [g["group"] for g in source]
            return [("experience_relevant", dict(role_groups=groups, **months))]
    lang = language_requirements([raw], context.language_tests) if context.language_tests else []
    if lang:
        return [("language", {k: row[k] for k in ("lang", "cefr", "text")}) for row in lang]
    if fields := _certification(folded):
        return [("certification", fields)]
    if fields := _education(folded, context):
        return [("education", fields)]
    domains = context.helpers.lex.domains.find(raw)
    if domains and not re.search(r"\b(?:linh vuc|domain|industry)\b", folded):
        intro = _DOMAIN_DIRECT.search(folded)
        tail = folded[intro.end():].strip(" .") if intro else ""
        has_context = re.search(r"\b(?:du an|san pham|cong ty|projects?|products?|company|sector|or|hoac)\b|/", tail)
        if not tail or (len(tail.split()) > 3 and not has_context):
            domains = []
    duration = _duration(record, raw, folded, context, domains, strip_diacritics(tail), months) if span else []
    return [*duration, *(("domain", {"domain": d}) for d in domains)]


def build_jd_criteria(record: JdRecord, context: PrepContext) -> JdRecord:
    """Dien cac tieu chi, posting ky nang va van ban truy van v2."""
    counts = Counter()
    seen = set()
    skill_seen = set()
    criteria = []
    postings = []
    lex = context.helpers.lex

    def add(kind: str, raw: str, required: bool, fields: dict, concepts=None):
        if kind != "responsibility":
            key_fields = {k: v for k, v in fields.items() if k not in ("text", "source")}
            key = (kind, repr(key_fields))
            if key in seen:
                return
            seen.add(key)
        counts[kind] += 1
        group_no = counts[kind] if kind == "skill_group" else None
        cid = _IDS[kind]
        if kind not in ("title_level", "experience_total"):
            cid += f"{counts[kind]:02d}"
        criteria.append(JdCriterion(
            jd_id=record.jd_id, version=record.version, criterion_id=cid, type=kind, required=required,
            text_raw=raw, group_no=group_no, fields=fields,
            object_concepts=context.matcher.find_ids(normalize(raw)) if concepts is None else concepts,
        ))
        if group_no is not None:
            postings.extend(JdSkillRequirement(concept_id=o["concept_id"], group_no=group_no, required=required)
                            for o in fields["options"] if "concept_id" in o)

    def skills(raw: str, required: bool, source: str, *, seen=None):
        """`seen` khac None: chay thu (khong them tieu chi), chi cap nhat `seen` - M12 D-1 dung de biet dong yeu cau
        co la dong ky nang theo duong doan tu van ban hay khong."""
        start = len(criteria)
        terms, added = [], False
        for text, opts in _skill_options(raw, context, explicit=source == "skills"):
            terms.append(text)
            pool = skill_seen if seen is None else seen
            options = [o for o in opts if next(iter(o.items())) not in pool]
            if options:
                pool.update(next(iter(o.items())) for o in options)
                added = True
                if seen is None:
                    concepts = list(dict.fromkeys([*context.matcher.find_ids(normalize(text)),
                                                   *(o["concept_id"] for o in opts if "concept_id" in o)]))
                    add("skill_group", text, required, {"options": options, "source": source}, concepts=concepts)
        if len(criteria) > start or added:
            return True
        if not terms:
            return False
        # Tu trung chi dai dien du dong neu khong con noi dung ben canh ky nang.
        remainder = _SKILL_SUFFIX.sub("", raw)
        remainder = _SKILL_INTRO.sub("", _PREF_PREFIX.sub("", remainder))
        for text in terms:
            remainder = remainder.replace(text, " ", 1)
        return not _SKILL_SEPARATOR.sub(" ", remainder).strip(" \t.,;:()")

    def responsibility(raw: str, required: bool, source: str, idx: int):
        for part, text in enumerate(_parts(raw, context)):
            add("responsibility", text, required, {"source": source, "line": idx, "part": part})

    lines = {src: list(_clean_lines(record, src, context)) for src in ("responsibilities", "requirements", "preferred")}
    title = to_raw(record.raw_json["title"], keep_newlines=False)
    record.target_groups = _target_groups(title, [r for _, r, _ in lines["responsibilities"]], context)
    add("title_level", title, True, {"title": title, "level": record.meta.level_rank, "target_groups": record.target_groups})
    query = {"title": [title], "level": [], "responsibilities": [], "required": [], "preferred": []}
    if level := to_raw(record.raw_json.get("level"), keep_newlines=False):
        query["level"].append(level)
    elif record.meta.level_rank is not None:
        query["level"].append(str(record.meta.level_rank))

    # M12 D-1: JD co `skills` (recruiter nhap) -> nhom ky nang chi lay tu `skills`; dong yeu cau van sinh tieu chi
    # so nam, bang cap, ngoai ngu, trach nhiem nhung khong sinh `skill_group`.
    has_skills = False
    deferred, shadow_seen = [], set()
    for skill in record.raw_json.get("skills") or []:
        raw = to_raw(skill_name(skill), keep_newlines=False)
        if raw and not context.patterns.is_generic_resp(raw):
            required = JdSkillIn.model_validate(skill).required if isinstance(skill, dict) else True
            query["required" if required else "preferred"].append(raw)
            has_skills = skills(raw, required, "skills") or has_skills

    for source in ("responsibilities", "requirements", "preferred"):
        for idx, raw, required in lines[source]:
            label = ("responsibilities" if source == "responsibilities" else "required") if required else "preferred"
            query[label].append(raw)
            if source == "responsibilities":
                limit = context.settings.prep.jd.split_min_words
                sentences = _split_sentences(raw) if limit is not None and n_words(raw) > limit else [raw]
                noise = _noise(context.settings.pattern_path("jd_noise"))
                for sentence in sentences:
                    if sentence in noise:
                        continue
                    if n_words(sentence) >= context.settings.prep.bullet.min_words and not context.patterns.is_generic_resp(sentence):
                        responsibility(sentence, required, source, idx)
                continue
            if _NO_TENURE.search(_fold(raw)):
                continue     # "Khong yeu cau kinh nghiem": khong sinh tieu chi nao
            if structured := _structured(record, raw, context):
                for kind, fields in structured:
                    if kind == "experience_total" and counts[kind]:
                        continue
                    add(kind, raw, required, fields)
                continue
            folded = _fold(_PREF_PREFIX.sub("", raw))
            tail = _ACTIVITY_LEAD.sub("", folded)
            if _ACTIVITY.search(folded) and (lex.action.classify(tail) != "none" or _GERUND.match(tail)):
                responsibility(raw, required, source, idx)
            elif has_skills:
                # M12 D-1: dong ma duong doan tu van ban coi la dong ky nang -> trach nhiem, danh so SAU cac tieu chi
                # khac de ID cu (nhan E-dev / E-test / T-edit) khong doi; dong khac giu dung cho cu
                if skills(raw, required, source, seen=shadow_seen):
                    deferred.append((raw, required, {"source": source, "line": idx, "part": 0, "skill_line": True}))
                else:
                    add("responsibility", raw, required, {"source": source, "line": idx, "part": 0})
            elif not skills(raw, required, source):
                add("responsibility", raw, required, {"source": source, "line": idx, "part": 0})

    for raw, required, fields in deferred:
        add("responsibility", raw, required, fields)

    for raw in _as_list(record.raw_json.get("language_required")):
        if context.language_tests and isinstance(raw, str):
            for fields in language_requirements([raw], context.language_tests):
                add("language", to_raw(raw, keep_newlines=False), True,
                    {k: fields[k] for k in ("lang", "cefr", "text")})
    # `description` (doan "Mo ta cong viec" cua HireLens, van tu do): chi them vao van ban truy hoi, KHONG sinh tieu chi
    # (khac `summary` cua dataset: co tinh khong dua vao truy hoi). Van tu do co
    # cau gioi thieu / doi ngu / phuc loi, khong tach chac chan thanh yeu cau duoc; yeu cau lay tu cac o co cau truc.
    if description := to_raw(record.raw_json.get("description") or "", keep_newlines=False).strip():
        query["description"] = [description]
    record.criteria = criteria
    record.skill_requirements = postings
    record.query_text_v2 = "\n".join(f"{label}: {' · '.join(dict.fromkeys(values))}" for label, values in query.items())
    return record
