"""Render v7c with LibreOffice, extract offline with PdfTextExtractor, and audit."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from training.label_check import schema_errors, ungrounded
from training.synth.compose_v7c import (
    ROOT, audit_profiles, load_sources, read_jsonl, write_json, write_jsonl,
)
from training.synth.render import ground_label, render_html


def render_record(row: dict) -> dict:
    """Renderer metadata is deliberately empty rather than copied from a real CV."""
    return dict(row, level="middle", role="", extras=dict(
        headline=None, address=None, dob=None, linkedin=None, interests=[],
        skill_groups=[{"group": "Technical skills", "items": row["profile"]["skills"]}]
        if row["profile"]["skills"] else []))


def assess(row: dict, text: str) -> dict:
    original = row["profile"]
    label, _ = ground_label(original, text)
    dropped = Counter()
    # The shared renderer matcher allows accent/fuzzy matches but cannot join a
    # wrapped "03/\\n2021". Reconcile it against v7's stricter whitespace/bullet
    # contract: retain only exact source values, including legitimately wrapped
    # dates, and count FINAL removed leaves rather than intermediate decisions.
    def exists(value):
        return value is not None and not ungrounded(text, {"value": value})

    def reconcile(value, candidate, path, force=False):
        if isinstance(value, dict):
            candidate = candidate if isinstance(candidate, dict) else {}
            return {k: reconcile(v, candidate.get(k), f"{path}.{k}" if path else k, force)
                    for k, v in value.items()}
        if isinstance(value, list):
            candidate = candidate if isinstance(candidate, list) else []
            return [kept for i, v in enumerate(value)
                    if (kept := reconcile(v, candidate[i] if i < len(candidate) else None, path, force)) is not None]
        if value is not None and (force or not exists(value)):
            dropped[path] += 1
            return None
        return value

    item_sections = {"education": "school", "experience": "company",
                     "personal_projects": "name", "languages": "language"}
    label = {section: reconcile(value, label.get(section), section)
             for section, value in original.items() if section not in item_sections}
    # Missing anchors discard entire records, including any coincidental short
    # values that happened to match another section.
    for section, anchor in item_sections.items():
        kept = []
        for item in original[section]:
            if not exists(item[anchor]):
                reconcile(item, {}, section, force=True)
            else:
                kept.append(reconcile(item, {}, section))
        label[section] = kept
    label = {section: label[section] for section in original}
    dropped = +dropped
    reason = None
    if not text.strip():
        reason = "empty_text"
    elif schema_errors(original) or schema_errors(label):
        reason = "schema"
    else:
        for section, value in original.items():
            if value and (not label[section] or (
                    isinstance(label[section], dict) and not any(label[section].values()))):
                reason = f"lost_section:{section}"
                break
        if reason is None and ungrounded(text, label):
            reason = "ungrounded"
        if reason is None and "multi_exp_interleaved" in row.get("groups", []) and len(label["experience"]) < 2:
            reason = "lost_target:multi_exp_interleaved"
        if reason is None and "languages" in row.get("groups", []) and not label["languages"]:
            reason = "lost_target:languages"
    return dict(id=row["id"], layout=row["layout"], groups=row.get("groups", []),
                input=text, label=label, dropped=dict(dropped),
                status="rejected:" + reason if reason else "ok")


def summarize(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["status"] == "ok"]
    fields, layouts = Counter(), {}
    for row in rows:
        fields.update(row["dropped"])
        layouts.setdefault(row["layout"], Counter()).update(row["dropped"])
    return dict(rendered=len(rows), ok=len(ok), rejected=len(rows)-len(ok),
                rejection_rate=(len(rows)-len(ok))/max(1, len(rows)),
                rejected_by_reason=dict(Counter(r["status"].removeprefix("rejected:")
                                               for r in rows if r["status"] != "ok")),
                ok_by_group=dict(Counter(g for r in ok for g in r["groups"])),
                ok_by_layout=dict(Counter(r["layout"] for r in ok)),
                dropped_values_by_field=dict(fields),
                dropped_values_by_layout={k: dict(v) for k, v in layouts.items()},
                dropped_values_total=sum(fields.values()))


def dump_text(pdf_dir: Path, out_dir: Path, mode: str) -> None:
    if mode not in ("default", "legacy"):
        raise ValueError("Unknown extractor mode")
    command = ["mvn", "-q", "-pl", "recruitment-service", "test",
               "-Dtest=PdfTextDumpRunner", "-Dsurefire.failIfNoSpecifiedTests=false",
               f"-Dpdf.dir={pdf_dir.resolve()}", f"-Dout.dir={out_dir.resolve()}"]
    if mode == "legacy":
        command.append("-Dmode=legacy")
    # Never relay Maven/PDF logs: some PDF libraries log document content.
    try:
        subprocess.run(command, cwd=ROOT.parents[1] / "backend", check=True,
                       capture_output=True, timeout=300)
    except (subprocess.SubprocessError, OSError):
        raise RuntimeError("PdfTextDumpRunner failed (logs suppressed for privacy)") from None


def render_pdfs(rows: list[dict], synth: Path) -> None:
    if not shutil.which("soffice"):
        raise RuntimeError("soffice is required")
    for directory in ("html", "pdf", "text"):
        (synth / directory).mkdir(parents=True, exist_ok=True)
    for row in rows:
        (synth / "html" / f'{row["id"]}.html').write_text(
            render_html(render_record(row), row["layout"]), encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="v7c-lo-", dir=synth) as temporary:
        work = Path(temporary).resolve()
        for start in range(0, len(rows), 25):
            batch = rows[start:start+25]
            command = ["soffice", f"-env:UserInstallation={(work/'lo').as_uri()}",
                       "--headless", "--convert-to", "pdf", "--outdir", str(work)]
            command += [str((synth / "html" / f'{r["id"]}.html').resolve()) for r in batch]
            try:
                subprocess.run(command, check=True, capture_output=True, timeout=300)
            except (subprocess.SubprocessError, OSError):
                raise RuntimeError("LibreOffice conversion failed") from None
            for row in batch:
                pdf = work / f'{row["id"]}.pdf'
                if not pdf.is_file():
                    raise RuntimeError("LibreOffice did not produce every PDF")
                shutil.move(str(pdf), synth / "pdf" / pdf.name)


def verify_baseline(synth: Path) -> dict:
    baseline = json.loads((synth / "baseline_sha256.json").read_text())
    changed = [path for path, digest in baseline.items()
               if not (ROOT/path).is_file() or hashlib.sha256((ROOT/path).read_bytes()).hexdigest() != digest]
    # Also detect newly added files in protected trees, not just changed/deleted ones.
    roots = (ROOT/"data/retrain_v7", ROOT/"data/labels_v7/out",
             ROOT/"data/labels_v7/inputs", ROOT/"data/ft_compare", ROOT.parents[1]/"dataset")
    known = {(ROOT/p).resolve() for p in baseline}
    added = sum(p.resolve() not in known for directory in roots for p in directory.rglob("*") if p.is_file())
    return dict(files=len(baseline), changed=len(changed), added=added, unchanged=not changed and not added)


def run(synth: Path) -> dict:
    synth = synth.resolve()
    if not synth.is_relative_to((ROOT / "data/synth_v7c").resolve()):
        raise ValueError("Output must be under data/synth_v7c")
    rows = read_jsonl(synth / "profiles.jsonl")
    if not rows or any(not re.fullmatch(r"s7c-\d{3,}", r["id"]) for r in rows) or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Invalid or duplicate synthetic IDs")
    summary = json.loads((synth / "summary.json").read_text())
    mode = json.loads((synth / "extractor_check.json").read_text())["selected_mode"]
    sources, labels, _ = load_sources(ROOT / "data", ROOT.parents[1] / "dataset/all_pdf/mapping.csv")
    audit = audit_profiles(rows, sources, labels)
    if any(v for k, v in audit.items() if k not in ("max_source_use", "used_sources")):
        raise ValueError("Profile provenance/privacy audit failed")
    render_pdfs(rows, synth)
    # A fresh dump directory prevents missing outputs being masked by a prior run.
    with tempfile.TemporaryDirectory(prefix="v7c-dump-", dir=synth) as temporary:
        dump = Path(temporary)
        dump_text(synth / "pdf", dump, mode)
        rendered = []
        for row in rows:
            path = dump / f'{row["id"]}.json'
            if not path.is_file():
                raise RuntimeError("PdfTextDumpRunner did not produce every text")
            text = json.loads(path.read_text(encoding="utf-8"))["text"]
            (synth / "text" / f'{row["id"]}.txt').write_text(text, encoding="utf-8")
            rendered.append(assess(row, text))
    write_jsonl(synth / "rendered.jsonl", rendered)
    summary.update(summarize(rendered))
    summary["extractor_mode"] = mode
    summary["composition_audit"] = audit
    summary["baseline_check"] = verify_baseline(synth)
    valid = [r for r in rendered if r["status"] == "ok"]
    schema_count = sum(len(schema_errors(r["label"])) for r in valid)
    grounding_count = sum(len(ungrounded(r["input"], r["label"])) for r in valid)
    summary["final_label_check"] = dict(schema_errors=schema_count, ungrounded_values=grounding_count)
    groups_pass = all(summary["ok_by_group"].get(g, 0) / max(1, len(valid)) >= ratio * .9
                      for g, ratio in summary["targets"].items())
    summary["success_criteria"] = {
        "SC-001": 90 <= len(valid) <= 110 and groups_pass,
        "SC-002": not any(v for k, v in audit.items() if k not in ("max_source_use", "used_sources")),
        "SC-003": not schema_count and not grounding_count and summary["rejection_rate"] <= .15,
    }
    # Stratified IDs for human review; no CV content in this summary.
    sample = []
    for layout in ("I1", "W1", "L2", "L6"):
        sample += [r["id"] for r in valid if r["layout"] == layout][:2]
    sample += [r["id"] for r in valid if r["id"] not in sample][:10-len(sample)]
    summary["review_sample_ids"] = sample
    summary["human_review"] = "pending: review ten PDFs and extracted text"
    summary["rendered_sha256"] = hashlib.sha256((synth / "rendered.jsonl").read_bytes()).hexdigest()
    write_json(synth / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synth", type=Path, default=ROOT / "data/synth_v7c")
    args = parser.parse_args()
    print(json.dumps(run(args.synth), ensure_ascii=False))


if __name__ == "__main__":
    main()
