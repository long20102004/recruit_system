"""Build deterministic, person-disjoint v7 folds and train-only augmentations.

Run: python -m training.build_dataset_v7 --out data/retrain_v7 --folds 5 --seed 42 --max-tokens 6144
Input text is preserved verbatim. Only labels are trimmed, ordered and deduplicated;
invalid labels fail closed. No CV content is printed by the CLI.
The default 6144-token limit fits safely within the serving context of 8192 tokens.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import random
import re
import statistics
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Callable

from app.postprocess.schema import ITEM_KEYS, PERSONAL_INFO_KEYS
from app.services import prompt as prompt_v7
from eval.allpdf_dataset import bag, contacts, read_jsonl, similarity

ROOT = Path(__file__).resolve().parents[1]
MAX_TOKENS = 6144
TOKENIZER = "unsloth/Qwen3-1.7B"


def normalize_label(label: dict) -> dict:
    """Normalize whitespace and key order, without repairing invalid schema types."""
    def trim(value):
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, list):
            return [trim(item) for item in value]
        if isinstance(value, dict):
            return {key: trim(item) for key, item in value.items()}
        return value

    def order(value, keys):
        if not isinstance(value, dict):
            return value
        # Preserve unknown fields so the checker can reject them.
        return {key: value[key] for key in (*keys, *sorted(set(value) - set(keys)))
                if key in value}

    result = trim(label)
    if not isinstance(result, dict):
        return result
    result = order(result, prompt_v7.TOP_KEYS)
    if "personal_info" in result:
        result["personal_info"] = order(result["personal_info"], PERSONAL_INFO_KEYS)
    for section, keys in ITEM_KEYS.items():
        if isinstance(result.get(section), list):
            result[section] = [order(item, keys) for item in result[section]]
    for section in ("skills", "certificates", "honours"):
        if isinstance(result.get(section), list):
            unique = []
            for item in result[section]:
                if item not in unique:
                    unique.append(item)
            result[section] = unique
    return result


def _person(value: str) -> str:
    value = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    return " ".join("".join(c for c in value if not unicodedata.combining(c)).split())


def _groups(rows: list[dict], people: dict[int, str]) -> list[list[dict]]:
    """Union all name/contact/text links, including transitive links."""
    parents = list(range(len(rows)))

    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    names = [people.get(int(row["doc"].split("-")[-1]), "") for row in rows]
    bags = [bag(row["input"]) for row in rows]
    identifiers = [contacts(row["input"]) for row in rows]
    for i in range(len(rows)):
        for j in range(i):
            if ((names[i] and names[i] == names[j])
                    or identifiers[i] & identifiers[j]
                    or similarity(bags[i], bags[j]) >= 0.75):
                parents[find(i)] = find(j)
    grouped: dict[int, list[dict]] = {}
    for i, row in enumerate(rows):
        grouped.setdefault(find(i), []).append(row)
    groups = sorted(grouped.values(), key=lambda group: group[0]["doc"])
    for number, group in enumerate(groups):
        for row in group:
            row["group"] = number
    return groups


def _assign_folds(groups: list[list[dict]], folds: int, seed: int) -> list[list[dict]]:
    """Largest-first greedy packing, balancing CV counts then quality counts."""
    shuffled = list(groups)
    rng = random.Random(seed)
    rng.shuffle(shuffled)
    shuffled.sort(key=len, reverse=True)
    result = [[] for _ in range(folds)]
    quality = [Counter() for _ in range(folds)]
    target = Counter("ok" if r["quality"] == "ok" else "other"
                     for group in groups for r in group)
    for group in shuffled:
        counts = Counter("ok" if r["quality"] == "ok" else "other" for r in group)
        order = list(range(folds))
        rng.shuffle(order)
        chosen = min(order, key=lambda i: (
            len(result[i]),
            sum((quality[i][key] + counts[key] - target[key] / folds) ** 2
                for key in ("ok", "other")),
        ))
        result[chosen].extend(group)
        quality[chosen].update(counts)
    return result


def _take_dev(rows: list[dict], target: float, seed: int) -> tuple[list[dict], list[dict]]:
    groups: dict[int, list[dict]] = {}
    for row in rows:
        groups.setdefault(row["group"], []).append(row)
    choices = list(groups.values())
    random.Random(seed).shuffle(choices)
    chosen: set[int] = set()
    count = 0
    for group in choices:
        size = len(group)
        if count + size < len(rows) and abs(count + size - target) < abs(count - target):
            chosen.add(group[0]["group"])
            count += size
    # A nonempty dev is preferable when groups are too large for the target.
    if not chosen and len(choices) > 1 and target > 0:
        closest = min(choices, key=lambda g: abs(len(g) - target))
        chosen.add(closest[0]["group"])
    return ([r for r in rows if r["group"] not in chosen],
            [r for r in rows if r["group"] in chosen])


def _record(row: dict, text: str | None = None, label: dict | None = None,
            kind: str | None = None) -> dict:
    text = row["input"] if text is None else text
    label = row["label"] if label is None else label
    return {
        "id": f"v7-{row['doc']}" + ("-aug" if kind is not None else ""),
        "source": f"real_aug:{kind}" if kind is not None else "real",
        "doc": row["doc"], "group": row["group"], "quality": row["quality"],
        "input": text,
        "output": json.dumps(label, ensure_ascii=False, separators=(",", ":")),
        "prompt": prompt_v7.render_prompt(text),
        "completion": prompt_v7.render_target(label),
    }


def _entities(label: dict) -> set[str]:
    values = [(label.get("personal_info") or {}).get("full_name")]
    values += [item.get("company") for item in label.get("experience", [])]
    values += [item.get("school") for item in label.get("education", [])]
    return {value.strip() for value in values if isinstance(value, str) and value.strip()}


def _fixed_label(row: dict) -> dict | None:
    for key in ("label", "output", "gold"):
        value = row.get(key)
        if isinstance(value, str):
            value = json.loads(value)
        if isinstance(value, dict):
            return value
    return None


def _token_counter() -> tuple[Callable[[str], int], str]:
    try:
        from transformers import AutoTokenizer
    except ImportError:
        return lambda text: len(text) // 3, "estimate: len(chars)//3 (transformers import unavailable)"
    tokenizer = AutoTokenizer.from_pretrained(TOKENIZER, local_files_only=True)
    if len(tokenizer) < 100000:
        raise ValueError(f"Tokenizer sanity check failed: vocabulary size {len(tokenizer)} < 100000")
    if len(tokenizer.encode("hello world", add_special_tokens=False)) < 1:
        raise ValueError("Tokenizer sanity check failed: 'hello world' encoded to zero tokens")
    return (lambda text: len(tokenizer.encode(text, add_special_tokens=False)),
            f"transformers:{TOKENIZER} (local_files_only=True, add_special_tokens=False)")


def build(args: argparse.Namespace, *, token_counter: Callable[[str], int] | None = None) -> dict:
    """Build from configurable paths; tests may inject a deterministic token counter.

    args.data is the data root; args.mapping and args.fixed_tests override external
    input paths. Missing augmentation/checker modules are errors, never silently skipped.
    """
    # These modules may be developed independently of this builder.
    from training.augment_v7 import make_variant
    from training.label_check import schema_errors, ungrounded

    data = Path(getattr(args, "data", ROOT / "data"))
    out = Path(args.out)
    folds, seed = args.folds, args.seed
    if folds < 2:
        raise ValueError("folds must be at least 2")
    mapping = Path(getattr(args, "mapping", ROOT.parents[1] / "dataset/all_pdf/mapping.csv"))
    fixed_paths = getattr(args, "fixed_tests", None)
    if fixed_paths is None:
        fixed_paths = [data / "ft_compare/gold_reviewed_unseen.jsonl",
                       data / "ft_compare/gold_overlap.jsonl"]
    fixed = [row for path in fixed_paths for row in read_jsonl(Path(path))]
    fixed_ids = {row["id"] for row in fixed}
    fixed_bags = [bag(row["input"]) for row in fixed]
    fixed_contacts = [contacts(row["input"]) for row in fixed]
    pool = json.loads((data / "labels_v7/pool.json").read_text(encoding="utf-8"))
    excluded = json.loads((data / "labels_v7/review_log.json").read_text(encoding="utf-8"))["excluded"]
    dropped = [{"doc": doc, "reason": "review_excluded", "detail": excluded[doc]}
               for doc in sorted(set(pool) & set(excluded))]
    rows = []
    for doc in sorted(set(pool) - set(excluded)):
        meta = json.loads((data / f"labels_v7/out/{doc}.json").read_text(encoding="utf-8"))
        label = normalize_label(meta["label"])
        errors = schema_errors(label)
        if errors:
            # Checker messages may contain PII: report only the document ID and count.
            raise ValueError(f"{doc}: schema_errors failed ({len(errors)} errors)")
        with (data / f"labels_v7/inputs/{doc}.txt").open(encoding="utf-8", newline="") as stream:
            text = stream.read()
        rows.append({"doc": doc, "input": text, "label": label, "quality": meta["quality"]})
    with mapping.open(encoding="utf-8-sig", newline="") as stream:
        people = {int(row["new_number"]): _person(row["person"] or "")
                  for row in csv.DictReader(stream)}
    fixed_people = {people.get(int(match.group(1)), "") for doc in fixed_ids
                    if (match := re.fullmatch(r"pdf-(\d+)", doc))}
    fixed_people.discard("")
    groups = _groups(rows, people)
    if token_counter is None:
        token_counter, method = _token_counter()
    else:
        method = "provided token_counter"

    def length(record):
        return token_counter(record["prompt"] + record["completion"])

    max_tokens = getattr(args, "max_tokens", MAX_TOKENS)

    kept = []
    for group in groups:
        leaking = {}
        for row in group:
            reasons = []
            if row["doc"] in fixed_ids:
                reasons.append("fixed_test_id")
            if people.get(int(row["doc"].split("-")[-1]), "") in fixed_people:
                reasons.append("fixed_test_person")
            identifiers, words = contacts(row["input"]), bag(row["input"])
            if any(identifiers & held for held in fixed_contacts):
                reasons.append("fixed_test_contact")
            if any(similarity(words, held) >= 0.6 for held in fixed_bags):
                reasons.append("fixed_test_jaccard")
            if reasons:
                leaking[row["doc"]] = reasons
        if leaking:
            for row in group:
                dropped.append({"doc": row["doc"], "reason": "fixed_test_leak",
                                "links": leaking.get(row["doc"], ["same_person_group"])})
            continue
        kept_group = []
        for row in group:
            n = length(_record(row))
            if n > max_tokens:
                dropped.append({"doc": row["doc"], "reason": "too_long", "tokens": n})
            else:
                kept_group.append(row)
        if kept_group:
            kept.append(kept_group)

    fixed_entities: set[str] = set()
    missing_fixed_labels = 0
    by_doc = {row["doc"]: row["label"] for row in rows}
    for row in fixed:
        label = _fixed_label(row)
        if label is None:
            label = by_doc.get(row["id"])
        if label is None:
            # Some fixed files contain only inputs; resolve labels locally if available.
            path = data / f"labels_v7/out/{row['id']}.json"
            if path.is_file():
                label = json.loads(path.read_text(encoding="utf-8"))["label"]
        if label is None:
            missing_fixed_labels += 1
        else:
            fixed_entities.update(_entities(label))
    assigned = _assign_folds(kept, folds, seed)
    plans = {}
    for k in range(folds):
        remaining = [row for i, fold in enumerate(assigned) if i != k for row in fold]
        train, dev = _take_dev(remaining, 0.12 * len(remaining), seed + k)
        plans[f"fold{k}"] = {"train": train, "dev": dev, "test": assigned[k]}
    all_kept = [row for group in kept for row in group]
    train, dev = _take_dev(all_kept, 15, seed)
    plans["full"] = {"train": train, "dev": dev}
    summary = {
        "seed": seed, "folds": folds, "max_tokens": max_tokens,
        "token_count_method": method, "fixed_test_missing_labels": missing_fixed_labels,
        "pool_cvs": len(set(pool)), "retained_cvs": len(all_kept), "retained_groups": len(kept),
        "ungrounded_original": sum(bool(ungrounded(row["input"], row["label"])) for row in rows),
        "excluded": dropped, "splits": {}, "sha256": {},
    }
    for name, plan in plans.items():
        train_docs = {row["doc"] for row in plan["train"]}
        forbidden = fixed_entities | set().union(
            *(_entities(row["label"]) for row in rows if row["doc"] not in train_docs))
        splits = {split: [_record(row) for row in originals] for split, originals in plan.items()}
        augmented, rejected = [], []
        for row in plan["train"]:
            variant = make_variant(row["input"], copy.deepcopy(row["label"]),
                                   random.Random(f"{seed}-{row['doc']}"), set(forbidden))
            if variant is None:
                continue
            text, label, kind = variant
            label = normalize_label(label)
            if schema_errors(label):
                rejected.append({"doc": row["doc"], "reason": "augmentation_schema"})
                continue
            if len(ungrounded(text, label)) > len(ungrounded(row["input"], row["label"])):
                rejected.append({"doc": row["doc"], "reason": "augmentation_ungrounded"})
                continue
            record = _record(row, text, label, kind)
            n = length(record)
            if n > max_tokens:
                rejected.append({"doc": row["doc"], "reason": "augmentation_too_long", "tokens": n})
                continue
            augmented.append(record)
        splits["train_aug"] = splits["train"] + augmented
        random.Random(seed).shuffle(splits["train_aug"])
        folder = out / name
        folder.mkdir(parents=True, exist_ok=True)
        details = {"augmentation_rejected": rejected,
                   "augmentation_rejected_by_reason": dict(sorted(
                       Counter(r["reason"] for r in rejected).items())),
                   "splits": {}}
        for split, records in splits.items():
            path = folder / f"{split}.jsonl"
            content = "".join(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
                              for record in records).encode("utf-8")
            path.write_bytes(content)
            summary["sha256"][f"{name}/{split}.jsonl"] = hashlib.sha256(content).hexdigest()
            lengths = [length(record) for record in records]
            details["splits"][split] = {
                "records": len(records), "cvs": len({r["doc"] for r in records}),
                "groups": len({r["group"] for r in records}),
                "quality": dict(sorted(Counter(r["quality"] for r in records).items())),
                "augmentation_by_kind": dict(sorted(Counter(
                    r["source"].split(":", 1)[1] for r in records if r["source"] != "real").items())),
                "tokens": {"min": min(lengths) if lengths else None,
                           "median": statistics.median(lengths) if lengths else None,
                           "max": max(lengths) if lengths else None},
            }
            if records and details["splits"][split]["tokens"]["max"] == 0:
                raise ValueError(f"Token count sanity check failed: {name}/{split} has records but max tokens is 0")
        summary["splits"][name] = details
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                      encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="data/retrain_v7")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    result = build(parser.parse_args(argv))
    print(json.dumps({"retained_cvs": result["retained_cvs"],
                      "retained_groups": result["retained_groups"],
                      "excluded": len(result["excluded"]),
                      "files": len(result["sha256"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
