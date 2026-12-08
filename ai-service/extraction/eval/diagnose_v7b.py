"""Read-only v7b diagnosis; run from ai-service/extraction with python -m eval.diagnose_v7b.

Only writes the four diagnosis artifacts. No inference, network, or background-job access.
--pred name=path is repeatable and replaces the default model set.
CI95 denotes paired CV-bootstrap differences, as in compare_v7 (not marginal CIs).
"""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
from itertools import combinations
import json
from pathlib import Path
import re

from app.postprocess.schema import normalize_profile
from app.postprocess.text_match import find_span, normalize
from eval.compare_models import bootstrap, fmt, load_predictions, values
from eval.dataset import load_split
from eval.metrics import _match_entities_greedy, _match_set, aggregate, score_sample
from eval.variants import VARIANTS, get_kb

FIELDS = ("experience.company", "languages", "certificates", "honours")
PRIMARY = FIELDS[:2]
CATEGORIES = {
    "i": "Lệch quy ước nhãn",
    "ii": "Bỏ sót",
    "iii": "Thừa/bịa, không có căn cứ trong text",
    "iv": "Sai ranh giới/định dạng/nhầm loại trường",
    "v": "Khác",
}
LANG_ALIASES = (
    {"english", "tieng anh", "anh"},
    {"vietnamese", "tieng viet"},
    {"japanese", "tieng nhat"},
    {"korean", "tieng han"},
    {"german", "tieng duc"},
    {"chinese", "tieng trung"},
)
PROGRAMMING = {"python", "dart", "c/c++", "java", "javascript", "html/css", "sql"}
REVIEWED_SHA256 = {
    "base": "e8659f0fe008c445be1168cac2a85afdb07b0f87045d70ef3ab9a0df4e3ddf34",
    "v7aug2": "92f2f8646d902fcf32343c19547e98a20879b565644b378aa609d71bcef0e2c1",
    "gold_reviewed_unseen.jsonl": "59e4d094c99e33722ee0b52d8f125090059ac08723cc047a6a86545abf78ef45",
    "gold_reviewed_unseen_v7conv.jsonl": "ca59b28d56b7d90336f348dfeb43954eb43e06243ad4e0f3c85e4b0105dd0d2f",
    "cases_34.jsonl": "bef693653488e360e425923c535d3f1daa10dde70af75d299c43b2a66d136a5b",
}


def field_items(profile: dict | None, field: str) -> list[str]:
    """Use exactly the profile normalization performed by score_sample."""
    p = normalize_profile(profile)
    if field == "experience.company":
        items = [x.get("company") for x in p["experience"]]
    elif field == "languages":
        items = [x.get("language") for x in p["languages"]]
    else:
        items = p[field]
    return [x for x in items if isinstance(x, str) and normalize(x)]


def match_items(pred: list[str], gold: list[str], field: str) -> dict:
    """Expose unmatched items using the scorer's actual matchers, not new thresholds."""
    if field == "experience.company":
        tp, fp, fn, pairs = _match_entities_greedy(pred, gold, threshold=90.0)
        pi, gi = {p for p, _, _ in pairs}, {g for _, g, _ in pairs}
        false_p = [(i, x) for i, x in enumerate(pred) if i not in pi]
        false_n = [(i, x) for i, x in enumerate(gold) if i not in gi]
    else:
        counts = _match_set(pred, gold)
        tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
        # The scorer deduplicates normalized set members, including repeated languages.
        pmap, gmap = {}, {}
        for i, x in enumerate(pred):
            pmap.setdefault(normalize(x), (i, x))
        for i, x in enumerate(gold):
            gmap.setdefault(normalize(x), (i, x))
        pairs = [(pmap[k][0], gmap[k][0], 100.0) for k in sorted(pmap.keys() & gmap.keys())]
        false_p = [pmap[k] for k in sorted(pmap.keys() - gmap.keys())]
        false_n = [gmap[k] for k in sorted(gmap.keys() - pmap.keys())]
    return {"tp": tp, "fp": fp, "fn": fn, "pairs": pairs, "FP": false_p, "FN": false_n}


def classify_error(
    field: str, kind: str, value: str, *, cv_text: str,
    opposite: list[str], convention_supported: bool = False,
) -> tuple[str, str]:
    """Heuristic cause only: never changes TP/FP/FN or matching.

    Absence of a span is evidence of ungrounded output, not proof of fabrication.
    Main-field case decisions below are manually reviewed against the source CV.
    """
    n = normalize(value)
    if convention_supported:
        return "i", "Đối chiếu assignment v7conv: FP được khớp hoặc mục FN đã bị bỏ khỏi nhãn."
    if field == "languages":
        if any(n in group and any(normalize(x) in group for x in opposite)
               for group in LANG_ALIASES):
            return "i", "Cùng ngoại ngữ nhưng khác cách gọi Việt/Anh; scorer so tập chính xác."
        if n in PROGRAMMING or n == "lam viec nhom":
            return "iv", "Ngôn ngữ lập trình/kỹ năng mềm bị đưa vào ngoại ngữ."
    if field == "experience.company" and "/" in value:
        parts = [normalize(x) for x in value.split("/") if normalize(x)]
        if any(normalize(x) in parts for x in opposite):
            return "i", "Tên đơn vị đầy đủ so với tên ngắn; dấu / khiến token_set không khớp."
    if kind == "FN":
        return "ii", "Không có mục dự đoán khớp nhãn."
    if find_span(value, cv_text) is None:
        return "iii", "Không tìm được span bằng hàm grounding hiện có; cần xét ngữ nghĩa."
    if field == "experience.company":
        return "iv", "Có text nhưng không khớp công ty trong nhãn: nghi nhầm loại/ranh giới."
    return "v", "Có căn cứ text nhưng không có trong nhãn; chưa tự kết luận quy ước."


def manual_review(case: str, field: str, kind: str, value: str,
                  category: str, reason: str) -> tuple[str, str]:
    """Audited decisions for EVERY base/v7aug2 main-field error on the 34-CV run.

    Reviewed against CV text, old/v7conv labels, raw and postprocessed profiles.
    These are explanations, NOT corrections to gold or predictions. Cases are IDs
    only, so no names/contact details are embedded in this module or Markdown.
    """
    if field == "experience.company":
        if case == "pdf-119" and kind == "FN":
            return "i", "FPT University là dự án học tập; v7conv bỏ experience, B loại đúng loại."
        if case == "pdf-125":
            return "i", "Inseclab so với Inseclab/ University of Information Technology: cùng đơn vị, tên ngắn không qua matcher."
        if case == "pdf-038" and (kind == "FP" or "Computing" in value):
            return "iv", "Company dính ', Thực Tập Sinh'; dấu phẩy làm token_set=87,805 < 90; B tách được."
        if kind == "FN":
            return "ii", "Có công ty trong khối kinh nghiệm CV, v7aug2 chỉ lấy công ty đầu; B không sinh thêm."
        if case == "pdf-007":
            return "iii", "Tên dạng cá nhân không có span đúng trong CV, bị sinh nhầm thành company; không đưa tên vào Markdown."
        if case in {"pdf-006", "pdf-027"}:
            return "iv", "Đã rà: tiêu đề vị trí ứng tuyển, không phải tên công ty."
        if case in {"pdf-011", "pdf-024", "pdf-153"} or (
                case == "pdf-061" and "Academy" in value):
            return "iv", "Đã rà: cơ sở đào tạo bị đưa vào kinh nghiệm, không có việc làm tương ứng."
        if case in {"pdf-020", "pdf-030"}:
            return "iv", "Đã rà: địa chỉ liên hệ bị đưa vào company."
        return "iv", "Đã rà: tên dự án trong CV bị đưa vào company, không phải việc làm tại công ty."
    n = normalize(value)
    if case == "pdf-007" and kind == "FN":
        return "i", "Nhãn cũ suy English từ TOEIC 815; không có tên ngoại ngữ tường minh, v7conv bỏ."
    if case == "pdf-030" and kind == "FP":
        return "i", "CV ghi Good English reading; nhãn cũ bỏ sót, v7conv thêm English."
    if case in {"pdf-032", "pdf-040", "pdf-064"} and kind == "FP" and n == "english":
        return "i", ({
            "pdf-032": "TOEIC Academic 665 hỗ trợ suy ra English, nhưng cả hai nhãn để rỗng.",
            "pdf-040": "CV ghi English: Aptis General B1, nhưng cả hai nhãn để rỗng; lỗi nhãn còn lại.",
            "pdf-064": "TOEIC 930 LR hỗ trợ suy ra English, nhưng cả hai nhãn để rỗng; B loại suy diễn này.",
        }[case])
    if case in {"pdf-061", "pdf-141"} and kind == "FP" and n == "vietnamese":
        return "iv", "Vietnamese xuất hiện trong mô tả dữ liệu/nhãn hàng, không phải năng lực ngoại ngữ."
    if case == "pdf-038" and kind == "FP":
        return "iv", "Làm việc nhóm là kỹ năng mềm ngay sau khối Tiếng Anh, không phải ngoại ngữ."
    if case == "pdf-125" and kind == "FP" and n in PROGRAMMING:
        return "iv", "CV ghi Languages dưới TECHNICAL SKILLS; 7 ngôn ngữ lập trình, không phải ngoại ngữ."
    return category, reason


def analyze(samples, new_samples, predictions, profiles) -> dict:
    records = []
    for sample in samples:
        for model in predictions:
            for variant in "AB":
                profile = profiles[variant][model][sample.id]
                for field in FIELDS:
                    pred = field_items(profile, field)
                    gold = field_items(sample.gold, field)
                    newgold = field_items(new_samples[sample.id].gold, field)
                    match = match_items(pred, gold, field)
                    newmatch = match_items(pred, newgold, field)
                    actual = score_sample(profile, sample.gold, sample.cv_text)[field]
                    assert {k: match[k] for k in ("tp", "fp", "fn")} == actual
                    new_matched = {p for p, _, _ in newmatch["pairs"]}
                    retained_gold = {g for _, g, _ in match_items(newgold, gold, field)["pairs"]}
                    errors = []
                    for kind in ("FP", "FN"):
                        for index, value in match[kind]:
                            supported = index in new_matched if kind == "FP" else index not in retained_gold
                            opposite = [x for _, x in match["FN" if kind == "FP" else "FP"]]
                            category, reason = classify_error(
                                field, kind, value, cv_text=sample.cv_text,
                                opposite=opposite, convention_supported=supported,
                            )
                            heuristic = {"category": category, "reason": reason}
                            reviewed = field in PRIMARY and model in ("base", "v7aug2")
                            if reviewed:
                                category, reason = manual_review(sample.id, field, kind, value, category, reason)
                            errors.append({
                                "kind": kind, "index": index, "value": value,
                                "category": category, "reason": reason,
                                "heuristic": heuristic, "manually_reviewed": reviewed,
                                "v7conv_assignment_support": supported,
                                "literal_in_text": normalize(value) in normalize(sample.cv_text),
                                "grounding_span": find_span(value, sample.cv_text),
                            })
                    records.append({
                        "case": sample.id, "model": model, "variant": variant, "field": field,
                        "gold": gold, "gold_v7conv": newgold, "pred": pred,
                        "counts": actual, "counts_v7conv": {k: newmatch[k] for k in ("tp", "fp", "fn")},
                        "matched_pairs": match["pairs"], "errors": errors,
                    })
    lookup = {(r["case"], r["model"], r["variant"], r["field"]): r for r in records}
    transitions = []
    for r in records:
        if r["variant"] != "A":
            continue
        b = lookup[r["case"], r["model"], "B", r["field"]]
        changed = []
        # Track residual error instances, preserving duplicate company FPs.
        # Reuse the scorer's matcher to align A/B error values.
        for kind in ("FP", "FN"):
            ea = [e for e in r["errors"] if e["kind"] == kind]
            eb = [e for e in b["errors"] if e["kind"] == kind]
            alignment = match_items([e["value"] for e in ea], [e["value"] for e in eb], r["field"])
            for state, remaining, source in (("fixed", alignment["FP"], ea),
                                             ("introduced", alignment["FN"], eb)):
                for index, _ in remaining:
                    changed.append({"state": state, **source[index]})
        if changed or r["pred"] != b["pred"]:
            transitions.append({
                "case": r["case"], "model": r["model"], "field": r["field"],
                "A": r["counts"], "B": b["counts"], "changes": changed,
            })
    for t in transitions:
        other = "v7aug2" if t["model"] == "base" else "base"
        for e in t["changes"]:
            if e["state"] != "fixed" or (t["case"], other, "A", t["field"]) not in lookup:
                continue
            a = lookup[t["case"], other, "A", t["field"]]
            b = lookup[t["case"], other, "B", t["field"]]
            def has_error(rec):
                return bool(match_items(
                    [e["value"]], [x["value"] for x in rec["errors"] if x["kind"] == e["kind"]],
                    t["field"],
                )["tp"])
            e["other_model"] = other
            e["other_status"] = ("persists" if has_error(b) else
                                 "also_fixed" if has_error(a) else "already_correct_in_A")
    counts = []
    for model in predictions:
        for variant in "AB":
            for field in FIELDS:
                rr = [r for r in records if (r["model"], r["variant"], r["field"]) == (model, variant, field)]
                if not rr:
                    continue
                c = Counter((e["category"], e["kind"]) for r in rr for e in r["errors"])
                counts.append({
                    "model": model, "variant": variant, "field": field,
                    "tp": sum(r["counts"]["tp"] for r in rr),
                    "fp": sum(r["counts"]["fp"] for r in rr),
                    "fn": sum(r["counts"]["fn"] for r in rr),
                    "categories": {k: {t: c[k, t] for t in ("FP", "FN")} for k in CATEGORIES},
                })
    context = []
    for sample in samples:
        for model, predictions_by_id in predictions.items():
            rec = predictions_by_id[sample.id]
            raw = normalize_profile(rec.get("data"))
            context.append({
                "case": sample.id, "model": model,
                "metadata": {k: rec.get(k) for k in ("status", "output_tokens", "truncated")},
                "raw_experience_count": len(raw["experience"]),
                "raw_project_names": [p.get("name") for p in raw["personal_projects"]],
            })
    return {"categories": CATEGORIES, "count_unit": "unmatched FP/FN instance, not CV",
            "review": "base/v7aug2 main fields: source-CV manual review; v7aug and certificates/honours: heuristic only.",
            "counts": counts, "records": records, "postprocess_transitions": transitions,
            "model_context": context}


def score_all(golds, predictions, profiles, rounds, seed):
    linker = getattr(get_kb(), "linker", None)
    result = {"seed": seed, "rounds": rounds, "ci_method": "paired CV bootstrap; differences only",
              "sets": {}, "label_changes": {}}
    saved = {}
    for label, samples in golds.items():
        result["sets"][label] = {"n": len(samples), "variants": {}}
        for variant in "AB":
            scores = {m: [score_sample(profiles[variant][m][s.id], s.gold, s.cv_text, linker=linker)
                          for s in samples] for m in predictions}
            saved[label, variant] = scores
            vals = {m: values(ss) for m, ss in scores.items()}
            diffs = {}
            for a, b in combinations(predictions, 2):
                ci = bootstrap(scores[a], scores[b], rounds, seed)
                diffs[f"{b}-{a}"] = {
                    key: {"diff": None if vals[a][key] is None or vals[b][key] is None
                          else vals[b][key] - vals[a][key], "ci95": ci.get(key)}
                    for key in vals[a]
                }
            result["sets"][label]["variants"][variant] = {
                "values": vals, "aggregates": {m: aggregate(ss) for m, ss in scores.items()},
                "diff_ci95": diffs,
            }
    for variant in "AB":
        result["label_changes"][variant] = {}
        for model in predictions:
            a, b = saved["old", variant][model], saved["v7conv", variant][model]
            va, vb = values(a), values(b)
            ci = bootstrap(a, b, rounds, seed)
            result["label_changes"][variant][model] = {
                k: {"diff": None if va[k] is None or vb[k] is None else vb[k] - va[k],
                    "ci95": ci.get(k)} for k in va
            }
    return result


def verify_report(result, report: Path):
    """Compare every rounded point metric for A/B, not only the two headline fields."""
    checks, mismatches = 0, []
    variant = None
    if not report.exists():
        return {"status": "unavailable", "path": str(report)}
    for line in report.read_text().splitlines():
        if "biến thể A)" in line:
            variant = "A"
        if "biến thể B)" in line:
            variant = "B"
        cells = [c.strip() for c in line.split("|")[1:-1]]
        if variant and len(cells) == 4:
            for model, expected in zip(("base", "v7aug", "v7aug2"), cells[1:]):
                vals = result["sets"]["old"]["variants"][variant]["values"].get(model, {})
                if cells[0] in vals and "[" not in expected:
                    checks += 1
                    actual = fmt(vals[cells[0]])
                    if expected != actual:
                        mismatches.append({"variant": variant, "model": model, "metric": cells[0],
                                           "expected": expected, "actual": actual})
    return {"status": ("not_comparable" if not checks else "mismatch" if mismatches else "match"),
            "checked_rounded_point_values": checks, "mismatches": mismatches, "path": str(report)}


def scores_markdown(result):
    md = ["# Chấm nhãn cũ và v7conv", "",
          f"- Bootstrap ghép cặp theo CV, {result['rounds']} vòng, seed {result['seed']}; CI95 cho **chênh lệch**.",
          "- Cùng predictions/text cho hai nhãn; A/B dùng nguyên VARIANTS và score_sample/get_kb.",
          f"- Đối chiếu report cũ: `{result['report_validation']}`.", ""]
    for label, block in result["sets"].items():
        for variant, data in block["variants"].items():
            models = list(data["values"])
            md += [f"## {label}, {variant} (n={block['n']})", "",
                   "| Chỉ số | " + " | ".join(models) + " |",
                   "|---|" + "---:|" * len(models)]
            for key in data["values"][models[0]]:
                md.append(f"| {key} | " + " | ".join(fmt(data["values"][m][key]) for m in models) + " |")
            md += ["", "| Chênh lệch | Chỉ số | Δ | CI95 |", "|---|---|---:|---|"]
            for pair, metrics in data["diff_ci95"].items():
                for key, entry in metrics.items():
                    lo, hi = entry["ci95"] or (None, None)
                    md.append(f"| {pair} | {key} | {fmt(entry['diff'])} | [{fmt(lo)}; {fmt(hi)}] |")
            md.append("")
    md += ["## Ảnh hưởng thay nhãn (v7conv − cũ)", "",
           "| Biến thể | Model | Trường | Δ F1 | CI95 |", "|---|---|---|---:|---|"]
    for variant, models in result["label_changes"].items():
        for model, metrics in models.items():
            for field in FIELDS:
                e = metrics[f"{field} F1"]
                lo, hi = e["ci95"] or (None, None)
                md.append(f"| {variant} | {model} | {field} | {fmt(e['diff'])} | [{fmt(lo)}; {fmt(hi)}] |")
    return "\n".join(md) + "\n"


def safe_value(value, samples):
    """Do not put any candidate name, email or phone in Markdown examples."""
    text = str(value)
    for sample in samples:
        info = sample.gold.get("personal_info", {})
        for key in ("full_name", "email", "phone"):
            raw = info.get(key)
            if raw and normalize(str(raw)) in normalize(text):
                return "[ẩn dữ liệu cá nhân]"
    text = re.sub(r"[\w.+-]+@[\w.-]+\.\w+", "[EMAIL]", text)
    text = re.sub(r"(?<!\d)(?:\+?\d[\s().-]*){9,}(?!\d)", "[SĐT]", text)
    return text.replace("|", "\\|").replace("\n", " ")


def errors_markdown(analysis, scores, samples):
    md = ["# Chẩn đoán v7b — 34 CV", "",
          "- Chỉ đọc dữ liệu đã có; không chạy suy luận hay đụng hai job nền.",
          "- Đơn vị đếm là **FP/FN**, không phải CV; một tên sai có thể tạo cả FP và FN.",
          "- Company: greedy token_set_ratio ≥90, 1–1; các trường còn lại: tập chuỗi normalize chính xác.",
          "- Toàn bộ lỗi base/v7aug2 của hai trường chính đã đọc rà với CV; v7aug và certificates/honours chỉ heuristic.",
          "- Phân loại nguyên nhân không đổi kết quả scorer. (iii) là không có căn cứ, không khẳng định ý định bịa.",
          "- Chi tiết gold/pred mọi CV, A/B, assignment, phân loại trước/sau rà và chuyển tiếp: `error_analysis.json`.",
          "- Không tạo bộ spec mới: đây là chẩn đoán chỉ đọc, giữ phạm vi bốn artifacts và hai file mã/test.", "",
          "## Đếm lỗi theo loại", "",
          "i: quy ước; ii: sót; iii: thừa không căn cứ; iv: ranh giới/định dạng/nhầm trường; v: khác.",
          "Mỗi ô loại là **FP/FN**.", "",
          "| Model | Trường | Biến thể | TP | FP | FN | i | ii | iii | iv | v |",
          "|---|---|---|---:|---:|---:|---|---|---|---|---|"]
    for c in analysis["counts"]:
        cells = [f"{c['categories'][k]['FP']}/{c['categories'][k]['FN']}" for k in CATEGORIES]
        md.append(f"| {c['model']} | {c['field']} | {c['variant']} | {c['tp']} | {c['fp']} | {c['fn']} | "
                  + " | ".join(cells) + " |")
    md += ["", "## Hậu kiểm A → B", "",
           "| Model | Trường | FP giảm | FN giảm (âm = tăng) | Sửa, model kia vẫn lỗi | Sửa, model kia vốn đúng A | Cùng sửa |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for model in ("base", "v7aug2"):
        for field in PRIMARY:
            cc = {c["variant"]: c for c in analysis["counts"] if c["model"] == model and c["field"] == field}
            if not cc:
                continue
            states = Counter(e.get("other_status") for t in analysis["postprocess_transitions"]
                             if t["model"] == model and t["field"] == field
                             for e in t["changes"] if e["state"] == "fixed")
            md.append(f"| {model} | {field} | {cc['A']['fp']-cc['B']['fp']} | {cc['A']['fn']-cc['B']['fn']} | "
                      f"{states['persists']} | {states['already_correct_in_A']} | {states['also_fixed']} |")
    md += ["",
           "- Các số cột “sửa” đếm lỗi FP/FN riêng: sửa ranh giới Computing ở pdf-038 giải quyết **1 FP + 1 FN**.",
           "- Chỉ base sửa được 2 FP company tại pdf-012 (Fpoly Library, Fiora); v7aug2 thiếu tên dự án tương ứng ở personal_projects nên B không nhận ra để chuyển loại.",
           "- Ngược lại v7aug2 sửa 1 FP + 1 FN Computing tại pdf-038; base vốn khớp đúng company này ở A.",
           "- B tạo FN company FPT University tại pdf-119 cho **cả hai** model (v7conv xác nhận đây là dự án học tập). B còn tạo FN English tại pdf-007 riêng base theo nhãn cũ.",
           "- 32 FP languages được B bỏ khỏi base đều không còn lỗi tương ứng ở v7aug2 từ A; không được diễn giải là 32 lỗi v7aug2 mà B không sửa.", ""]
    examples = {
        "experience.company": ("pdf-005", "pdf-038", "pdf-055", "pdf-125", "pdf-012", "pdf-064", "pdf-119", "pdf-072"),
        "languages": ("pdf-125", "pdf-038", "pdf-112", "pdf-055", "pdf-007", "pdf-030", "pdf-011", "pdf-040", "pdf-061"),
    }
    for field, cases in examples.items():
        md += ["", f"## Ví dụ — {field}", "",
               "| CV | Model | A → B (TP/FP/FN) | Gold cũ | Pred A → B | Nhận xét |", "|---|---|---|---|---|---|"]
        for case in cases:
            model = ("base" if case in {"pdf-064", "pdf-072", "pdf-040", "pdf-061", "pdf-011"} else "v7aug2")
            rows = {r["variant"]: r for r in analysis["records"]
                    if (r["case"], r["model"], r["field"]) == (case, model, field)}
            if not rows:
                continue
            a, b = rows["A"], rows["B"]
            comments = list(dict.fromkeys(e["reason"] for r in (a, b) for e in r["errors"]))
            counts = lambda r: "/".join(str(r["counts"][k]) for k in ("tp", "fp", "fn"))
            vals = lambda v: safe_value(json.dumps(v, ensure_ascii=False), samples)
            md.append(f"| {case} | {model} | {counts(a)} → {counts(b)} | {vals(a['gold'])} | "
                      f"{vals(a['pred'])} → {vals(b['pred'])} | {safe_value('; '.join(comments), samples)} |")
    md += ["", "## Số liệu và nhận định", "",
           "| Nhãn | Biến thể | Trường | base | v7aug | v7aug2 | v7aug2 − base [CI95] |",
           "|---|---|---|---:|---:|---:|---|"]
    for label, block in scores["sets"].items():
        for variant, data in block["variants"].items():
            for field in PRIMARY:
                key = f"{field} F1"
                vs = [fmt(data["values"].get(m, {}).get(key)) for m in ("base", "v7aug", "v7aug2")]
                e = data["diff_ci95"].get("v7aug2-base", {}).get(key, {})
                lo, hi = e.get("ci95") or (None, None)
                md.append(f"| {label} | {variant} | {field} | " + " | ".join(vs)
                          + f" | {fmt(e.get('diff'))} [{fmt(lo)}; {fmt(hi)}] |")
    md += ["",
           "**Nguyên nhân chính (B, nhãn cũ):**",
           "",
           "1. **Company: giảm recall do chỉ lấy công ty đầu.** v7aug2 có 18 TP/3 FP/9 FN, base 26/6/1. "
           "7/9 FN v7aug2 là bỏ sót thật ở đúng 3 CV: pdf-005 (1), pdf-038 (4), pdf-055 (2); "
           "base lấy đủ cả 7. v7aug cũng chỉ có một experience ở cả 3 CV này. "
           "Precision v7aug2 tốt hơn base (0,857 so 0,812), nhưng recall thấp hơn (0,667 so 0,963).",
           "2. **Company: quy ước chỉ là phần phụ.** 1 FP + 1 FN do tên ngắn Inseclab; 1 FN do "
           "FPT University trong gold cũ. Còn 2 FP là dự án Fpoly Library/Fiora. "
           "B loại 26/32 FP company của base nhưng chỉ sửa ranh giới Computing cho v7aug2; không phục hồi 7 công ty thiếu.",
           "3. **Languages: nhầm loại trường + bỏ sót.** 8/9 FP v7aug2 là 7 ngôn ngữ lập trình tại pdf-125 "
           "và “Làm việc nhóm” tại pdf-038; 5/6 FN là ngoại ngữ ghi rõ ở pdf-011 (1), pdf-055 (1), "
           "pdf-112 (2), pdf-157 (1). Hai lỗi quy ước còn lại: English pdf-030 (FP), pdf-007 (FN). "
           "B không sửa lỗi languages nào của v7aug2.",
           "4. **Tương tác hậu kiểm làm đảo thứ hạng A → B.** Base company tăng 0,628 → 0,881 và languages "
           "0,556 → 0,842; v7aug2 chỉ tăng company 0,735 → 0,750, languages giữ 0,727. "
           "`app/postprocess/grounding.py:81–127` chấp nhận language/note xuất hiện trong CV trước khi kiểm tra nhóm alias; "
           "vì vậy Python và Làm việc nhóm vẫn qua B. Company được sửa/chuyển sang dự án dựa trên tên và cấu trúc "
           "`personal_projects` (`experience_fix.py:35–87`, `cleanup.py:140–176`), không sinh công ty thiếu.",
           "5. **Đổi nhãn hiện tại không giải thích được khoảng cách.** Với v7conv, B company base/v7aug2 "
           "= 0,897/0,766 (Δ −0,131); languages = 0,877/0,764 (Δ −0,114), gần nguyên khoảng cách cũ. "
           "v7conv vẫn chưa giải quyết alias English/Tiếng Anh, tên ngắn Inseclab, và các nhãn ngoại ngữ rỗng "
           "ở pdf-032/pdf-040/pdf-064. Chưa thể coi v7conv là gold hoàn toàn sạch.",
           "",
           "- Kiểm tra metadata của 3 CV mất company: v7aug2 xuất 531/1302/693 tokens, đều dưới max_new_tokens=4096 "
           "của run; không có cờ truncated được ghi cho các CV này. Không có bằng chứng lỗi do chạm giới hạn token. "
           "Đây là quan sát đầu ra, chưa chứng minh nguyên nhân huấn luyện (prompt, augmentation hay loss)."]
    md += ["", "## Khả năng tái chạy", "",
           "```bash",
           ".venv/bin/python -m eval.diagnose_v7b --mode scores \\",
           "  --pred base=data/ft_compare/run_v7b/base/all_pdf/predictions.jsonl \\",
           "  --pred v7aug=data/ft_compare/run_v7b/v7aug/all_pdf/predictions.jsonl \\",
           "  --pred v7aug2=data/ft_compare/run_v7b/v7aug2/all_pdf/predictions.jsonl \\",
           "  --pred base_v7prompt=data/ft_compare/diag_v7b/base_v7prompt/all_pdf/predictions.jsonl \\",
           "  --pred base_v4prompt_cpu=data/ft_compare/diag_v7b/base_v4prompt_cpu/all_pdf/predictions.jsonl",
           "```",
           "",
           "- Chạy từ `ai-service/extraction`; thêm model chỉ sau khi job hoàn tất. Thiếu CV/status không hợp lệ được báo, không âm thầm chấm tập con.",
           "- Chưa tách hiệu ứng prompt v4/v7 và GPU/CPU; không thể quy kết chênh lệch hiện tại riêng cho fine-tune.",
           "- CI95 của hai chênh lệch B cũ đều chứa 0; 34 CV chưa đủ kết luận model thua có ý nghĩa thống kê.",
           f"- Đối chiếu report: {scores['report_validation']['status']}, "
           f"{scores['report_validation'].get('checked_rounded_point_values', 0)} giá trị điểm làm tròn.",
           "- Phân loại thủ công khóa SHA256 nguồn base/v7aug2 và hai gold/cases đã rà; muốn thay hai nguồn này dùng chế độ scores, không giả nhận đã rà.", ""]
    return "\n".join(md)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pred", action="append", default=[], metavar="NAME=PATH")
    ap.add_argument("--data", type=Path, default=Path("data/ft_compare"))
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[3] / "evidence/ft-compare-v7b/diagnosis")
    ap.add_argument("--mode", choices=("all", "scores", "errors"), default="all")
    ap.add_argument("--rounds", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261130)
    args = ap.parse_args()
    if args.rounds < 1:
        ap.error("--rounds must be positive")
    paths = {}
    for spec in args.pred:
        name, sep, path = spec.partition("=")
        if not sep or not name or not path or name in paths:
            ap.error("--pred requires unique NAME=PATH")
        paths[name] = Path(path)
    if not paths:
        paths = {m: args.data / "run_v7b" / m / "all_pdf/predictions.jsonl"
                 for m in ("base", "v7aug", "v7aug2")}
    golds = {"old": load_split(args.data / "gold_reviewed_unseen.jsonl"),
             "v7conv": load_split(args.data / "gold_reviewed_unseen_v7conv.jsonl")}
    old = {s.id: s for s in golds["old"]}
    new = {s.id: s for s in golds["v7conv"]}
    cases = load_predictions(args.data / "cases_34.jsonl")
    if not old or len(old) != len(golds["old"]) or len(new) != len(golds["v7conv"]):
        ap.error("Empty or duplicate gold IDs")
    if old.keys() != new.keys() or old.keys() != cases.keys():
        ap.error("Gold/cases ID sets differ")
    if any(s.cv_text != new[s.id].cv_text or s.cv_text != cases[s.id]["input"] for s in old.values()):
        ap.error("Gold/cases CV text differs")
    golds["v7conv"] = [new[s.id] for s in golds["old"]]
    predictions = {m: load_predictions(p) for m, p in paths.items()}
    for m, path in paths.items():
        row_count = sum(bool(line.strip()) for line in path.read_text().splitlines())
        if row_count != len(predictions[m]):
            ap.error(f"{m}: duplicate prediction IDs")
    for m, records in predictions.items():
        if old.keys() != records.keys():
            ap.error(f"{m}: prediction IDs differ from gold (missing={len(old.keys()-records.keys())}, extra={len(records.keys()-old.keys())})")
        if any(not isinstance(r.get("status"), int) for r in records.values()):
            ap.error(f"{m}: missing/invalid status")
    profiles = {v: {m: {s.id: VARIANTS[v](deepcopy(records[s.id].get("data")), s.cv_text)
                       if records[s.id]["status"] == 200 else None
                       for s in golds["old"]} for m, records in predictions.items()} for v in "AB"}
    provenance = {m: {"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                  for m, p in paths.items()}
    data_sources = {name: hashlib.sha256((args.data / name).read_bytes()).hexdigest()
                    for name in ("gold_reviewed_unseen.jsonl", "gold_reviewed_unseen_v7conv.jsonl", "cases_34.jsonl")}
    if args.mode != "scores":
        if not {"base", "v7aug2"} <= predictions.keys():
            ap.error("Error analysis requires --pred base=... and --pred v7aug2=...")
        for name, digest in {**data_sources, **{m: provenance[m]["sha256"] for m in ("base", "v7aug2")}}.items():
            if digest != REVIEWED_SHA256[name]:
                ap.error(f"{name}: manual review applies only to original reviewed inputs; use --mode scores")
    args.out.mkdir(parents=True, exist_ok=True)
    if args.mode != "errors":
        scores = score_all(golds, predictions, profiles, args.rounds, args.seed)
        scores["sources"] = provenance
        scores["data_sha256"] = data_sources
        scores["report_validation"] = verify_report(scores, args.out.parent / "report.md")
        (args.out / "scores_oldgold_vs_v7conv.json").write_text(json.dumps(scores, ensure_ascii=False, indent=2) + "\n")
        (args.out / "scores_oldgold_vs_v7conv.md").write_text(scores_markdown(scores))
        print("Report validation:", scores["report_validation"])
    if args.mode != "scores":
        analysis = analyze(golds["old"], new, predictions, profiles)
        analysis["sources"] = provenance
        analysis["data_sha256"] = data_sources
        if args.mode == "errors":
            scores = json.loads((args.out / "scores_oldgold_vs_v7conv.json").read_text())
            if scores["sources"] != provenance or scores["data_sha256"] != data_sources:
                ap.error("Saved scores have different input sources; run --mode all")
        (args.out / "error_analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n")
        (args.out / "error_analysis.md").write_text(errors_markdown(analysis, scores, golds["old"]))
        print("Analysis records:", len(analysis["records"]))


if __name__ == "__main__":
    main()
