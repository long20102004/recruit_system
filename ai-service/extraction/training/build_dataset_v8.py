"""Build v8 real + regenerated v7 augmentation + capped, train-only synth."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import random

from training.augment_v7 import make_variant
from training.build_dataset_v7 import ROOT, _entities, _record, _token_counter, normalize_label
from training.label_check import schema_errors, ungrounded
from training.split_v8 import SEED, load_real
from training.synth.compose_v7c import read_jsonl, write_json, write_jsonl


def build_rows(rows, split, rendered, profiles, *, token_counter, max_tokens=6144,
               max_synth_ratio=.30, seed=SEED, source_language_counts=None):
    if not 0 <= max_synth_ratio <= .30:
        raise ValueError("Synth ratio must be between zero and .30")
    ids = [d for part in ("train", "dev", "test") for d in split[part]]
    if len(ids) != len(set(ids)):
        raise ValueError("Overlapping split documents")
    group_sets = [{split["groups"][d] for d in split[p]} for p in ("train", "dev", "test")]
    if any(group_sets[i] & group_sets[j] for i in range(3) for j in range(i)):
        raise ValueError("Overlapping split people")
    by_doc = {r["doc"]: dict(r, group=split["groups"][r["doc"]]) for r in rows}
    if set(ids) != by_doc.keys():
        raise ValueError("Split and real document pool differ")
    rejected = []
    def record(row, text=None, label=None, kind=None):
        row = dict(row, label=normalize_label(row["label"]))
        result = _record(row, text, label, kind)
        result["id"] = result["id"].replace("v7-", "v8-", 1)
        if schema_errors(json.loads(result["output"])):
            raise ValueError("Invalid training schema")
        length = token_counter(result["prompt"] + result["completion"])
        return result, length
    train, dev = [], []
    for part, destination in (("train", train), ("dev", dev)):
        for doc in split[part]:
            result, length = record(by_doc[doc])
            if length > max_tokens:
                raise ValueError(f"{doc}: real row exceeds token limit ({length})")
            destination.append(result)
    forbidden = set().union(*(_entities(r["label"]) for r in rows if r["doc"] not in split["train"]))
    for doc in split["train"]:
        row = by_doc[doc]
        variant = make_variant(row["input"], deepcopy(row["label"]),
                               random.Random(f"42-{doc}"), forbidden)
        if variant is None:
            rejected.append(dict(doc=doc, reason="no_augmentation"))
            continue
        text, label, kind = variant
        label = normalize_label(label)
        if schema_errors(label) or len(ungrounded(text, label)) > len(ungrounded(row["input"], row["label"])):
            rejected.append(dict(doc=doc, reason="invalid_augmentation"))
            continue
        result, length = record(row, text, label, kind)
        if length > max_tokens:
            rejected.append(dict(doc=doc, reason="augmentation_too_long"))
            continue
        train.append(result)
    base_size = len(train)
    cap = int(base_size * max_synth_ratio / (1-max_synth_ratio))
    by_profile = {p["id"]: p for p in profiles}
    candidates = []
    for r in sorted(rendered, key=lambda r: r["id"]):
        if r["status"] != "ok":
            continue
        profile = by_profile[r["id"]]
        docs = set(sum(profile["provenance"].values(), []))
        if not docs or not docs <= set(split["train"]):
            raise ValueError("Synthetic holdout provenance")
        if schema_errors(r["label"]) or ungrounded(r["input"], r["label"]):
            raise ValueError("Invalid synthetic label")
        row = dict(doc=r["id"], group="synth:"+r["id"], quality="synthetic",
                   input=r["input"], label=r["label"])
        result, length = record(row)
        result["source"] = "synth"
        if length > max_tokens:
            rejected.append(dict(doc=r["id"], reason="synth_too_long"))
            continue
        candidates.append(result)
    # Keep rare targeted groups first when the ratio cap requires trimming.
    frequencies = Counter(g for r in candidates for g in by_profile[r["doc"]]["groups"])
    candidates.sort(key=lambda r: (-sum(1/frequencies[g] for g in by_profile[r["doc"]]["groups"]), r["doc"]))
    if source_language_counts:
        size = min(cap, len(candidates))
        vi_target = round(size * source_language_counts.get("vi", 0) / sum(source_language_counts.values()))
        quotas = {"vi": vi_target, "en": size-vi_target}
        synth = []
        for lang, quota in quotas.items():
            pool = [r for r in candidates if by_profile[r["doc"]]["lang"] == lang]
            if len(pool) < quota:
                raise ValueError(f"Insufficient {lang} synth to preserve source language proportions")
            synth.extend(pool[:quota])
    else:
        synth = candidates[:cap]
    train += synth
    random.Random(seed).shuffle(train)
    counts = Counter("aug" if r["source"].startswith("real_aug:") else r["source"] for r in train)
    summary = dict(seed=seed, counts=dict(counts), train=len(train), dev=len(dev), test=len(split["test"]),
                   ratios={k: v/len(train) for k, v in counts.items()}, synth_cap=cap,
                   synth_available=len(candidates), synth_trimmed=max(0, len(candidates)-cap),
                   synth_groups=dict(Counter(g for r in synth for g in by_profile[r["doc"]]["groups"])),
                   synth_languages=dict(Counter(by_profile[r["doc"]].get("lang", "unspecified") for r in synth)),
                   augmentation_rejected=rejected, max_tokens=max_tokens,
                   max_train_tokens=max(token_counter(r["prompt"]+r["completion"]) for r in train),
                   test_status="pending human review; no LOCK.json")
    assert summary["ratios"].get("synth", 0) <= max_synth_ratio
    return train, dev, summary


def run(data=ROOT / "data"):
    out = data / "retrain_v8"
    split = json.loads((out / "split.json").read_text())
    rows, _, _ = load_real(data)
    counter, method = _token_counter()
    source_summary = json.loads((data / "synth_v8/summary.json").read_text())
    train, dev, summary = build_rows(
        rows, split, read_jsonl(data / "synth_v8/rendered.jsonl"),
        read_jsonl(data / "synth_v8/profiles.jsonl"), token_counter=counter,
        source_language_counts=source_summary["source_languages"])
    folder = out / "full"
    folder.mkdir(parents=True, exist_ok=True)
    write_jsonl(folder / "train.jsonl", train)
    write_jsonl(folder / "dev.jsonl", dev)
    summary["token_count_method"] = method
    summary["sha256"] = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (folder / "train.jsonl", folder / "dev.jsonl",
                                   out / "split.json", out / "test50/gold.jsonl")}
    write_json(folder / "summary.json", summary)
    write_json(out / "summary.json", summary)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False))
