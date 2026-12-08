"""Train-only v7b augmentation. No data is read and no tokenizer is loaded here."""

from __future__ import annotations

import copy
import json
import random
import re

from app.postprocess.text_match import find_span, normalize, normalize_with_map
from app.services import prompt as prompt_v7
from training.augment_v7 import HEADINGS as V7_HEADINGS
from training.label_check import schema_errors, ungrounded

KINDS = ("recombine", "header_swap", "oversample")
HEADINGS = {
    **V7_HEADINGS,
    "experience": (*V7_HEADINGS["experience"], "PROFESSIONAL EXPERIENCE"),
    "personal_projects": (
        *V7_HEADINGS["personal_projects"], "PROJECT", "PERSONAL PROJECT",
        "SELECTED PROJECTS", "PROJECT EXPERIENCE", "DỰ ÁN CÁ NHÂN",
    ),
    "skills": (*V7_HEADINGS["skills"], "TECHNICAL SKILLS", "SKILLS & TOOLS"),
    "objective": (
        *V7_HEADINGS["objective"], "CAREER OBJECTIVE", "CAREER OBJECTTIVES",
        "CAREER OBJECTIVES", "PROFILE", "ABOUT ME",
    ),
    "other": (*V7_HEADINGS["other"], "SOME ACTIVITIES", "CONTACT", "THÔNG TIN CÁ NHÂN"),
}


def _heading_name(line):
    """Normalize short, whole-line headings, not inline field/value content."""
    line = line.strip()
    if len(line) > 40:
        return None
    # Strip edge decorations/numbering after accent folding; keep internal
    # punctuation so e.g. "Experience: Engineer" cannot become a heading.
    name = re.sub(r"^[^a-z]+|[^a-z]+$", "", normalize(line))
    return name if name and ":" not in name else None


_HEADING_LOOKUP = {
    _heading_name(heading): key for key, headings in HEADINGS.items() for heading in headings
}


def _sections(lines):
    return [(index, _HEADING_LOOKUP[name]) for index, line in enumerate(lines)
            if (name := _heading_name(line)) in _HEADING_LOOKUP]


def _is_train(row):
    # v7 JSONL has no split field: the caller must pass the train partition.
    return all(row.get(key, "train") == "train" for key in ("split", "partition"))


def _label(row):
    value = row["output"]
    return json.loads(value) if isinstance(value, str) else copy.deepcopy(value)


def _real_rows(rows):
    return [row for row in rows if _is_train(row) and row.get("source") == "real"]


def _leaves(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from _leaves(child)
    elif isinstance(value, list):
        for child in value:
            yield from _leaves(child)
    elif value is not None:
        yield str(value)


def _block(row, key):
    """Return a unique, fully grounded section with labels in textual order.

    Use normalized grounding. Ambiguous/repeated headings or missing item
    anchors fail closed.
    """
    label = _label(row)
    if schema_errors(label) or not label[key]:
        return None
    lines = row["input"].splitlines(keepends=True)
    sections = _sections(lines)
    matches = [n for n, (_, kind) in enumerate(sections) if kind == key]
    if len(matches) != 1:
        return None
    n = matches[0]
    start = sections[n][0]
    end = sections[n + 1][0] if n + 1 < len(sections) else len(lines)
    body = "".join(lines[start + 1:end])
    items = label[key]
    if ungrounded(body, {key: items}):
        return None
    anchor = "company" if key == "experience" else "name"
    names = [item[anchor] for item in items]
    if any(not name for name in names) or len(set(names)) != len(names):
        return None
    body_norm, body_map = normalize_with_map(body)
    positions = []
    for name in names:
        span = find_span(name, body, threshold=100, cv_norm=body_norm, cv_map=body_map)
        position = body_norm.find(normalize(span)) if span else -1
        if position < 0:
            return None
        positions.append(position)
    if len(set(positions)) != len(positions):
        return None
    items = [item for _, item in sorted(zip(positions, items), key=lambda pair: pair[0])]
    # Do not remove a block that also carries labels from a different section.
    outside = "".join(lines[:start] + lines[end:])
    remaining = copy.deepcopy(label)
    remaining[key] = []
    if ungrounded(outside, remaining):
        return None
    return lines, start, end, body, items


def _record(row, text, label, kind, suffix):
    result = copy.deepcopy(row)
    result.update(
        id=f"{row['id']}-v7b-{kind}-{suffix}", source="aug", aug_kind=kind,
        input=text, output=json.dumps(label, ensure_ascii=False, separators=(",", ":")),
        prompt=prompt_v7.render_prompt(text), completion=prompt_v7.render_target(label),
    )
    return result


def recombine_sections(rows, rng: random.Random, *, count=120, min_items=3,
                       max_items=6, max_attempts=None):
    """Combine whole blocks from 2–3 distinct train CVs/person groups.

    The first sampled CV is the base. Donor headings are discarded, bodies and
    labels are concatenated in the same order. Input rows are never mutated.
    At most ``count`` unique variants are returned; small pools may yield fewer.
    """
    if count < 0 or not 3 <= min_items <= max_items <= 6:
        raise ValueError("Invalid recombination limits")
    pool = _real_rows(rows)
    candidates = {
        key: [(row, block) for row in pool if (block := _block(row, key))]
        for key in ("experience", "personal_projects")
    }
    keys = [key for key, choices in candidates.items() if len(choices) >= 2]
    result, seen = [], set()
    attempts = max_attempts if max_attempts is not None else max(100, count * 40)
    for _ in range(attempts):
        if len(result) >= count or not keys:
            break
        key = rng.choice(keys)
        choices = candidates[key]
        selected = rng.sample(choices, rng.randint(2, min(3, len(choices))))
        sources = [row for row, _ in selected]
        if (any(row.get("group") is None or row.get("doc") is None for row in sources)
                or len({row["group"] for row in sources}) != len(sources)
                or len({row["doc"] for row in sources}) != len(sources)):
            continue
        items = [item for _, block in selected for item in block[4]]
        if not min_items <= len(items) <= max_items:
            continue
        base, (lines, start, end, _, _) = selected[0]
        body = "\n".join(block[3].rstrip("\r\n") for _, block in selected) + "\n"
        heading = lines[start].rstrip("\r\n") + "\n"
        text = "".join(lines[:start]) + heading + body + "".join(lines[end:])
        label = _label(base)
        label[key] = copy.deepcopy(items)
        signature = (base["id"], text)
        if signature in seen or ungrounded(text, label):
            continue
        seen.add(signature)
        result.append(_record(base, text, label, "recombine", len(result) + 1))
    return result


def swap_headers(row, rng: random.Random, *, reverse_probability=0.2):
    """Return one label-preserving hard negative, or None if unsafe/ineligible."""
    if not 0 <= reverse_probability <= 1:
        raise ValueError("reverse_probability must be between zero and one")
    if not _is_train(row):
        return None
    label = _label(row)
    if schema_errors(label):
        return None
    if label["personal_projects"] and not label["experience"]:
        key, headings = "personal_projects", HEADINGS["experience"]
    elif (label["experience"] and all(item["company"] for item in label["experience"])
          and rng.random() < reverse_probability):
        key, headings = "experience", ("PROJECTS", "DỰ ÁN")
    else:
        return None
    block = _block(row, key)
    if block is None:
        return None
    lines, start, _, _, _ = block
    raw = lines[start]
    heading = raw.strip()
    replacement = rng.choice(headings)
    lines[start] = raw.replace(heading, replacement, 1)
    text = "".join(lines)
    if ungrounded(text, label):
        return None
    return _record(row, text, label, "header_swap", headings.index(replacement) + 1)


def _length(text, tokenizer):
    if tokenizer is None:
        # Same character heuristic as v7, rounded up. Not an exact token limit.
        return (len(text) + 2) // 3
    return len(tokenizer.encode(text, add_special_tokens=False))


def oversample(rows, tokenizer=None, *, long_tokens=1200, long_chars=3600):
    """Add exactly one copy of each eligible real train row (not recursive)."""
    if long_tokens <= 0 or long_chars <= 0:
        raise ValueError("Completion length thresholds must be positive")
    result = []
    seen = set()
    for row in _real_rows(rows):
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        label = _label(row)
        if schema_errors(label) or ungrounded(row["input"], label):
            continue
        completion = prompt_v7.render_target(label)
        long = (_length(completion, tokenizer) >= long_tokens if tokenizer is not None
                else len(completion) >= long_chars)
        if len(label["experience"]) >= 3 or len(label["personal_projects"]) >= 4 or long:
            result.append(_record(row, row["input"], label, "oversample", 1))
    return result


def build(train_rows, train_aug_rows, rng: random.Random, tokenizer=None, max_len=6144,
          *, target_new=160, recombine_fraction=0.8, long_tokens=1200, long_chars=3600):
    """Preserve existing augmentation and append up to the requested new target.

    Oversampling is exhaustive (and can exceed target_new); synthesis fills the
    remaining budget. Explicit held-out metadata is excluded from donors.
    Existing rows must belong to a real train (doc, group) pair, or fail closed.
    Existing rows are preserved verbatim: v7 already checked their token lengths.
    Only new rows are subject to the full-example length cap.
    """
    if max_len <= 0 or target_new < 0 or not 0 <= recombine_fraction <= 1:
        raise ValueError("Invalid build limits")
    pool = _real_rows(train_rows)
    members = {(row["doc"], row["group"]) for row in pool}
    if any(not _is_train(row) or (row["doc"], row["group"]) not in members
           for row in train_aug_rows):
        raise ValueError("Existing augmentation contains rows outside train membership")
    rows, ids, signatures = [], set(), set()
    counts = dict.fromkeys(KINDS, 0)
    rejected = {"too_long": 0, "duplicate": 0}

    def add(row, kind=None):
        if _length(row["prompt"] + row["completion"], tokenizer) > max_len:
            rejected["too_long"] += 1
            return False
        signature = (row["input"], row["output"])
        if row["id"] in ids or (kind not in (None, "oversample") and signature in signatures):
            rejected["duplicate"] += 1
            return False
        ids.add(row["id"])
        signatures.add(signature)
        rows.append(copy.deepcopy(row))
        if kind:
            counts[kind] += 1
        return True

    for row in train_aug_rows:
        rows.append(copy.deepcopy(row))
        ids.add(row["id"])
        signatures.add((row["input"], row["output"]))
    kept_existing = len(rows)
    for row in oversample(pool, tokenizer, long_tokens=long_tokens, long_chars=long_chars):
        add(row, "oversample")
    budget = max(0, target_new - counts["oversample"])
    # Reserve a share for confusing headings, then use remaining recombinations
    # if the pool has too few safe header swaps.
    combinations = recombine_sections(pool, rng, count=max(budget * 3, 0))
    for row in combinations[:int(budget * recombine_fraction)]:
        add(row, "recombine")
    for _ in range(8):
        for original in pool:
            if sum(counts.values()) >= target_new:
                break
            row = swap_headers(original, rng)
            if row is not None:
                add(row, "header_swap")
    for row in combinations:
        if sum(counts.values()) >= target_new:
            break
        if row["id"] not in ids:
            add(row, "recombine")
    summary = {
        "by_kind": counts, "new_rows": sum(counts.values()), "total_rows": len(rows),
        "existing_rows": kept_existing, "target_new": target_new,
        "shortfall": max(0, target_new - sum(counts.values())),
        "rejected": rejected, "max_len": max_len,
        "length_method": ("tokenizer:add_special_tokens=False" if tokenizer is not None
                          else "estimate: ceil(chars/3); exact token limit unverified"),
    }
    return rows, summary
