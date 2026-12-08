"""Compose/render/extract train-only v8 CVs with existing v7c primitives."""
from collections import Counter
from copy import deepcopy
import html
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile

from training.label_check import schema_errors, ungrounded
from training.synth.compose_v7c import (
    ROOT, audit_profiles, compose, load_sources, non_overlapping, write_json, write_jsonl,
)
from training.synth.extract_v7c import assess, dump_text, render_record, summarize
from training.synth.render import render_html

TARGETS = dict(multi_exp_interleaved=35, wrapped=25, languages=35,
               languages_programming_adjacent=15, header_links=10, education_multi=10)


def v8_html(row):
    rendered = render_html(render_record(row), row["layout"])
    if row["layout"] == "L2":
        # Keep long prose outside the sidebar table: PDFBox otherwise interleaves
        # it with contacts and loses the complete objective during grounding.
        match = re.search(r"<section><h2>Summary</h2>.*?</section>", rendered, re.S)
        if match:
            rendered = rendered.replace(match[0], "", 1).replace(
                "</header>", "</header>" + match[0], 1)
    if "header_links" in row["groups"]:
        info = row["profile"]["personal_info"]
        header = ("<header><h1>" + html.escape(info["full_name"]) + "</h1><p>"
                  + " | ".join(html.escape(info[k]) for k in ("email", "phone", "github_url"))
                  + "</p></header>")
        rendered, count = re.subn(r"<header>.*?</header>", lambda _: header, rendered, count=1, flags=re.S)
        if count != 1:
            raise ValueError("Header not found")
    return rendered


def run(data=ROOT / "data", n=110, seed=20261206, *, compose_only=False):
    out = data / "synth_v8"
    if not compose_only and (out / "rendered.jsonl").exists():
        raise ValueError("Refusing to overwrite existing rendered v8 data")
    sources, labels, source_audit = load_sources(
        data, ROOT.parents[1] / "dataset/all_pdf/mapping.csv", data / "retrain_v8/split.json")
    removed = Counter()
    # Never compose anchorless items which assess() must drop in their entirety.
    # Remaining items are verbatim source items; record this selection explicitly.
    for source in sources.values():
        source["label"] = deepcopy(source["label"])
        for section, anchor in (("education", "school"), ("experience", "company"),
                                ("personal_projects", "name"), ("languages", "language")):
            items = source["label"][section]
            removed[section] += sum(not item[anchor] for item in items)
            source["label"][section] = [item for item in items if item[anchor]]
    source_audit["anchorless_items_not_selected"] = dict(removed)
    languages = Counter(s["lang"] for s in sources.values())
    vi_n = round(n * languages["vi"] / len(sources))
    # Fixed proportions, while serving scarce donors early within each language.
    schedule = ["vi"]*vi_n + ["en"]*(n-vi_n)
    random.Random(seed).shuffle(schedule)
    education_sources = Counter(s["lang"] for s in sources.values()
                                if len(s["label"]["education"]) > 1)
    edu_n = min(12, 4*education_sources["en"], schedule.count("en"))
    for _ in range(edu_n):
        schedule.remove("en")
    schedule = ["en"]*edu_n + schedule
    multi_capacity = {lang: 4*sum(s["lang"] == lang and len(non_overlapping(
        s["label"]["experience"])) >= 2 for s in sources.values()) for lang in languages}
    # Serve scarce multi-experience donors before ordinary frames consume their
    # four-use budget. Keep the exact overall vi/en quota and education prefix.
    multi_vi = min(vi_n, max(0, multi_capacity.get("vi", 0)-2), 35-edu_n)
    prefix = ["en"]*edu_n + ["vi"]*multi_vi + ["en"]*(35-edu_n-multi_vi)
    remaining = list(schedule)
    for lang in prefix:
        remaining.remove(lang)
    schedule = prefix + remaining
    # Composition fails closed on insufficient donors; no new content is invented.
    rows = compose(sources, labels, n, seed,
                   dict(multi_exp_interleaved=35/n, wrapped=25/n, languages=35/n),
                   identity_style="vietnamese", language_schedule=schedule,
                   education_target=edu_n)
    for i, row in enumerate(rows):
        row["id"] = f"s8-{i+1:03d}"
        if i < 12:
            row["groups"].append("header_links")
        if len(row["profile"]["education"]) > 1:
            row["groups"].append("education_multi")
        if row["layout"] in ("I1", "L2") and row["profile"]["languages"] and any(re.search(
                r"\b(python|java|javascript|typescript|c\+\+|c#|sql|php|golang|ruby|kotlin|swift)\b",
                s, re.I) for s in row["profile"]["skills"]):
            # Only I1 (interleaved) and L2 (sidebar) actually place them together.
            row["groups"].append("languages_programming_adjacent")
    audit = audit_profiles(rows, sources, labels)
    if any(v for k, v in audit.items() if k not in ("used_sources", "max_source_use")):
        raise ValueError("Composition audit failed")
    if compose_only:
        return rows
    for folder in ("html", "pdf", "text"):
        (out / folder).mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "profiles.jsonl", rows)
    for row in rows:
        (out / "html" / f'{row["id"]}.html').write_text(v8_html(row), encoding="utf-8")
    with tempfile.TemporaryDirectory(dir=out, prefix="lo-") as tmp:
        profile = (Path(tmp).resolve() / "profile").as_uri()
        for start in range(0, n, 25):
            batch = rows[start:start+25]
            subprocess.run(["soffice", f"-env:UserInstallation={profile}", "--headless",
                            "--convert-to", "pdf", "--outdir", str((out / "pdf").resolve()),
                            *[str((out / "html" / f'{r["id"]}.html').resolve()) for r in batch]],
                           capture_output=True, check=True, timeout=300)
    with tempfile.TemporaryDirectory(dir=out, prefix="dump-") as tmp:
        dump_text(out / "pdf", Path(tmp), "default")
        rendered = []
        for row in rows:
            text = json.loads((Path(tmp) / f'{row["id"]}.json').read_text())["text"]
            (out / "text" / f'{row["id"]}.txt').write_text(text, encoding="utf-8")
            record = assess(row, text)
            if record["status"] == "ok":
                if "education_multi" in row["groups"] and len(record["label"]["education"]) < 2:
                    record["status"] = "rejected:lost_target:education_multi"
                elif "header_links" in row["groups"] and not all(
                        record["label"]["personal_info"][k] for k in ("email", "github_url")):
                    record["status"] = "rejected:lost_target:header_links"
            rendered.append(record)
    write_jsonl(out / "rendered.jsonl", rendered)
    summary = summarize(rendered)
    valid = [r for r in rendered if r["status"] == "ok"]
    shortages = {g: max(0, target-summary["ok_by_group"].get(g, 0)) for g, target in TARGETS.items()}
    summary.update(seed=seed, targets=TARGETS, source_audit=source_audit, composition_audit=audit,
                   source_languages=dict(languages), requested_languages=dict(Counter(schedule)),
                   multi_donor_capacity=multi_capacity, shortages=shortages,
                   composed_by_group=dict(Counter(g for r in rows for g in r["groups"])),
                   extractor_mode="default", human_pdf_review="pending",
                   source_language_note="Exact rounded vi/en source proportions before rendering; rejection can change final ratio",
                   final_label_check=dict(schema_errors=sum(len(schema_errors(r["label"])) for r in valid),
                                          ungrounded=sum(len(ungrounded(r["input"], r["label"])) for r in valid)))
    summary["success_criteria"] = {
        "SC-001": 90 <= len(valid) <= 110 and all(
            summary["ok_by_group"].get(g, 0) >= target*.9 for g, target in TARGETS.items()),
        "SC-002": not any(v for k, v in audit.items() if k not in ("used_sources", "max_source_use")),
        "SC-003": not any(summary["final_label_check"].values()) and summary["rejection_rate"] <= .15,
    }
    write_json(out / "summary.json", summary)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
