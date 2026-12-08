"""Read-only, deterministic v7 augmentation audit; never imports an inference runner.

Run from extraction: python -m training.audit_drop_v7 [--inspect]
Outputs are exclusive-create: existing evidence is never overwritten.
Only company/project/job/language values are exported; no raw CV/contact text.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from functools import lru_cache
from pathlib import Path
import re

from app.postprocess.text_match import normalize
from training.augment_v7b import _block, _sections


ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
BULLET = re.compile(r"^[\-•«*●–▪➢→>+o]\s*")
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE = rf"(?:(?:{MONTH}\s+)?(?:\d{{1,2}}[/.-]){{0,2}}(?:19|20)\d{{2}})"
RANGE = re.compile(
    rf"(?<!\d){DATE}\s*(?:[-–—−]|to|đến|den)\s*"
    rf"(?:{DATE}|present|current(?:ly)?|now|hiện tại|hien tai|nay)", re.I
)
LANGUAGES = {
    "English": r"english|tieng anh|ielts|toeic",
    "Japanese": r"japanese|tieng nhat|jlpt",
    "Korean": r"korean|tieng han",
    "Chinese": r"chinese|tieng trung",
    "French": r"french|tieng phap",
    "German": r"german|tieng duc",
}
SAFE_FIELDS = {
    "experience": ("company", "job_title"),
    "personal_projects": ("name",),
    "languages": ("language",),
}

# Decisions made after reading candidate sections and neighbouring lines.
# These are not an automated gold-label correction.
LANGUAGE_REVIEW = {
    "pdf-009": ("certificate_policy", "Chứng chỉ Level B English đã ở certificates; đúng quy ước prompt v7."),
    "pdf-023": ("course_grade", "English 2.2: 8.4 là điểm môn học; chưa xác nhận năng lực ngoại ngữ."),
    "pdf-033": ("aspiration", "Tiếng Trung chỉ trong kế hoạch học thêm."),
    "pdf-037": ("certificate_policy", "TOEIC 735 đã ở certificates; không có tên ngoại ngữ tường minh."),
    "pdf-048": ("certificate_policy", "TOEIC 4 Skills đã ở certificates."),
    "pdf-062": ("certificate_policy", "TOEIC Certificate đã ở certificates."),
    "pdf-068": ("product_context", "IELTS Practice Platform là tên dự án."),
    "pdf-079": ("certificate_policy", "TOEIC đã ở certificates."),
    "pdf-090": ("product_context", "Chinese/Japanese là hỗ trợ/localization của sản phẩm."),
    "pdf-105": ("confirmed", "Summary tự nhận strong ... English skills; languages rỗng."),
    "pdf-106": ("confirmed", "Cùng nội dung pdf-105; một CV khác, không phải bằng chứng người độc lập."),
    "pdf-120": ("certificate_policy", "TOEIC đã ở certificates."),
    "pdf-121": ("certificate_policy", "TOEIC 550 đã ở certificates."),
    "pdf-127": ("certificate_policy", "IELTS trong tên dự án và chứng chỉ; chứng chỉ đã được gán nhãn."),
    "pdf-145": ("aspiration", "Nâng cao ngoại ngữ/TOEIC 700 trong mục tiêu, OCR lỗi; không chắc đã đạt."),
    "pdf-160": ("certificate_policy", "English: 620 TOEIC nằm trong CERTIFICATES và đã được gán nhãn."),
    "pdf-165": ("product_context", "English language center là website khách hàng."),
    "pdf-166": ("product_context", "IELTS Academy là dự án."),
    "pdf-176": ("country_context", "South Korean bổ nghĩa công ty, không phải năng lực tiếng Hàn."),
    "pdf-177": ("product_context", "English vocabulary learning platform là dự án."),
    "pdf-191": ("confirmed", "Kinh nghiệm dịch/phiên dịch English-Vietnamese; không chỉ chứng chỉ."),
    "pdf-203": ("certificate_policy", "TOEIC đã ở certificates; Vietnamese Native đã ở languages."),
    "pdf-204": ("certificate_policy", "TOEIC 615 đã ở certificates."),
    "pdf-076": ("product_context", "German là ngôn ngữ landing page, không phải năng lực ứng viên."),
    "pdf-077": ("certificate_policy", "IELTS Equivalent/English 6 nằm trong EDUCATION & CERTIFICATIONS."),
    "pdf-123": ("certificate_policy", "English Aptis B2 nằm trong CERTIFICATIONS và đã được gán nhãn."),
}
EXPERIENCE_REVIEW = {
    "pdf-039": "Xưởng thực hành/dự án học tập; ngày giải thưởng lọt do heading chưa nhận dạng.",
    "pdf-090": "6 khoảng thời gian nhưng 4 nơi làm việc; EcoHope/GeniiAI là dự án trong FUHON.",
    "pdf-095": "Hai dự án tại Hai Hoa đã có 2 experience; ngày học vấn lẫn do SKILLS EDUCATION.",
    "pdf-121": "Một nơi làm việc đã đủ; ngày học vấn 2021–2025 lọt trong luồng text hai cột.",
    "pdf-133": "2 công ty đủ; 3 khoảng thời gian còn lại thuộc dự án dưới hai công ty.",
    "pdf-168": "Một công ty đủ; heading EDUCATION & ADDITIONAL INFORMATION chưa nhận dạng.",
    "pdf-177": "Một thực tập đủ; PRO.JECTS không nhận dạng nên hai dự án bị đếm nhầm.",
    "pdf-204": "3 vai trò đủ; SELECTED PROJECT không nhận dạng nên ngày dự án bị đếm thêm.",
}
REVIEWED_HASHES = {
    "train": "29ee54a718881692e549e6adc4f27de18ad64201f23a829f2972436f3adfd8cd",
    "dev": "c54638176565d06b8cf7444096f902207828ec9e0ee23b0b756c43e2696cdd15",
    "aug2": "0727dfa85a341bcd86ec187f67a42295ab856cf53f1e55aaf71efaedb9c14b75",
    "cases": "bef693653488e360e425923c535d3f1daa10dde70af75d299c43b2a66d136a5b",
    "gold": "59e4d094c99e33722ee0b52d8f125090059ac08723cc047a6a86545abf78ef45",
    "predictions": "92f2f8646d902fcf32343c19547e98a20879b565644b378aa609d71bcef0e2c1",
}


@lru_cache(maxsize=8192)
def compact(value):
    return re.sub(r"\s+", "", normalize(value))


@lru_cache(maxsize=8192)
def folded(value):
    return normalize(value)


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def label(row):
    value = row["output"]
    return json.loads(value) if isinstance(value, str) else value


def kind(row):
    return row.get("aug_kind") or (
        row["source"].split(":", 1)[1] if row["source"].startswith("real_aug:")
        else row["source"]
    )


def present(text, value):
    """Accent/case/whitespace-folded containment, like label_check plus accents.

    No fuzzy matching. A second boundary-aware result is exported separately:
    compact substring matches alone are evidence candidates, not confirmed leaks.
    """
    if not isinstance(value, str) or not value.strip():
        return False
    cleaned = BULLET.sub("", value)
    needle = compact(cleaned)
    return bool(needle) and needle in compact(text)


def boundary_present(text, value):
    needle = normalize(BULLET.sub("", value))
    if not needle:
        return False
    pattern = r"\s*".join(re.escape(part) for part in needle.split())
    return bool(re.search(r"(?<!\w)" + pattern + r"(?!\w)", folded(text)))


def leaves(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from leaves(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from leaves(child, f"{path}[{index}]")
    elif isinstance(value, str) and value.strip():
        yield path, value


def removed_values(original, changed):
    """All removed string leaves; deduplicate identical values within a section."""
    seen = set()
    for section, old in original.items():
        remaining = {normalize(value) for _, value in leaves(changed.get(section))}
        for path, value in leaves(old, section):
            signature = section, normalize(value)
            if signature not in seen and normalize(value) not in remaining:
                seen.add(signature)
                yield section, path, value


def detect_leaks(text, original, changed):
    return [
        {"section": section, "path": path, "value": value,
         "boundary_match": boundary_present(text, value)}
        for section, path, value in removed_values(original, changed)
        if present(text, value)
    ]


def safe_leak(hit):
    """Do not serialize PII or arbitrary descriptions/notes into evidence."""
    result = {key: value for key, value in hit.items() if key != "value"}
    section, path = hit["section"], hit["path"]
    allowed = section in SAFE_FIELDS and any(
        path.endswith("." + field) for field in SAFE_FIELDS[section]
    )
    if allowed or section in ("certificates", "honours"):
        result["value"] = hit["value"]
    else:
        result["value_sha256"] = hashlib.sha256(hit["value"].encode()).hexdigest()
        result["redacted"] = True
    return result


def language_mentions(text):
    folded = normalize(text)
    return [name for name, pattern in LANGUAGES.items()
            if re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", folded)]


def missing_languages(text, target):
    # Alias-aware coverage: English and Tiếng Anh count as the same language.
    covered = set(language_mentions(" ".join(
        str(item.get("language") or "") for item in target.get("languages", [])
    )))
    return [name for name in language_mentions(text) if name not in covered]


def experience_evidence(text):
    """Date ranges inside recognized experience sections; line indices are 1-based.

    A range is a signal, not an employer count: projects/responsibilities can
    carry dates; split-line ranges and unknown headings can be missed.
    """
    lines = text.splitlines()
    sections = _sections(lines)
    ranges, headings = [], []
    for n, (start, key) in enumerate(sections):
        if key != "experience":
            continue
        headings.append(start + 1)
        end = sections[n + 1][0] if n + 1 < len(sections) else len(lines)
        for index in range(start + 1, end):
            for match in RANGE.finditer(lines[index]):
                ranges.append({"line": index + 1, "range": match.group()})
    return {"heading_lines": headings, "date_ranges": ranges,
            "date_range_count": len(ranges)}


def interleaved_company_evidence(row):
    """Conservative text proxy, not a PDF table/column detector.

    Require >=2 distinct labeled companies and a recognized skills heading
    between whole-line company mentions. Split-line company names may be missed.
    """
    companies = {item["company"] for item in label(row)["experience"] if item.get("company")}
    if len(companies) < 2:
        return []
    lines = row["input"].splitlines()
    positions = [i for i, line in enumerate(lines)
                 if any(boundary_present(line, company) for company in companies)]
    if not positions:
        return []
    return [i + 1 for i, key in _sections(lines)
            if key == "skills" and min(positions) < i < max(positions)]


def distribution(rows):
    result = {"cvs": len(rows)}
    for field in ("experience", "languages"):
        counts = [len(label(row).get(field, [])) for row in rows]
        result[field] = {
            "histogram": dict(sorted(Counter(counts).items())),
            "items": sum(counts), "mean": round(sum(counts) / len(rows), 4),
            "zero": counts.count(0), "multi": sum(n >= 2 for n in counts),
            "at_least_three": sum(n >= 3 for n in counts),
        }
    result["multi_experience_single_heading"] = sum(
        len(label(row).get("experience", [])) >= 2
        and len(experience_evidence(row["input"])["heading_lines"]) == 1
        for row in rows
    )
    result["multi_distinct_company"] = sum(
        len({item["company"] for item in label(row).get("experience", [])
             if item.get("company")}) >= 2 for row in rows
    )
    result["multi_distinct_company_single_heading_docs"] = [
        row.get("doc", row["id"]) for row in rows
        if len({item["company"] for item in label(row).get("experience", [])
                if item.get("company")}) >= 2
        and len(experience_evidence(row["input"])["heading_lines"]) == 1
    ]
    result["skills_between_company_mentions_docs"] = [
        row.get("doc", row["id"]) for row in rows if interleaved_company_evidence(row)
    ]
    return result


def recombine_audit(rows, originals):
    """Recover donor provenance by exact whole-body inclusion, not ID guessing.

    Anchor candidates use the real-train lexicon, not arbitrary capitalized words.
    Also audit copied donor bodies against their complete original label.
    This cannot discover arbitrary entities missing in ALL original labels.
    """
    blocks = []
    lexicon = defaultdict(set)
    for row in originals:
        for section, fields in SAFE_FIELDS.items():
            for item in label(row).get(section, []):
                for field in fields:
                    value = item.get(field)
                    if value:
                        lexicon[(section, field, value)].add(row["doc"])
        for section in ("experience", "personal_projects"):
            block = _block(row, section)
            if block:
                blocks.append((row, section, block[3].rstrip("\r\n")))
    result = []
    for row in rows:
        if kind(row) != "recombine":
            continue
        target = label(row)
        donors = [(donor, section, body) for donor, section, body in blocks
                  if body and body in row["input"]]
        # Retained base sections also match; distinguish the replaced key by
        # comparing labels with the base and by multiple recovered source docs.
        base = next(r for r in originals if r["doc"] == row["doc"])
        changed = [key for key in ("experience", "personal_projects")
                   if target[key] != label(base)[key]]
        donors = [(d, s, b) for d, s, b in donors if s in changed]
        absent = []
        for (section, field, value), docs in sorted(lexicon.items()):
            if (present(row["input"], value)
                    and not any(present(str(item.get(field) or ""), value)
                                for item in target.get(section, []))):
                absent.append({"section": section, "field": field, "value": value,
                               "lexicon_docs": sorted(docs),
                               "boundary_match": boundary_present(row["input"], value)})
        donor_leaks = []
        for donor, section, body in donors:
            # Look only inside copied body; base's uncopied personal data is
            # intentionally absent and must not be treated as omitted labels.
            for hit in detect_leaks(body, label(donor), target):
                donor_leaks.append({"donor": donor["doc"], **safe_leak(hit)})
        body_groups = defaultdict(set)
        for donor, section, body in donors:
            body_groups[hashlib.sha256(body.encode()).hexdigest()].add(donor["doc"])
        # The source builder does not persist donor IDs. Equal bodies from
        # duplicate CV versions make the precise donor identity unrecoverable.
        result.append({
            "id": row["id"], "base": row["doc"], "changed_sections": changed,
            "donor_candidates": sorted({d["doc"] for d, _, _ in donors}),
            "donor_body_groups": [sorted(docs) for docs in body_groups.values()],
            "selected_section_anchor_missing": [
                {"doc": d["doc"], "section": s, "field": field, "value": item[field]}
                for d, s, _ in donors for item in label(d)[s]
                for field in (("company",) if s == "experience" else ("name",))
                if item.get(field) and not any(
                    present(str(t.get(field) or ""), item[field]) for t in target[s]
                )
            ],
            "anchor_candidates": absent, "donor_removed_leaf_candidates": donor_leaks,
            "missing_languages": missing_languages(row["input"], target),
        })
    return result


def audit():
    paths = {
        "train": ROOT / "data/retrain_v7/full/train.jsonl",
        "dev": ROOT / "data/retrain_v7/full/dev.jsonl",
        "aug2": ROOT / "data/retrain_v7/full/train_aug2.jsonl",
        "cases": ROOT / "data/ft_compare/cases_34.jsonl",
        "gold": ROOT / "data/ft_compare/gold_reviewed_unseen.jsonl",
        "predictions": ROOT / "data/ft_compare/run_v7b/v7aug2/all_pdf/predictions.jsonl",
    }
    datasets = {name: read_rows(path) for name, path in paths.items()}
    train, dev, augmented = (datasets[key] for key in ("train", "dev", "aug2"))
    by_doc = {row["doc"]: row for row in train}
    drops = []
    for row in augmented:
        if kind(row) != "drop":
            continue
        original = by_doc[row["doc"]]
        old, new = label(original), label(row)
        sections = [key for key in old if old[key] != new[key]]
        hits = detect_leaks(row["input"], old, new)
        drops.append({"id": row["id"], "doc": row["doc"], "sections": sections,
                      "removed_leaves": len(list(removed_values(old, new))),
                      "leaks": [safe_leak(hit) for hit in hits]})
    omissions = []
    for split, rows in (("train", train), ("dev", dev)):
        for row in rows:
            evidence = experience_evidence(row["input"])
            target = label(row)
            missing = missing_languages(row["input"], target)
            if evidence["date_range_count"] > len(target["experience"]) or missing:
                omissions.append({
                    "split": split, "doc": row["doc"],
                    "experience_labels": len(target["experience"]), **evidence,
                    "experience_candidate": evidence["date_range_count"] > len(target["experience"]),
                    "missing_languages": missing,
                })
    cases = {row["id"]: row for row in datasets["cases"]}
    gold = {row["id"]: row for row in datasets["gold"]}
    predictions = {row["id"]: row for row in datasets["predictions"]}
    test_layout = []
    for doc in ("pdf-005", "pdf-038", "pdf-055"):
        row = cases[doc]
        target = label(gold[doc])
        predicted = predictions[doc]["data"]
        test_layout.append({
            "doc": doc, **experience_evidence(row["input"]),
            "gold_companies": [item["company"] for item in target["experience"]],
            "predicted_companies": [item["company"] for item in predicted["experience"]],
        })
    return {
        "method": {
            "match": "NFD accent + case folding, remove whitespace, literal substring; no fuzzy",
            "boundary": "separate word-boundary flag; manual review required",
            "experience": "date ranges within recognized whole-line experience headings",
            "languages": "alias-aware lexicon; proficiency vs project/context manually reviewed",
            "privacy": "no raw CVs; personal/description values hashed",
        },
        "sources": {name: {"path": str(path.relative_to(REPO)),
                           "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                           "rows": len(datasets[name])}
                    for name, path in paths.items()},
        "augmentation_counts": dict(sorted(Counter(kind(r) for r in augmented).items())),
        "drop_section_counts": dict(Counter(s for r in drops for s in r["sections"])),
        "drops": drops, "omission_candidates": omissions,
        "recombine": recombine_audit(augmented, train),
        "distributions": {name: distribution(rows) for name, rows in
                          (("train_real", train), ("dev_real", dev),
                           ("train_aug2", augmented), ("gold_test", datasets["gold"]))},
        "test_layout": test_layout,
    }


def add_review(result):
    if {key: value["sha256"] for key, value in result["sources"].items()} != REVIEWED_HASHES:
        raise ValueError("Source hashes changed; manual review is no longer valid.")
    for candidate in result["omission_candidates"]:
        doc = candidate["doc"]
        if candidate["experience_candidate"]:
            candidate["experience_review"] = {
                "status": "false_positive", "reason": EXPERIENCE_REVIEW[doc],
            }
        if candidate["missing_languages"]:
            status, reason = LANGUAGE_REVIEW[doc]
            candidate["language_review"] = {"status": status, "reason": reason}
    for drop in result["drops"]:
        if drop["doc"] == "pdf-173":
            drop["review"] = {
                "status": "confirmed_experience_leak",
                "reason": "Summary nhắc internship at VNPT SI; VNPT Lowcoder dưới PROJECTS giữ 7 description của experience đã xóa.",
            }
        elif drop["doc"] in ("pdf-004", "pdf-069"):
            drop["review"] = {
                "status": "confirmed_contact_leak",
                "reason": "GitHub bị xóa khỏi nhãn nhưng lặp trong link dự án; chỉ xuất hash.",
            }
        elif drop["doc"] == "pdf-022":
            drop["review"] = {
                "status": "semantic_residual",
                "reason": "Không khớp company/title nguyên chuỗi, nhưng Summary còn nói 3 tháng Java Backend Intern và 3 tháng Engineer Intern; experience rỗng.",
            }
        elif drop["leaks"]:
            drop["review"] = {
                "status": "shared_non_anchor_values",
                "reason": "Công nghệ/vai trò/ngày lặp trong skills hoặc experience; không còn tên dự án đã xóa. Không xác nhận thiếu thực thể từ leaf trùng đơn thuần.",
            }
        else:
            drop["review"] = {"status": "no_literal_residual"}
    new_english = {"v7-pdf-034-v7b-recombine-48", "v7-pdf-122-v7b-recombine-118"}
    inherited = {"v7-pdf-106-v7b-recombine-57"}
    for row in result["recombine"]:
        for hit in row["anchor_candidates"]:
            if hit["section"] == "languages" and normalize(hit["value"]) == "english":
                hit["review"] = "confirmed" if row["id"] in new_english | inherited else "context_or_alias"
            elif not hit["boundary_match"]:
                hit["review"] = "substring_only"
            elif hit["section"] == "experience" and hit["field"] == "company":
                hit["review"] = "homograph_VUs_virtual_users_not_company"
            elif hit["section"] == "experience":
                hit["review"] = "header_objective_education_certificate_or_project_role"
            elif hit["section"] == "personal_projects":
                hit["review"] = "generic_product_or_feature_not_additional_project"
            else:
                hit["review"] = "country_product_person_fragment_or_alias"
        row["language_review"] = {
            name: ("confirmed_new_cross_section" if row["id"] in new_english
                   else "confirmed_inherited" if row["id"] in inherited
                   else "certificate_policy") if name == "English"
            else "product_localization_not_proficiency"
            for name in row["missing_languages"]
        }
    result["review_summary"] = {
        "drop_literal_candidate_rows": sum(bool(r["leaks"]) for r in result["drops"]),
        "drop_literal_candidate_leaves": sum(len(r["leaks"]) for r in result["drops"]),
        "drop_status_rows": dict(Counter(r["review"]["status"] for r in result["drops"])),
        "omissions": {
            split: {
                "experience_candidates": sum(r["split"] == split and r["experience_candidate"]
                                             for r in result["omission_candidates"]),
                "confirmed_experience": 0,
                "language_status_cvs": dict(Counter(
                    r["language_review"]["status"] for r in result["omission_candidates"]
                    if r["split"] == split and r["missing_languages"]
                )),
            } for split in ("train", "dev")
        },
        "recombine_changed_sections": dict(Counter(
            r["changed_sections"][0] for r in result["recombine"]
        )),
        "recombine_anchor_candidate_rows": sum(bool(r["anchor_candidates"]) for r in result["recombine"]),
        "recombine_anchor_candidate_hits": sum(len(r["anchor_candidates"]) for r in result["recombine"]),
        "recombine_missing_selected_anchors": sum(len(r["selected_section_anchor_missing"]) for r in result["recombine"]),
        "recombine_donor_leaf_candidate_rows": sum(bool(r["donor_removed_leaf_candidates"]) for r in result["recombine"]),
        "recombine_donor_leaf_candidate_hits": sum(len(r["donor_removed_leaf_candidates"]) for r in result["recombine"]),
        "recombine_new_language_omission_ids": sorted(new_english),
        "recombine_inherited_language_omission_ids": sorted(inherited),
        "review_scope": "All date-count/language omission candidates and unique company/job/project/language anchor contexts reviewed; broad donor skills/contact/date leaf candidates NOT individually adjudicated.",
    }
    return result


def render_markdown(result):
    lines = [
        "# Audit drop/recombine v7-aug2 (N1-2)",
        "",
        "Chỉ đọc dữ liệu đã có, không inference/không can thiệp job eval. Đơn vị là dòng train hoặc CV, không phải người độc lập. "
        "So khớp literal bỏ dấu/hoa thường/khoảng trắng như label_check mở rộng; không fuzzy. "
        "Leaf trùng ≠ thực thể bị thiếu: báo cả ứng viên thô và kết quả đọc rà. Chi tiết, ID, đường dẫn nhãn, SHA256 nguồn trong `drop_audit.json`; dữ liệu cá nhân chỉ lưu hash.",
        "",
        "## 1. Phân bố augmentation",
        "",
        "| Loại | Dòng |",
        "|---|---:|",
    ]
    lines += [f"| {key} | {count} |" for key, count in result["augmentation_counts"].items()]
    lines += [
        "",
        "132 dòng real_aug cũ không có aug_kind: lấy loại từ source, không đếm nhầm thành real.",
        "",
        "| Section bị drop | Dòng |",
        "|---|---:|",
    ]
    counts = result["drop_section_counts"]
    lines += [f"| {key} | {counts.get(key, 0)} |" for key in (
        "personal_info", "personal_projects", "experience", "certificates", "languages", "honours",
    )]
    summary = result["review_summary"]
    lines += [
        "",
        "## 2. Drop rò rỉ",
        "",
        "| Kiểm tra | Kết quả |",
        "|---|---:|",
        f"| Có leaf nhãn đã xóa vẫn khớp text | {summary['drop_literal_candidate_rows']}/34 dòng; {summary['drop_literal_candidate_leaves']} leaf (khử trùng giá trị trong section/dòng) |",
        "| Thiếu experience có company còn hiện rõ | 1/2 drop experience: pdf-173 |",
        "| Rò GitHub còn trong link dự án | 2 dòng: pdf-004, pdf-069 |",
        "| Drop languages | 0; không thể là tác nhân trực tiếp |",
        "",
        "Các ca personal_projects còn leaf đều chỉ lặp công nghệ/vai trò/ngày, **không còn tên dự án**; không coi mọi leaf là nhãn thiếu. "
        "pdf-022 không khớp nguyên company/title nhưng vẫn còn tóm tắt hai giai đoạn thực tập: residual ngữ nghĩa, không đưa vào đếm literal.",
        "",
        "## 3. Nhãn thiếu trong real train/dev — đã đọc rà ca nghi ngờ",
        "",
        "| Split | CV | Experience: nghi ngờ → xác nhận | Languages: nghi ngờ → xác nhận |",
        "|---|---:|---:|---:|",
    ]
    for split, n in (("train", 132), ("dev", 15)):
        stats = summary["omissions"][split]
        statuses = stats["language_status_cvs"]
        lines.append(f"| {split} | {n} | {stats['experience_candidates']} → 0 | {sum(statuses.values())} → {statuses.get('confirmed', 0)} |")
    lines += [
        "",
        "Experience dùng số khoảng thời gian trong heading nhận dạng được (kể cả tháng tiếng Anh). "
        "8 cảnh báo train đều là ngày dự án/học vấn/giải thưởng hoặc ranh giới heading lỗi; **0 xác nhận không có nghĩa toàn tập sạch** "
        "(không bắt mọi heading lạ, khoảng thời gian bị tách dòng/OCR).",
        "",
        "Languages xác nhận: pdf-105, pdf-106 (cùng nội dung summary, 2 CV nhưng không phải 2 bằng chứng độc lập), pdf-191. "
        "Loại 11 train + 2 dev theo quy ước prompt_v7: điểm/chứng chỉ nằm trong certificates, không tự suy English từ TOEIC/IELTS. "
        "Các ca còn lại là sản phẩm/localization, quốc gia công ty, điểm môn học hoặc mục tiêu học thêm; JSON ghi quyết định từng CV.",
        "",
        "## 4. Recombine",
        "",
        "| Kiểm tra | Kết quả |",
        "|---|---:|",
        "| Dòng ghép experience / projects | 62 / 56 = 118 |",
        f"| Ứng viên anchor thô từ từ điển nhãn real train | {summary['recombine_anchor_candidate_rows']} dòng / {summary['recombine_anchor_candidate_hits']} hit |",
        f"| Company/name của section donor không có trong nhãn ghép | {summary['recombine_missing_selected_anchors']} |",
        "| Company thiếu thực sự sau rà anchor | 0 xác nhận |",
        "| Ngoại ngữ thiếu được tạo mới bởi ghép | 2 dòng: recombine-48, recombine-118 (English) |",
        "| Ngoại ngữ thiếu kế thừa base | 1 dòng: recombine-57 (English) |",
        f"| Leaf ngoài section donor khớp nhưng thiếu nhãn cùng section | {summary['recombine_donor_leaf_candidate_rows']} dòng / {summary['recombine_donor_leaf_candidate_hits']} hit, chỉ ứng viên |",
        "",
        "Hai ca mới chép experience pdf-090 có câu làm việc trực tiếp với khách bằng English, nhưng giữ languages=[] của base. "
        "Chinese/Japanese trong cùng block chỉ là localization, không bổ sung nhãn. "
        "Company VUS là “5 VUs” trong benchmark k6; job title thường ở objective/header hoặc vai trò dự án; "
        "Shopping Cart/The Booking System/e-commerce thường là tính năng/mô tả, không phải mục mới. "
        "113 dòng leaf thô chủ yếu skills/công nghệ/ngày/link xuyên section, chưa rà từng leaf nên **không được diễn giải thành 113 lỗi**.",
        "",
        "Donor khôi phục bằng body khớp nguyên văn; vài CV phiên bản trùng body (vd pdf-075/pdf-134), nên JSON lưu nhóm donor ứng viên, không giả nhận provenance duy nhất. "
        "Không phát hiện được tên công ty vốn thiếu trong mọi nhãn nguồn bằng từ điển anchor này.",
        "",
        "## 5. Train so với gold test",
        "",
        "| Tập | CV/dòng | Experience 0/1/≥2 | Exp/CV | Languages 0/1/≥2 | Lang/CV |",
        "|---|---:|---|---:|---|---:|",
    ]
    for name, data in result["distributions"].items():
        exp, lang = data["experience"], data["languages"]
        def bins(stats):
            hist = stats["histogram"]
            return f"{hist.get(0, 0)}/{hist.get(1, 0)}/{stats['multi']}"
        lines.append(f"| {name} | {data['cvs']} | {bins(exp)} | {exp['mean']} | {bins(lang)} | {lang['mean']} |")
    lines += [
        "",
        "| CV lỗi company | Bố cục quan sát trong input text | Train tương tự |",
        "|---|---|---|",
        "| pdf-005: 2 gold → 1 pred | Một WORK EXPERIENCE, 2 công ty + khoảng ngày inline; khá tuyến tính, không cần giả thuyết bảng | 21/132 có ≥2 company khác nhau và một heading experience (vd pdf-014, pdf-037) |",
        "| pdf-038: 5 gold → 1 pred | Một heading, tên công ty/title dài xuống dòng; 4 khoảng ngày cho 5 đơn vị, kỹ năng/English đi ngay sau công ty cuối | 24/132 có ≥2 experience dưới một heading; gồm 21 CV ≥2 company khác nhau |",
        "| pdf-055: 3 gold → 1 pred | Một heading nhưng SKILLS chen giữa công ty đầu và VNG/SHOPEE; tên/ngày bị tách dòng, heuristic chỉ đếm được 0 khoảng ngày | 1/132 đạt proxy ≥2 company khác nhau có SKILLS chen giữa lần nhắc: pdf-150. pdf-095 cũng trộn SKILLS EDUCATION nhưng chỉ 1 company. |",
        "",
        "Các dòng train_aug2 có ≥2 experience tăng lên 145/424 (34,2%), trong khi gold chỉ 5/34 (14,7%); "
        "125/424 có ≥2 experience và một heading. **Không thiếu multi-item nói chung.** "
        "Languages rỗng 252/424 (59,4%) so gold 13/34 (38,2%): độ phủ ngoại ngữ yếu hơn. "
        "Đếm CV thật: 32/132 có ≥2 experience nhưng chỉ 27/132 có ≥2 company khác nhau. "
        "Proxy SKILLS chen giữa dùng tên company trọn trên dòng nên có thể bỏ sót tên xuống dòng. "
        "Đây là bố cục của text đưa vào model; chưa mở PDF gốc nên không khẳng định bảng/hai cột hay số CV có hình học đó.",
        "",
        "## Ví dụ đã rà (9 ca)",
        "",
        "| Ca | Bằng chứng không chứa thông tin cá nhân | Quyết định |",
        "|---|---|---|",
        "| drop pdf-173 | Summary còn VNPT SI; VNPT Lowcoder giữ 7 description, experience=[] | Rò thật, dạy bỏ experience |",
        "| drop pdf-022 | Summary còn hai giai đoạn thực tập, không còn nguyên company/title | Residual ngữ nghĩa; literal checker bỏ lọt |",
        "| drop pdf-202 | Công nghệ lặp ở skills, không còn tên dự án đã drop | Không xác nhận mất dự án |",
        "| train pdf-105/pdf-106 | strong ... English skills, languages=[] | 2 CV thiếu nhãn English, nội dung trùng |",
        "| train pdf-191 | English-Vietnamese translation and interpretation services | Thiếu English, ngoài ngữ cảnh chứng chỉ |",
        "| train pdf-133 | 2 công ty + 3 khoảng thời gian dự án con | Bác bỏ cảnh báo thiếu experience |",
        "| train pdf-160 | English: 620 TOEIC trong CERTIFICATES | Không tính thiếu languages theo prompt v7 |",
        "| recombine-48/-118 | Kinh nghiệm pdf-090 nói giao tiếp khách bằng English; base languages=[] | Rò xuyên section mới |",
        "| recombine-50 | 5 VUs trong benchmark k6 | Không phải công ty VUS |",
        "",
        "## Kết luận và sửa đề xuất (chưa áp dụng)",
        "",
        "- **Drop là nguyên nhân hợp lý nhưng phạm vi nhỏ cho company**: một ca literal rõ + một residual ngữ nghĩa trên 2 dòng drop experience, "
        "không đủ quy kết 7 FN test; không có drop languages. Chưa chứng minh nhân quả huấn luyện.",
        "- **Languages có bằng chứng trực tiếp, mức nhỏ nhưng nhất quán**: 3 CV real thiếu nhãn (2 cùng nội dung), "
        "2 dòng recombine tạo thiếu mới và 1 dòng kế thừa. Ưu tiên làm sạch trước khi tăng augmentation.",
        "- Sửa `_drop`: sau xóa phải kiểm toàn văn với anchor company/job_title/language và evidence span của mục bị xóa; "
        "còn năng lực/công việc thì giữ nhãn phù hợp hoặc từ chối variant, không xóa mọi token công nghệ lặp một cách máy móc. "
        "Thêm regression pdf-173 và summary diễn đạt khác pdf-022.",
        "- Sửa recombine: audit/merge nhãn **xuyên section** từ nội dung thực sự chép (English trong experience, skills trong mô tả); "
        "không merge toàn bộ nhãn donor không được chép. Lưu donor IDs, section và spans để audit chính xác.",
        "- Rà/sửa nhãn English pdf-105/pdf-106/pdf-191 theo một policy thống nhất rồi rebuild augmentation. "
        "Giữ quy tắc certificates ≠ tự suy languages từ tên kỳ thi; đừng sửa 13 ca chứng chỉ thành nhãn ngoại ngữ mù quáng.",
        "- Thêm train đã rà có nhiều công ty/ngày bị tách dòng và section xen kẽ giống pdf-055; "
        "kiểm completeness theo từng employer, không chỉ `ungrounded` một chiều. "
        "Làm ablation train sạch/no-drop/no-recombine với cùng prompt/seed/scorer trên held-out mới; không chép CV test vào train.",
        "",
        "## Chạy lại",
        "",
        "Từ `ai-service/extraction`: `.venv/bin/python -m training.audit_drop_v7 --inspect` (chỉ in JSON); "
        "bỏ `--inspect` để tạo 2 evidence khi chưa tồn tại. Kết quả rà khóa bằng SHA256; đổi nguồn phải đọc rà lại. "
        "Test: `.venv/bin/python -m pytest tests/test_audit_drop_v7.py -q`.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inspect", action="store_true", help="print audit JSON; write nothing")
    args = parser.parse_args()
    result = add_review(audit())
    if args.inspect:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    directory = REPO / "evidence/ft-compare-v7b/diagnosis"
    targets = [directory / "drop_audit.json", directory / "drop_audit.md"]
    if any(path.exists() for path in targets):
        raise SystemExit("Refusing to overwrite existing evidence; use --inspect.")
    directory.mkdir(parents=True, exist_ok=True)
    contents = [json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                render_markdown(result)]
    for path, content in zip(targets, contents):
        with path.open("x", encoding="utf-8") as stream:
            stream.write(content)
    print(json.dumps(result["review_summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
