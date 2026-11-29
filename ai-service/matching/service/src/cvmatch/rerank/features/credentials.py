"""C2 truong, C3 GPA, C4 ngoai ngu (S09). Chi tinh khi JD co yeu cau; JD khong nhac -> null phia JD (bi bo).

    C2 = met (1,0) neu mot muc hoc van cua CV co the truong khop the JD uu tien, nguoc lai other (0,0)
    C3 = 1 neu GPA tot nhat >= gpa_min, nguoc lai max(0, 1 - (gpa_min - gpa) / span)
    C4 = trung binh tren cac nhom yeu cau ngoai ngu (nhom = cac lua chon "hoặc", lay muc tot nhat): 1 neu CEFR tot
         nhat cua CV >= muc JD, nguoc lai max(0, 1 - d / span); CV khong co ngon ngu do -> `lang_missing`

Thieu phia CV (CV khong ghi truong / GPA / bat ky diem ngoai ngu nao) -> null phia CV, diem dien theo
`missing.cv_side_fixed`. Diem ngoai ngu da quy doi ve thang CEFR chung luc nap (core/text/credentials.py), nen
JD can "TOEIC 550" (B1) thi CV "IELTS 6.0" (~B2) dat.
"""

from __future__ import annotations

from dataclasses import dataclass

from cvmatch.core.config import C2Config, C3Config, C4Config
from cvmatch.core.contracts import CredentialFacts, LanguageFact
from cvmatch.core.text.credentials import format_gpa


@dataclass(frozen=True)
class EduCred:
    school_tags: list[str] | None
    gpa: float | None
    gpa_scale: float | None


@dataclass(frozen=True)
class CvLang:
    lang: str
    cefr: float
    text: str


def c2_school(edus: list[EduCred], jd_tags: list[str] | None, cfg: C2Config) -> tuple[float | None, str | None]:
    if not jd_tags:
        return None, "jd_side"
    known = [e for e in edus if e.school_tags is not None]
    if not known:
        return None, "cv_side"
    want = set(jd_tags)
    return (cfg.met if any(want & set(e.school_tags) for e in known) else cfg.other), None


def best_gpa(edus: list[EduCred]) -> EduCred | None:
    with_gpa = [e for e in edus if e.gpa is not None]
    return max(with_gpa, key=lambda e: e.gpa) if with_gpa else None


def c3_gpa(edus: list[EduCred], gpa_min: float | None, cfg: C3Config) -> tuple[float | None, str | None]:
    if gpa_min is None:
        return None, "jd_side"
    b = best_gpa(edus)
    if b is None:
        return None, "cv_side"
    d = gpa_min - b.gpa
    return (1.0 if d <= 1e-9 else max(0.0, 1.0 - d / cfg.span)), None


def best_lang(langs: list[CvLang], lang: str) -> CvLang | None:
    same = [x for x in langs if x.lang == lang]
    return max(same, key=lambda x: x.cefr) if same else None


def req_groups(req: list[dict]) -> list[list[dict]]:
    """Gom yeu cau ngoai ngu theo `alt`: cac muc cung `alt` la lua chon thay the nhau; khong co `alt` -> mot nhom."""
    groups: dict[tuple, list[dict]] = {}
    for i, r in enumerate(req):
        groups.setdefault(("alt", r["alt"]) if r.get("alt") is not None else ("one", i), []).append(r)
    return list(groups.values())


def _lang_score(langs: list[CvLang], r: dict, cfg: C4Config) -> float:
    b = best_lang(langs, r["lang"])
    if b is None:
        return cfg.lang_missing
    d = float(r["cefr"]) - b.cefr
    return 1.0 if d <= 1e-9 else max(0.0, 1.0 - d / cfg.span)


def c4_language(langs: list[CvLang], req: list[dict] | None, cfg: C4Config) -> tuple[float | None, str | None]:
    """Trung binh tren cac nhom yeu cau; moi nhom lay ngon ngu tot nhat. CV co ghi ngoai ngu nhung khong co ngon ngu
    JD can -> `lang_missing` (bang gia tri dien khi CV khong ghi ngoai ngu nao), khong phai 0."""
    if not req:
        return None, "jd_side"
    if not langs:
        return None, "cv_side"
    vals = [max(_lang_score(langs, r, cfg) for r in g) for g in req_groups(req)]
    return sum(vals) / len(vals), None


def credential_facts(edus: list[EduCred], langs: list[CvLang], jd_meta: dict, school_name, lang_name,
                     ) -> CredentialFacts:
    """Su kien cho Explain. `school_name(tag)`, `lang_name(code)` -> ten hien thi."""
    f = CredentialFacts()
    jd_tags = jd_meta.get("school_tags") or []
    if jd_tags:
        # chi hien cap cao nhat JD ghi (nhom thay vi tung truong trong nhom khi JD ghi ca hai)
        f.school_required = [school_name(t) for t in jd_tags]
        known = [e for e in edus if e.school_tags is not None]
        hit = next((t for e in known for t in e.school_tags if t in set(jd_tags)), None)
        f.school_met = bool(hit) if known else None
        if hit:
            mine = next(e for e in known if hit in e.school_tags)
            f.school_cv = school_name(mine.school_tags[0])
        elif known and any(e.school_tags for e in known):
            f.school_cv = school_name(next(e.school_tags[0] for e in known if e.school_tags))
    if jd_meta.get("gpa_min") is not None:
        f.gpa_min = format_gpa(jd_meta["gpa_min"], jd_meta.get("gpa_min_scale"))
        b = best_gpa(edus)
        if b is not None:
            f.gpa_cv = format_gpa(b.gpa, b.gpa_scale)
            f.gpa_met = b.gpa + 1e-9 >= jd_meta["gpa_min"]
    for g in req_groups(jd_meta.get("lang_req") or []):
        cands = [(r, best_lang(langs, r["lang"])) for r in g]
        met = [(r, b) for r, b in cands if b is not None and b.cefr + 1e-9 >= float(r["cefr"])]
        have = [(r, b) for r, b in cands if b is not None]
        r, b = (met or have or cands)[0]
        names = list(dict.fromkeys(lang_name(x["lang"]) for x in g))
        f.languages.append(LanguageFact(lang=r["lang"], lang_name=lang_name(r["lang"]) if b else " / ".join(names),
                                        required=" hoặc ".join(x["text"] for x in g), cv=b.text if b else None,
                                        met=bool(met)))
    return f
