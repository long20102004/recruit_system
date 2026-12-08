"""Quality-ranked, person-disjoint v8 split; test labels remain UNLOCKED."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import re
import statistics
import subprocess
import unicodedata

from eval.allpdf_dataset import bag, similarity
from training.augment_v7 import HEADINGS
from training.build_dataset_v7 import ROOT, _groups, _person, normalize_label
from training.label_check import schema_errors, ungrounded
from training.synth.compose_v7c import read_jsonl, write_json, write_jsonl

SEED = 20261206
EXCLUDED_DUPLICATES = {"pdf-106": "pdf-105", "pdf-134": "pdf-075"}
NOT_TEST_OCR = ("pdf-075", "pdf-107", "pdf-177", "pdf-178")
FORCED_TRAIN = ("pdf-018", "pdf-019", "pdf-025")
FORMULA = {
    "text": "40 * (.5*readability + .2*(1-broken_line_ratio) + "
            ".2*(1-strange_char_ratio) + .1*pdftotext_bag_similarity)",
    "label": "40 if schema_errors=ungrounded=0 and not manual_fixes/borderline_ocr; else 0",
    "format": "20 * (.5*min(distinct_standard_headings/5,1) + .5*(1-column_mix_proxy))",
    "total": "text + label + format; descending group minimum, then sorted doc IDs; whole groups only",
    "readability_direction": "higher=better; review_log.excluded explicitly calls low scores "
                             "'readability thấp' (pdf-060=.47, pdf-100=.47). "
                             "Original generator not retained in repository.",
    "missing_readability": "old 34 have no readability entry; impute median available score "
                           "(explicit missing flag), never treat missing as zero; other text proxies measured",
    "borderline_policy": "review_log.targeted_review.borderline_ocr is a count, not IDs; "
                         "conservatively flag the lowest 30 readability scores (ties included).",
    "format_limit": "column_mix_proxy detects separated spans in pdftotext -layout, not visual proof; "
                    "human PDF review is required",
}


def quality(text, label, readability, flagged=False, pdf_text=None, layout_text=None):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    broken = sum(len(re.findall(r"\w", s)) <= 3 for s in lines) / max(1, len(lines))
    strange = sum(c == "\ufffd" or unicodedata.category(c) in ("Co", "Cn")
                  or (unicodedata.category(c) == "Cc" and not c.isspace()) for c in text) / max(1, len(text))
    headings = {h.casefold() for values in HEADINGS.values() for h in values}
    recognized = {s.rstrip(":").strip().casefold() for s in lines} & headings
    layout_lines = [s for s in (layout_text or text).splitlines() if s.strip()]
    mixed = min(1, 4 * sum(bool(re.search(r"\S.{3,}\s{4,}\S", s)) for s in layout_lines)
                / max(1, len(layout_lines)))
    agreement = similarity(bag(text), bag(pdf_text)) if pdf_text is not None else 0
    errors, missing = len(schema_errors(label)), len(ungrounded(text, label))
    clean = errors == missing == 0 and not flagged
    text_score = 40 * (.5*readability + .2*(1-broken) + .2*(1-strange) + .1*agreement)
    format_score = 20 * (.5*min(len(recognized)/5, 1) + .5*(1-mixed))
    return dict(total=round(text_score + 40*clean + format_score, 8),
                text_score=text_score, label_score=40*clean, format_score=format_score,
                readability=readability, broken_line_ratio=broken, strange_char_ratio=strange,
                pdftotext_similarity=agreement, standard_headings=len(recognized),
                column_mix_proxy=mixed, schema_errors=errors, ungrounded=missing,
                review_flagged=flagged, clean_label=clean)


def group_people(rows):
    """Union existing groups and verbatim-text contacts, transitively.

    Identifier namespaces prevent phone/name/email collisions. Stable document
    roots make the result independent of input order.
    """
    parents = {r["doc"]: r["doc"] for r in rows}

    def root(doc):
        while parents[doc] != doc:
            parents[doc] = parents[parents[doc]]
            doc = parents[doc]
        return doc

    seen = {}
    for row in sorted(rows, key=lambda r: r["doc"]):
        text = row["input"]
        keys = {("group", str(row["group"]))}
        if "old_group" in row:
            keys.add(("old_group", str(row["old_group"])))
        for phone in re.findall(r"(?<!\w)\+?\d[\d .()\-]{7,}\d(?!\w)", text):
            digits = re.sub(r"\D", "", phone)
            if 9 <= len(digits) <= 15:
                keys.add(("phone", digits[-9:]))
        keys.update(("email", s.casefold()) for s in re.findall(
            r"([\w.+\-]+)@[\w.\-]+\.[a-zA-Z]{2,}", text))
        keys.update(("github", s.casefold()) for s in re.findall(
            r"github\.com/([a-zA-Z0-9][a-zA-Z0-9\-]*)", text, re.I))
        name = row["label"].get("personal_info", {}).get("full_name")
        if name and _person(name):
            keys.add(("name", _person(name)))
        for key in sorted(keys):
            if key in seen:
                a, b = sorted((root(row["doc"]), root(seen[key])))
                parents[b] = a
            else:
                seen[key] = row["doc"]
    for row in rows:
        row["group"] = root(row["doc"])
    return {r["doc"]: r["group"] for r in rows}


def select_split(rows, scores, old_dev, test_size=50, dev_size=15, seed=SEED,
                 excluded_duplicates=(), *, not_test_ocr=(), fixed_dev=None,
                 previous_test=None, eligible_test=None, forced_train=()):
    excluded = set(excluded_duplicates)
    rows = [r for r in rows if r["doc"] not in excluded]
    groups = {}
    for row in rows:
        groups.setdefault(row["group"], []).append(row["doc"])
    ranked = sorted((sorted(g) for g in groups.values()),
                    key=lambda g: (-min(scores[d]["total"] for d in g), g))
    train_only = set(not_test_ocr) | set(forced_train)
    blocked = train_only | set(fixed_dev or ())
    blocked_groups = {r["group"] for r in rows if r["doc"] in blocked}
    train_groups = {r["group"] for r in rows if r["doc"] in train_only}
    if fixed_dev is not None and any(
            r["group"] in train_groups for r in rows if r["doc"] in fixed_dev):
        raise ValueError("Fixed dev conflicts with OCR train groups")
    allowed = None if eligible_test is None else set(eligible_test)
    test = []
    if previous_test is not None:
        for group in ranked:
            if set(group) & set(previous_test) and not set(group) & blocked:
                if not any(r["group"] in blocked_groups for r in rows if r["doc"] in group):
                    test.extend(group)
    if len(test) > test_size:
        raise ValueError("Retained test exceeds target")
    for group in ranked:
        if len(test) == test_size:
            break
        if set(group) & set(test) or any(
                r["group"] in blocked_groups for r in rows if r["doc"] in group):
            continue
        if allowed is not None and not set(group) <= allowed:
            continue
        if len(test) + len(group) <= test_size:
            test.extend(group)
    if len(test) != test_size:
        raise ValueError("Cannot fill test exactly without splitting a person")
    remaining = [g for g in ranked if not set(g) & set(test)]
    preserve_dev = old_dev if fixed_dev is None else set(fixed_dev)
    dev = [d for g in remaining if set(g) & preserve_dev for d in g]
    if len(dev) > dev_size:
        raise ValueError("Preserved dev groups exceed target")
    choices = [g for g in remaining if not set(g) & set(dev)
               and not any(r["group"] in train_groups for r in rows if r["doc"] in g)]
    random.Random(seed).shuffle(choices)
    # Subset-sum fill avoids silently breaking groups when a greedy fill fails.
    options = {0: []}
    for group in choices:
        for size, selected in list(options.items()):
            new = size + len(group)
            if new <= dev_size-len(dev) and new not in options:
                options[new] = selected + group
    if dev_size-len(dev) not in options:
        raise ValueError("Cannot fill dev exactly without splitting a person")
    dev += options[dev_size-len(dev)]
    train = [r["doc"] for r in rows if r["doc"] not in set(test + dev)]
    result = dict(train=sorted(train), dev=sorted(dev), test=sorted(test))
    if excluded:
        result["excluded_duplicates"] = sorted(excluded)
    if not_test_ocr:
        result["not_test_ocr"] = sorted(not_test_ocr)
    return result


def load_real(data, *, excluded_duplicates=None):
    # Every v8 consumer (including synth and builder) shares this exclusion gate.
    # Explicit () permits auditing the original pool without changing v7 data.
    if excluded_duplicates is None:
        split_path = data / "retrain_v8/split.json"
        plan = json.loads(split_path.read_text()) if split_path.exists() else {}
        excluded_duplicates = plan.get("excluded_duplicates", [])
    excluded = set(excluded_duplicates)
    old_train = read_jsonl(data / "retrain_v7/full/train.jsonl")
    old_dev = read_jsonl(data / "retrain_v7/full/dev.jsonl")
    old_test = read_jsonl(data / "ft_compare/gold_reviewed_unseen_v7conv.jsonl")
    rows = {}
    for r in old_train + old_dev:
        if r["source"] != "real":
            continue
        doc = r["doc"]
        label = json.loads((data / f"labels_v7/out/{doc}.json").read_text())["label"]
        rows[doc] = dict(doc=doc, input=r["input"], label=normalize_label(label),
                         quality=r["quality"], old_group=r["group"])
    for r in old_test:
        label = json.loads(r["output"]) if isinstance(r["output"], str) else r["output"]
        rows[r["id"]] = dict(doc=r["id"], input=r["input"], label=normalize_label(label),
                            quality="reviewed")
    unknown = excluded - rows.keys()
    if unknown:
        raise ValueError(f"Unknown excluded documents: {sorted(unknown)}")
    return ([r for d, r in rows.items() if d not in excluded],
            {r["doc"] for r in old_dev} - excluded,
            {r["id"] for r in old_test} - excluded)


def run(data=ROOT / "data", pdf_dir=ROOT.parents[1] / "dataset/all_pdf"):
    out = data / "retrain_v8"
    if (out / "test50/LOCK.json").exists():
        raise ValueError("Refusing to rewrite a locked split")
    plan = json.loads((out / "split.json").read_text()) if (out / "split.json").exists() else {}
    excluded = sorted(set(plan.get("excluded_duplicates", [])) | EXCLUDED_DUPLICATES.keys())
    rows, old_dev, old_test = load_real(data, excluded_duplicates=excluded)
    previous_gold = {r["id"]: r for r in read_jsonl(out / "test50/gold.jsonl")} if (
        out / "test50/gold.jsonl").exists() else {}
    expected = 181 - len(set(excluded))
    if len(rows) != expected:
        raise ValueError(f"Expected {expected} non-excluded real CVs, got {len(rows)}")
    with (pdf_dir / "mapping.csv").open(encoding="utf-8-sig", newline="") as f:
        people = {int(r["new_number"]): _person(r["person"]) for r in csv.DictReader(f)}
    # Preserve v7 groups, plus all cross-pool person/contact/near-text links.
    _groups(rows, people)
    group_people(rows)
    readability = json.loads((data / "labels_v7/readability.json").read_text())
    review = json.loads((data / "labels_v7/review_log.json").read_text())
    borderline = review.get("targeted_review", {}).get("borderline_ocr", [])
    if isinstance(borderline, int):
        cutoff = sorted(readability.values())[borderline-1] if borderline else -1
        borderline = [d for d, s in readability.items() if s <= cutoff]
    flagged = set(review.get("manual_fixes", {})) | set(borderline)
    score_path = out / "quality_scores.json"
    cached_scores = json.loads(score_path.read_text())["scores"] if score_path.exists() else {}
    scores = {}
    for r in rows:
        if r["doc"] in cached_scores:
            scores[r["doc"]] = dict(cached_scores[r["doc"]], group=r["group"])
            continue
        pdf = pdf_dir / f'{int(r["doc"].split("-")[-1]):03d}.pdf'
        def extract(layout=False):
            result = subprocess.run(["pdftotext", *(["-layout"] if layout else []), str(pdf), "-"],
                                    capture_output=True, text=True, check=True, timeout=30)
            return result.stdout
        scores[r["doc"]] = quality(r["input"], r["label"],
                                    readability.get(r["doc"], statistics.median(readability.values())),
                                    r["doc"] in flagged, extract(), extract(True))
        scores[r["doc"]].update(pdf=str(pdf.resolve()), group=r["group"],
                               readability_imputed=r["doc"] not in readability)
    eligible = {r["doc"] for r in rows
                if r["quality"] == "ok" and scores[r["doc"]]["clean_label"]}
    split = select_split(
        rows, scores, old_dev, excluded_duplicates=excluded, not_test_ocr=NOT_TEST_OCR,
        fixed_dev=plan.get("dev"), previous_test=plan.get("test"), eligible_test=eligible,
        forced_train=FORCED_TRAIN)
    removed = sorted(set(plan.get("test", [])) - set(split["test"]))
    added = sorted(set(split["test"]) - set(plan.get("test", [])))
    split["test_replacements"] = plan.get("test_replacements", []) + (
        [dict(removed=removed, added=added,
              reasons={d: (f"duplicate of {EXCLUDED_DUPLICATES[d]}; excluded from all splits"
                            if d in EXCLUDED_DUPLICATES else
                            "person leakage; whole group forced to train" if d in FORCED_TRAIN else
                            "severe OCR/column mixing; train only")
                       for d in removed},
              selection="next quality-ranked whole-person groups; quality=ok, clean label; fixed dev excluded")]
        if removed or added else [])
    split.update(seed=SEED, formula=FORMULA, groups={r["doc"]: r["group"] for r in rows},
                 old_test=sorted(old_test), newly_test=sorted(set(split["test"])-old_test),
                 old_test_retained=sorted(set(split["test"]) & old_test),
                 replaced_dev=sorted(old_dev & set(split["test"])), review_status="pending")
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "quality_scores.json", dict(formula=FORMULA, scores=scores))
    write_json(out / "split.json", split)
    by_doc = {r["doc"]: r for r in rows}
    test_dir = out / "test50"
    (test_dir / "review").mkdir(parents=True, exist_ok=True)
    gold = [previous_gold[d] if d in previous_gold else
            dict(id=d, input=by_doc[d]["input"],
                 output=json.dumps(by_doc[d]["label"], ensure_ascii=False)) for d in split["test"]]
    write_jsonl(test_dir / "gold.jsonl", gold)
    write_jsonl(test_dir / "cases.jsonl", [dict(id=r["id"], input=r["input"]) for r in gold])
    for folder, suffix in (("labels", ".json"), ("text", ".txt")):
        target = test_dir / "review" / folder
        target.mkdir(parents=True, exist_ok=True)
        for path in target.glob(f"*{suffix}"):
            if path.stem not in split["test"]:
                path.unlink()
        for row in gold:
            path = target / (row["id"] + suffix)
            if folder == "labels":
                label = json.loads(row["output"]) if isinstance(row["output"], str) else row["output"]
                write_json(path, label)
            else:
                path.write_text(row["input"], encoding="utf-8")
    lines = ["# Rà soát test50 — CHƯA KHÓA", "",
             "Đối chiếu từng PDF với `../gold.jsonl` (tìm theo id), đánh dấu sau khi rà. "
             "Không train/chọn checkpoint trên test. Chưa tạo LOCK.json.", "",
             "Test thiên về CV dễ/đẹp, không đại diện bố cục khó; so v7 chỉ trên phần giao test cũ.",
             "Điểm format là proxy, chưa phải xác nhận trực quan không trộn cột.", "",
             "## CV bổ sung cần rà", "",
             ", ".join(sorted({d for change in split["test_replacements"] for d in change["added"]})),
             "Chỉ sao chép gold theo nguồn cũ; chưa sửa nhãn test trong lượt chốt split này.", "",
             "| Rà | Doc | Điểm | PDF gốc | Nguồn gold |", "|---|---|---:|---|---|"]
    for d in split["test"]:
        source = "gold_reviewed_unseen_v7conv" if d in old_test else "labels_v7/out"
        lines.append(f'| [ ] | {d} | {scores[d]["total"]:.4f} | {scores[d]["pdf"]} | {source} |')
    (test_dir / "review/README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    paths = [out / "split.json", out / "quality_scores.json", test_dir / "cases.jsonl",
             test_dir / "gold.jsonl"]
    write_json(out / "manifest_sha256.json", dict(status="provisional_not_a_test_lock",
               sha256={str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}))
    return split


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    result = run()
    print(json.dumps({k: len(result[k]) for k in ("train", "dev", "test", "newly_test")}))
