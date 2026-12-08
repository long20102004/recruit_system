"""Compose traceable train-only CVs. Run with --out data/synth_v7c --n 110 --seed 20261205."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import random
import re
import unicodedata

from eval.allpdf_dataset import bag, contacts, similarity
from training.label_check import schema_errors

ROOT = Path(__file__).resolve().parents[2]
FRAME = ("objective", "education", "skills")
DONOR = ("experience", "personal_projects", "certificates", "honours", "languages")
TARGETS = {"multi_exp_interleaved": .4, "languages": .4, "wrapped": .2}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    temporary = path.with_suffix(".jsonl.tmp")
    temporary.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    temporary.replace(path)


def normalized(value) -> str:
    value = unicodedata.normalize("NFKD", str(value).casefold().replace("đ", "d"))
    return "".join(c for c in value if c.isalnum() and not unicodedata.combining(c))


def personal_tokens(key: str, value: str) -> set[str]:
    tokens = {normalized(value)}
    if key == "phone":
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 9:
            tokens.add("phone:" + digits[-9:])
    elif key == "github_url":
        tokens.add(normalized(re.sub(r"^(?:https?://)?(?:www\.)?", "", value, flags=re.I)))
    return tokens


def personal_values(labels: list[dict]) -> set[str]:
    return {token for label in labels for key, value in label["personal_info"].items()
            if value for token in personal_tokens(key, value)}


def load_sources(data: Path, mapping: Path | None, split: Path | None = None) -> tuple[dict, list[dict], dict]:
    """Close holdout exclusions transitively over IDs, groups, people and contacts.

    All labels participate in collision/link checks, but only current train-real
    labels can enter the returned source pool. No stored training outputs are used.
    """
    if split is not None:
        from training.split_v8 import load_real
        plan = json.loads(split.read_text(encoding="utf-8"))
        train_ids = set(plan["train"])
        if train_ids & set(plan["dev"] + plan["test"]):
            raise ValueError("Overlapping v8 split")
        held_groups = {plan["groups"][d] for d in plan["dev"] + plan["test"]}
        if any(plan["groups"][d] in held_groups for d in train_ids):
            raise ValueError("Overlapping v8 people")
        rows, _, _ = load_real(data)
        labels = [json.loads(p.read_text(encoding="utf-8"))["label"]
                  for p in sorted((data / "labels_v7/out").glob("*.json"))]
        labels += [r["label"] for r in rows]
        sources = {}
        for row in rows:
            if row["doc"] not in train_ids or schema_errors(row["label"]):
                continue
            content = " ".join(str(v) for p, v in leaves(row["label"])
                               if not p.startswith("personal_info."))
            if len(re.findall(r"[\u3040-\u30ff]", content)) >= 6 or (
                    len(re.findall(r"[\u3400-\u9fff\uac00-\ud7af]", content))
                    / max(1, sum(c.isalpha() for c in content)) > .1):
                continue
            lang = "vi" if re.search(
                r"kinh nghiệm|học vấn|kỹ năng|mục tiêu|dự án|ngôn ngữ|chứng chỉ",
                row["input"], re.I) else "en"
            sources[row["doc"]] = dict(label=row["label"], lang=lang)
        return sources, labels, dict(eligible_train_docs=len(sources),
                                    excluded_train_docs=len(train_ids)-len(sources),
                                    split_sha256=hashlib.sha256(split.read_bytes()).hexdigest())
    train = read_jsonl(data / "retrain_v7/full/train.jsonl")
    dev = read_jsonl(data / "retrain_v7/full/dev.jsonl")
    tests = read_jsonl(data / "ft_compare/cases_34.jsonl")
    labels = {p.stem: json.loads(p.read_text(encoding="utf-8"))["label"]
              for p in sorted((data / "labels_v7/out").glob("*.json"))}
    people = {}
    if mapping is not None:
        with mapping.open(encoding="utf-8-sig", newline="") as stream:
            people = {f'pdf-{int(r["new_number"]):03d}': normalized(r["person"])
                      for r in csv.DictReader(stream) if r["person"]}
    holdout = {r.get("doc", r.get("id")) for r in dev + tests}
    # Also protect the reviewed test variants, even if a caller supplies a subset.
    for path in sorted((data / "ft_compare").glob("gold_reviewed_unseen*.jsonl")):
        tests += read_jsonl(path)
    holdout.update(r.get("doc", r.get("id")) for r in tests)
    holdout_groups = {r["group"] for r in dev + tests if "group" in r}
    holdout.update(r["doc"] for r in train if r.get("group") in holdout_groups)
    documents = set(labels) | holdout | {r["doc"] for r in train}
    identifiers = {}
    texts = {}
    for doc in sorted(documents):
        info = labels.get(doc, {}).get("personal_info", {})
        ids = {f"{k}:{token}" for k, v in info.items() if v
               for token in personal_tokens(k, v)}
        if people.get(doc):
            ids.add("person:" + people[doc])
        path = data / f"labels_v7/inputs/{doc}.txt"
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        texts[doc] = text
        ids.update("contact:" + v for v in contacts(text))
        identifiers[doc] = ids
    for row in train + dev + tests:
        doc = row.get("doc", row.get("id"))
        if "group" in row:
            identifiers.setdefault(doc, set()).add(f'group:{row["group"]}')
        identifiers.setdefault(doc, set()).update("contact:" + v for v in contacts(row.get("input", "")))
        if row.get("input"):
            texts[doc] = row["input"]
    # Build all links once, then traverse from holdouts (including bridge docs).
    adjacency = {doc: set() for doc in documents}
    index = {}
    for doc in sorted(documents):
        for key in identifiers[doc]:
            for other in index.get(key, []):
                adjacency[doc].add(other)
                adjacency[other].add(doc)
            index.setdefault(key, []).append(doc)
    bags = {d: bag(t) for d, t in texts.items() if t.strip()}
    docs = sorted(bags)
    for i, doc in enumerate(docs):
        for other in docs[:i]:
            if similarity(bags[doc], bags[other]) >= .75:
                adjacency[doc].add(other)
                adjacency[other].add(doc)
    pending = list(holdout)
    while pending:
        doc = pending.pop()
        for other in adjacency.get(doc, set()) - holdout:
            holdout.add(other)
            pending.append(other)
    sources = {}
    excluded = 0
    invalid = 0
    unsupported = 0
    for row in sorted(train, key=lambda r: r["doc"]):
        if row.get("source") != "real":
            continue
        doc = row["doc"]
        if doc in holdout:
            excluded += 1
            continue
        label = labels[doc]
        if schema_errors(label):
            invalid += 1
            continue
        content = " ".join(str(v) for path, v in leaves(label)
                           if not path.startswith("personal_info."))
        kana = len(re.findall(r"[\u3040-\u30ff]", content))
        cjk = len(re.findall(r"[\u3400-\u9fff\uac00-\ud7af]", content))
        if kana >= 6 or cjk / max(1, sum(c.isalpha() for c in content)) > .1:
            unsupported += 1
            continue
        # Section vocabulary, not accents in a person's name.
        lang = "vi" if re.search(
            r"kinh nghiệm|học vấn|kỹ năng|mục tiêu|dự án|ngôn ngữ|chứng chỉ",
            texts[doc], re.I) else "en"
        sources[doc] = {"label": label, "lang": lang}
    return sources, list(labels.values()), {
        "eligible_train_docs": len(sources), "excluded_train_docs": excluded,
        "invalid_train_labels": invalid, "all_personal_labels_checked": len(labels),
        "unsupported_language_docs": unsupported,
        "language_detection": "Vietnamese section vocabulary; otherwise en; reject substantive CJK content",
    }


def fictional_info(rng: random.Random, number: int, forbidden: set[str], lang="vi",
                   identity_style="legacy") -> dict:
    """Names are assembled from authored lists; contacts are invented per seed."""
    for _ in range(10000):
        if lang == "en" and identity_style == "legacy":
            given = rng.choice(("Rowan", "Avery", "Morgan", "Quinn", "Skyler", "Finley", "Sage", "Ellis"))
            middle = rng.choice(("River", "Ash", "Lake", "Reed", "Winter", "Vale", "Wren", "Gray"))
            surname = rng.choice(("Maple", "Brook", "Meadow", "Birch", "Grove", "Hawthorn", "Field", "Wood"))
            name = f"{given} {middle} {surname}"
        else:
            surname = rng.choice(("Lâm", "Đào", "Vũ", "Mai", "Phan", "Đỗ", "Bùi", "Trịnh"))
            middle = rng.choice(("Minh", "Ngọc", "Gia", "Khánh", "Bảo", "Thiên", "An", "Hải"))
            given = rng.choice(("Lam", "Khuê", "Nhiên", "San", "Vy", "Tú", "Quỳnh", "Phong"))
            name = f"{surname} {middle} {given}"
        if identity_style == "vietnamese" and lang == "en" and rng.random() < .5:
            name = "".join(c for c in unicodedata.normalize("NFD", name.replace("Đ", "D").replace("đ", "d"))
                           if not unicodedata.combining(c))
        slug = f"synth-{normalized(name)}-{number:03d}-{rng.randrange(100000):05d}"
        if identity_style == "vietnamese":
            slug = f"{normalized(name)}{rng.randrange(10, 10000)}"
        info = dict(full_name=name, email=slug + ("@gmail.com" if identity_style == "vietnamese" else "@example.com"),
                    phone=f"09{rng.randrange(100000000):08d}",
                    github_url="github.com/" + slug)
        if not personal_values([{"personal_info": info}]) & forbidden:
            return info
    raise ValueError("Cannot generate collision-free fictional identity")


def leaves(value, path=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from leaves(child, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for child in value:
            yield from leaves(child, path)
    elif value is not None:
        yield path, value


def content_atoms(label: dict) -> set[tuple[str, str]]:
    return {(p, normalized(v)) for p, v in leaves(label) if not p.startswith("personal_info.")}


def content_overlap(left: dict, right: dict) -> float:
    """Fraction of synthetic content leaves shared with one real CV (PII excluded)."""
    a, b = content_atoms(left), content_atoms(right)
    return len(a & b) / max(1, len(a))


def date_bound(value, end=False):
    if value is None:
        return 9999 * 12 if end else None
    value = str(value).strip()
    year = re.search(r"\b(?:19|20)\d{2}\b", value)
    if not year:
        return None
    y = int(year[0])
    before, after = value[:year.start()], value[year.end():]
    numbers = re.findall(r"\d+", before or after)
    month = int(numbers[-1 if before else 0]) if numbers else (12 if end else 1)
    if not 1 <= month <= 12:
        return None
    return y * 12 + month


def non_overlapping(jobs: list[dict]) -> list[dict]:
    """Keep verbatim items newest first. Unknown/reversed intervals fail closed."""
    intervals = []
    for job in jobs:
        start, end = date_bound(job["start_date"]), date_bound(job["end_date"], True)
        if start is not None and end is not None and start <= end:
            intervals.append((start, end, job))
    selected = []
    for start, end, job in sorted(intervals, key=lambda x: (-x[0], -x[1])):
        if all(end < a or start > b for a, b, _ in selected):
            selected.append((start, end, job))
    return [job for _, _, job in selected]


def compose(sources: dict, all_labels: list[dict], n: int, seed: int,
            targets: dict | None = None, *, identity_style="legacy",
            language_schedule: list[str] | None = None,
            education_target=0) -> list[dict]:
    targets = dict(TARGETS if targets is None else targets)
    if set(targets) != set(TARGETS) or any(not 0 <= v <= 1 for v in targets.values()):
        raise ValueError("Invalid group target ratios")
    if n < 1 or 2 * n > 4 * len(sources):
        raise ValueError("Insufficient source capacity")
    rng = random.Random(seed)
    forbidden = personal_values(all_labels)
    real_atoms = [content_atoms(label) for label in all_labels]
    use = Counter()
    records = []
    seen = set()
    multi_n = int(n * targets["multi_exp_interleaved"] + .999999)
    language_n = int(n * targets["languages"] + .999999)
    # First serve the scarcer multi-experience donors, then explicit language quota.
    for i in range(n):
        multi = i < multi_n
        need_language = sum("languages" in r["groups"] for r in records) < language_n
        # Leave enough scheduled slots for the language quota without forcing overlap.
        need_language = need_language and (not multi or n - i <= language_n)
        available = sorted(d for d in sources if use[d] < 4)
        accepted = None
        for _ in range(6000):
            if len(available) < 2:
                break
            weights = [4-use[d] for d in available]
            frame = rng.choices(available, weights=weights, k=1)[0]
            if language_schedule is not None and sources[frame]["lang"] != language_schedule[i]:
                continue
            if i < education_target and len(sources[frame]["label"]["education"]) < 2:
                continue
            candidates = [d for d in available if d != frame and sources[d]["lang"] == sources[frame]["lang"]]
            if need_language:
                candidates = [d for d in candidates if sources[d]["label"]["languages"]]
            if multi:
                candidates = [d for d in candidates if len(non_overlapping(sources[d]["label"]["experience"])) >= 2]
            if not candidates:
                continue
            donor = rng.choices(candidates, weights=[4-use[d] for d in candidates], k=1)[0]
            profile = deepcopy(sources[frame]["label"])
            provenance = {section: [frame] for section in FRAME if profile[section]}
            for section in DONOR:
                profile[section] = deepcopy(sources[donor]["label"][section])
                if section == "experience":
                    profile[section] = non_overlapping(profile[section])
                if profile[section]:
                    provenance[section] = [donor]
            # Both sources must genuinely contribute content.
            docs = set(sum(provenance.values(), []))
            if len(docs) != 2:
                continue
            atoms = content_atoms(profile)
            if any(len(atoms & real) / max(1, len(atoms)) > .8 for real in real_atoms):
                continue
            fingerprint = json.dumps({k: profile[k] for k in profile if k != "personal_info"}, sort_keys=True)
            if fingerprint in seen:
                continue
            groups = []
            layout = "I1" if multi else ("W1", "L2", "L6")[(i-multi_n) % 3]
            if multi:
                groups.append("multi_exp_interleaved")
            if profile["languages"]:
                groups.append("languages")
            if layout != "I1":
                groups.append("wrapped")
            profile["personal_info"] = fictional_info(rng, i+1, forbidden, sources[frame]["lang"],
                                                       identity_style=identity_style)
            forbidden.update(personal_values([profile]))
            accepted = dict(id=f"s7c-{i+1:03d}", lang=sources[frame]["lang"],
                            groups=groups, layout=layout, profile=profile,
                            provenance=provenance, seed=seed)
            use.update(docs)
            seen.add(fingerprint)
            break
        if accepted is None:
            raise ValueError(f"Cannot compose profile {i+1}; insufficient eligible content/capacity")
        records.append(accepted)
    for group, ratio in targets.items():
        if sum(group in r["groups"] for r in records) < n * ratio:
            raise ValueError("Cannot compose requested group distribution")
    return records


def audit_profiles(rows: list[dict], sources: dict, all_labels: list[dict]) -> dict:
    """Independent, privacy-safe checks of every profile and provenance value."""
    forbidden = personal_values(all_labels)
    use = Counter()
    errors = Counter()
    for row in rows:
        profile = row["profile"]
        errors["personal_collisions"] += len(personal_values([profile]) & forbidden)
        docs = set(sum(row["provenance"].values(), []))
        errors["ineligible_sources"] += len(docs - sources.keys())
        use.update(docs)
        errors["schema_errors"] += len(schema_errors(profile))
        errors["source_count_errors"] += not 2 <= len(docs) <= 4
        errors["language_mismatches"] += any(sources[d]["lang"] != row["lang"] for d in docs if d in sources)
        for section, value in profile.items():
            if section == "personal_info" or not value:
                continue
            donor_labels = [sources[d]["label"][section] for d in row["provenance"].get(section, []) if d in sources]
            if isinstance(value, list):
                errors["untraceable_content"] += sum(not any(item in label for label in donor_labels) for item in value)
            else:
                errors["untraceable_content"] += value not in donor_labels
        errors["near_duplicates"] += any(content_overlap(profile, real) > .8 for real in all_labels)
    errors["overused_sources"] = sum(v > 4 for v in use.values())
    return dict(errors, max_source_use=max(use.values(), default=0), used_sources=len(use))


def run(out: Path, n=110, seed=20261205, data: Path = ROOT / "data",
         mapping: Path | None = ROOT.parents[1] / "dataset/all_pdf/mapping.csv",
        targets: dict | None = None, *, split: Path | None = None,
        identity_style="legacy") -> dict:
    allowed = data / ("synth_v8" if split is not None else "synth_v7c")
    if not out.resolve().is_relative_to(allowed.resolve()):
        raise ValueError(f"Output must be under {allowed}")
    sources, labels, source_audit = load_sources(data, mapping, split)
    rows = compose(sources, labels, n, seed, targets, identity_style=identity_style)
    audit = audit_profiles(rows, sources, labels)
    if any(v for k, v in audit.items() if k not in ("max_source_use", "used_sources")):
        raise ValueError("Composition audit failed")
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "profiles.jsonl", rows)
    summary = dict(seed=seed, requested=n, composed=len(rows), targets=targets or TARGETS,
                   source_audit=source_audit, composition_audit=audit,
                   composed_by_group=dict(Counter(g for r in rows for g in r["groups"])),
                   composed_by_layout=dict(Counter(r["layout"] for r in rows)),
                   profiles_sha256=hashlib.sha256((out / "profiles.jsonl").read_bytes()).hexdigest())
    write_json(out / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data/synth_v7c")
    parser.add_argument("--n", type=int, default=110)
    parser.add_argument("--seed", type=int, default=20261205)
    parser.add_argument("--targets", help="JSON object overriding the three group ratios")
    parser.add_argument("--split", type=Path, help="Optional v8 split.json; only its train docs may be donors")
    parser.add_argument("--identity-style", choices=("legacy", "vietnamese"), default="legacy")
    args = parser.parse_args()
    summary = run(args.out, args.n, args.seed, targets=json.loads(args.targets) if args.targets else None,
                  split=args.split, identity_style=args.identity_style)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
