"""v7b contracts using only invented CVs, never extraction/data."""

import copy
import json
import random
import sys
import types

import pytest

from app.services import prompt as prompt_v7
from app.postprocess.text_match import find_span, normalize
from training import augment_v7b as aug
from training import build_dataset_v7b as cli
from training.label_check import schema_errors, ungrounded


def cv(number, jobs=2, projects=2):
    label = json.loads(prompt_v7.SCHEMA)
    for key in ("education", "experience", "personal_projects", "languages"):
        label[key] = []
    label["personal_info"]["full_name"] = f"Fictional Person {number}"
    lines = [label["personal_info"]["full_name"]]
    for key, count, heading, anchor in (
        ("experience", jobs, "EXPERIENCE", "company"),
        ("personal_projects", projects, "PROJECTS", "name"),
    ):
        if not count:
            continue
        lines.append(heading)
        for index in range(count):
            item = copy.deepcopy(json.loads(prompt_v7.SCHEMA)[key][0])
            item[anchor] = f"Fictional {anchor} {number}-{index}"
            item["description"] = [f"Implemented fictional feature {number}-{index} for {key}."]
            if key == "experience":
                item["job_title"] = f"Engineer grade {index}"
            else:
                item["role"] = "Student"
                item["team_size"] = 4
                item["tech_stack"] = ["Python"]
            label[key].append(item)
            lines.extend(aug._leaves(item))
    lines.extend(["SKILLS", "Python"])
    label["skills"] = ["Python"]
    text = "\n".join(lines) + "\n"
    return {
        "id": f"fiction-{number}", "source": "real", "doc": f"cv-{number}",
        "group": number, "quality": "ok", "input": text,
        "output": json.dumps(label, ensure_ascii=False, separators=(",", ":")),
        "prompt": prompt_v7.render_prompt(text), "completion": prompt_v7.render_target(label),
    }


@pytest.fixture
def pool():
    return [cv(n, jobs=2 if n < 3 else 0) for n in range(6)]


def check(row):
    label = json.loads(row["output"])
    assert not schema_errors(label)
    assert not ungrounded(row["input"], label)
    assert row["prompt"] == prompt_v7.render_prompt(row["input"])
    assert row["completion"] == prompt_v7.render_target(label)
    assert row["source"] == "aug"


def test_recombine_counts_order_grounding_and_provenance(pool):
    before = copy.deepcopy(pool)
    # Even shuffled source annotations must be restored to textual order.
    for row in pool:
        label = json.loads(row["output"])
        for key in ("experience", "personal_projects"):
            label[key].reverse()
        row["output"] = json.dumps(label)
    variants = aug.recombine_sections(pool, random.Random(42), count=60)
    assert len(variants) == 60
    changed_keys, sizes = set(), set()
    for row in variants:
        check(row)
        base = next(original for original in pool if original["doc"] == row["doc"])
        label, original_label = json.loads(row["output"]), json.loads(base["output"])
        changed = [key for key in label if label[key] != original_label[key]]
        assert len(changed) == 1
        key = changed[0]
        changed_keys.add(key)
        assert key in ("experience", "personal_projects")
        assert 3 <= len(label[key]) <= 6
        sizes.add(len(label[key]))
        anchor = "company" if key == "experience" else "name"
        positions = [row["input"].index(item[anchor]) for item in label[key]]
        assert positions == sorted(positions)
        sources = {int(item[anchor].split()[-1].split("-")[0]) for item in label[key]}
        assert 2 <= len(sources) <= 3
        assert row["group"] == base["group"] and row["quality"] == base["quality"]
        assert row["input"].startswith(base["input"].splitlines()[0] + "\n")
        assert row["input"].endswith("SKILLS\nPython\n")
    assert changed_keys == {"experience", "personal_projects"}
    assert sizes == {4, 6}
    # Apart from our deliberate annotation shuffle, no input was mutated.
    assert [r["input"] for r in pool] == [r["input"] for r in before]


@pytest.mark.parametrize("field,value", [
    ("company", "Absent company"), ("job_title", "Absent title"),
    ("description", ["Absent description"]), ("start_date", "01/1900"),
])
def test_recombine_rejects_values_outside_transferred_block(field, value):
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        label = json.loads(row["output"])
        label["experience"][0][field] = value
        row["output"] = json.dumps(label)
        # Values exist in the CV but not in the block being transferred.
        row["input"] += "\n".join(aug._leaves(value)) + "\n"
    assert aug.recombine_sections(rows, random.Random(1), count=5) == []


def test_recombine_accepts_normalized_but_not_verbatim_value():
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        row["input"] = row["input"].replace("Engineer grade", "ENGINEER   GRADE")
        assert not ungrounded(row["input"], json.loads(row["output"]))
    variants = aug.recombine_sections(rows, random.Random(1), count=5)
    assert len(variants) == 5
    for row in variants:
        check(row)


@pytest.mark.parametrize("heading,key", [
    ("PROJECTS", "personal_projects"), ("PROJECT", "personal_projects"),
    ("Projects", "personal_projects"), ("Project", "personal_projects"),
    ("PERSONAL PROJECT", "personal_projects"), ("PERSONAL PROJECTS", "personal_projects"),
    ("Personal Project", "personal_projects"), ("SELECTED PROJECTS", "personal_projects"),
    ("PROJECT EXPERIENCE", "personal_projects"), ("DỰ ÁN", "personal_projects"),
    ("Dự án cá nhân", "personal_projects"), ("✏ Dự án cá nhân", "personal_projects"),
    ("== Du An", "personal_projects"), ("1. • du an ca nhan 02 ==", "personal_projects"),
    ("WORK EXPERIENCE", "experience"), ("Work Experience", "experience"),
    ("EXPERIENCE", "experience"), ("Experience", "experience"),
    ("PROFESSIONAL EXPERIENCE", "experience"), ("KINH NGHIỆM LÀM VIỆC", "experience"),
    ("KINH NGHIỆM", "experience"), ("• kinh nghiem lam viec:", "experience"),
    ("ACTIVITIES", "other"), ("Hoạt động", "other"), ("SOME ACTIVITIES", "other"),
    ("CAREER OBJECTIVE", "objective"), ("CAREER OBJECTTIVES", "objective"),
    ("TECHNICAL SKILLS", "skills"), ("SKILLS & TOOLS", "skills"),
    ("EDUCATION", "education"), ("HỌC VẤN", "education"),
    ("CERTIFICATIONS", "certificates"), ("AWARDS", "honours"),
    ("LANGUAGES", "languages"), ("SUMMARY", "objective"), ("PROFILE", "objective"),
    ("ABOUT ME", "objective"), ("CONTACT", "other"), ("THÔNG TIN CÁ NHÂN", "other"),
    ("INTERESTS", "other"), ("REFERENCES", "other"),
])
def test_heading_recognition(heading, key):
    assert aug._sections([heading + "\n"]) == [(0, key)]


def test_all_v7_headings_remain_section_boundaries():
    for key, headings in aug.V7_HEADINGS.items():
        for heading in headings:
            assert aug._sections([heading.lower()]) == [(0, key)]


@pytest.mark.parametrize("line", [
    "Experience: Engineer", "Project experience building tools", "Project: Experience",
    "Technical: Skills", "PROJECTS" + "=" * 33 + "=", "An education story",
])
def test_heading_rejects_inline_prose_and_long_lines(line):
    assert aug._sections([line]) == []


def test_wrapped_labels_and_anchors_are_grounded_and_ordered():
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        label = json.loads(row["output"])
        for item in label["experience"]:
            name, description = item["company"], item["description"][0]
            row["input"] = row["input"].replace(name, name.replace(" company ", "\ncompany   "))
            row["input"] = row["input"].replace(
                description, "• " + description.replace(" fictional ", "\nfictional   ")
            )
            assert description not in row["input"]
        label["experience"].reverse()
        row["output"] = json.dumps(label)
    variants = aug.recombine_sections(rows, random.Random(1), count=5)
    assert len(variants) == 5
    for row in variants:
        check(row)
        names = [item["company"] for item in json.loads(row["output"])["experience"]]
        positions = [normalize(row["input"]).find(normalize(find_span(name, row["input"])))
                     for name in names]
        assert positions == sorted(positions)


@pytest.mark.parametrize("heading", ["✏ Dự án cá nhân", "== Du An", "01. project experience 02"])
def test_new_headings_work_for_recombine_and_swap(heading):
    rows = [cv(n, jobs=0) for n in range(3)]
    for row in rows:
        row["input"] = row["input"].replace("PROJECTS", heading)
    variants = aug.recombine_sections(rows, random.Random(1), count=5)
    assert len(variants) == 5
    for row in variants:
        check(row)
    swapped = aug.swap_headers(rows[0], random.Random(1))
    check(swapped)
    assert heading not in swapped["input"]


def test_normalized_boundaries_protect_other_labels_and_repeated_sections():
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        row["input"] = row["input"].replace("SKILLS", "• technical skills")
    assert len(aug.recombine_sections(rows, random.Random(1), count=5)) == 5
    for row in rows:
        row["input"] = row["input"].replace("EXPERIENCE\n", "Experience\n• kinh nghiem\n")
    assert aug.recombine_sections(rows, random.Random(1)) == []
    assert aug.swap_headers(rows[0], random.Random(1), reverse_probability=1) is None


def test_recombine_repeated_headings_and_shared_labels_fail_closed():
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        row["input"] = row["input"].replace("EXPERIENCE\n", "EXPERIENCE\nEXPERIENCE\n")
    assert aug.recombine_sections(rows, random.Random(1)) == []
    rows = [cv(n, projects=0) for n in range(3)]
    for row in rows:
        label = json.loads(row["output"])
        label["objective"] = label["experience"][0]["company"]
        row["output"] = json.dumps(label)
    assert aug.recombine_sections(rows, random.Random(1)) == []


def test_recombine_never_uses_dev_test_or_same_group(pool):
    for index, row in enumerate(pool):
        row["split"] = "dev" if index % 2 else "test"
    assert aug.recombine_sections(pool, random.Random(1)) == []
    for row in pool:
        row["split"], row["group"] = "train", 1
    assert aug.recombine_sections(pool, random.Random(1)) == []
    for index, row in enumerate(pool):
        row["group"] = index
        row["doc"] = "same-cv"
    assert aug.recombine_sections(pool, random.Random(1)) == []


def test_header_swap_preserves_labels_and_uses_all_headings(pool):
    row = pool[3]
    before = copy.deepcopy(row)
    headers = set()
    for seed in range(30):
        variant = aug.swap_headers(row, random.Random(seed))
        check(variant)
        assert variant["output"] == row["output"]
        assert variant["completion"] == row["completion"]
        new_heading = next(h for h in aug.HEADINGS["experience"]
                           if f"\n{h}\n" in variant["input"])
        assert variant["input"].replace(new_heading, "PROJECTS", 1) == row["input"]
        headers.add(new_heading)
    assert headers == set(aug.HEADINGS["experience"])
    assert row == before


def test_reverse_header_swap_is_lower_probability_and_requires_company():
    row = cv(1, projects=0)
    assert aug.swap_headers(row, random.Random(1), reverse_probability=0) is None
    variant = aug.swap_headers(row, random.Random(1), reverse_probability=1)
    check(variant)
    assert json.loads(variant["output"]) == json.loads(row["output"])
    default_count = sum(aug.swap_headers(row, random.Random(seed)) is not None
                        for seed in range(100))
    assert 0 < default_count < 40
    label = json.loads(row["output"])
    label["experience"][0]["company"] = None
    row["output"] = json.dumps(label)
    assert aug.swap_headers(row, random.Random(1), reverse_probability=1) is None
    row["split"] = "dev"
    assert aug.swap_headers(row, random.Random(1)) is None


class CharTokenizer:
    """One character per token for precise boundary checks, no model/cache."""

    def encode(self, text, add_special_tokens=False):
        assert add_special_tokens is False
        return list(text)


def test_oversample_once_real_train_only_and_both_length_modes():
    rows = [cv(0, jobs=3, projects=0), cv(1, jobs=0, projects=4), cv(2, jobs=1)]
    before = copy.deepcopy(rows)
    variants = aug.oversample(rows + [rows[0]])
    assert len(variants) == 2
    for original, variant in zip(rows, variants):
        check(variant)
        assert variant["input"] == original["input"]
        assert variant["output"] == original["output"]
        assert variant["id"] != original["id"]
    assert rows == before
    assert len(aug.oversample(rows, long_chars=1)) == 3
    assert len(aug.oversample(rows, CharTokenizer(), long_tokens=1)) == 3
    assert aug.oversample([dict(rows[0], split="dev"), dict(rows[1], source="aug")]) == []


def test_build_deterministic_preserves_existing_and_meets_target(pool):
    existing = pool + [dict(pool[0], id="old-augmentation", source="real_aug:layout")]
    before = copy.deepcopy((pool, existing))
    result = aug.build(pool, existing, random.Random(20261205))
    assert result == aug.build(pool, existing, random.Random(20261205))
    rows, summary = result
    assert rows[:len(existing)] == existing
    assert 120 <= summary["new_rows"] <= 200
    assert summary["new_rows"] == sum(summary["by_kind"].values())
    assert summary["total_rows"] == len(rows)
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({(r["input"], r["output"]) for r in rows[len(existing):]}) == summary["new_rows"]
    for row in rows[len(existing):]:
        check(row)
    assert (pool, existing) == before


def test_build_oversampling_count_and_train_membership(pool):
    long = cv(9, jobs=3, projects=4)
    pool += [long]
    dev = dict(cv(99), split="dev")
    rows, summary = aug.build(pool + [dev], pool, random.Random(1), target_new=30)
    assert summary["by_kind"]["oversample"] == 1
    assert all(row["doc"] != dev["doc"] for row in rows)
    with pytest.raises(ValueError, match="outside train membership"):
        aug.build(pool, pool + [dev], random.Random(1))
    with pytest.raises(ValueError, match="outside train membership"):
        aug.build(pool, [dict(pool[0], group=10000)], random.Random(1))


@pytest.mark.parametrize("tokenizer", [None, CharTokenizer()])
def test_build_full_example_length_cap_and_boundary(pool, tokenizer):
    lengths = [aug._length(row["prompt"] + row["completion"], tokenizer) for row in pool]
    limit = min(lengths)
    rows, summary = aug.build(pool, pool, random.Random(1), tokenizer, max_len=limit,
                              target_new=5)
    assert rows
    assert rows[:len(pool)] == pool
    assert all(aug._length(row["prompt"] + row["completion"], tokenizer) <= limit
               for row in rows[len(pool):])
    assert summary["rejected"]["too_long"] > 0
    assert summary["existing_rows"] == len(pool)
    assert summary["shortfall"] > 0
    if tokenizer is None:
        assert "unverified" in summary["length_method"]


@pytest.mark.parametrize("tokenizer", [None, CharTokenizer()])
def test_existing_rows_are_never_length_checked_or_deduplicated(pool, tokenizer):
    existing = pool + [copy.deepcopy(pool[0])]
    rows, summary = aug.build(pool, existing, random.Random(1), tokenizer,
                              max_len=1, target_new=5)
    assert rows == existing
    assert summary["existing_rows"] == len(existing)
    assert summary["new_rows"] == 0
    assert summary["rejected"]["too_long"] > 0
    assert summary["rejected"]["duplicate"] == 0


def test_empty_and_tiny_pools():
    rows, summary = aug.build([], [], random.Random(1))
    assert rows == [] and summary["shortfall"] == 160
    assert aug.recombine_sections([cv(1)], random.Random(1)) == []
    assert aug.build([], [], random.Random(1), target_new=0)[1]["shortfall"] == 0


@pytest.mark.parametrize("flags,name", [
    ([], cli.TOKENIZER), (["--tokenizer"], cli.TOKENIZER),
    (["--tokenizer", "synthetic/tokenizer"], "synthetic/tokenizer"),
    (["--no-tokenizer"], None),
])
def test_cli_only_synthetic_paths(tmp_path, pool, monkeypatch, flags, name):
    def load_tokenizer(actual_name):
        assert actual_name == name
        return CharTokenizer() if actual_name else None

    monkeypatch.setattr(cli, "load_tokenizer", load_tokenizer)
    train, existing = tmp_path / "train.jsonl", tmp_path / "train_aug.jsonl"
    out, summary_path = tmp_path / "out.jsonl", tmp_path / "summary.json"
    for path in (train, existing):
        path.write_text("".join(json.dumps(row) + "\n" for row in pool), encoding="utf-8")
    args = ["--train", str(train), "--train-aug", str(existing), "--out", str(out),
            "--summary", str(summary_path), "--target-new", "24", "--max-len", "20000",
            *flags]
    summary = cli.main(args)
    first = out.read_bytes(), summary_path.read_bytes()
    assert summary["seed"] == 20261205
    assert summary["new_rows"] == 24
    assert summary["length_method"].startswith("tokenizer:" if name else "estimate:")
    assert json.loads(summary_path.read_text()) == summary
    cli.main(args)
    assert (out.read_bytes(), summary_path.read_bytes()) == first
    for row in [json.loads(line) for line in out.read_text().splitlines()][len(pool):]:
        check(row)
    with pytest.raises(SystemExit):
        cli.main(["--train", str(train), "--out", str(train)])


def test_tokenizer_local_only_and_missing_cache(monkeypatch):
    calls = []

    def missing(name, **kwargs):
        calls.append((name, kwargs))
        raise OSError("Synthetic missing local tokenizer")

    module = types.SimpleNamespace(AutoTokenizer=types.SimpleNamespace(from_pretrained=missing))
    monkeypatch.setitem(sys.modules, "transformers", module)
    assert cli.load_tokenizer(None) is None
    assert cli.load_tokenizer(cli.TOKENIZER) is None
    assert calls == [(cli.TOKENIZER, {"local_files_only": True})]


def test_tokenizer_local_cache_success(monkeypatch):
    tokenizer = CharTokenizer()

    def cached(name, **kwargs):
        assert name == cli.TOKENIZER
        assert kwargs == {"local_files_only": True}
        return tokenizer

    module = types.SimpleNamespace(AutoTokenizer=types.SimpleNamespace(from_pretrained=cached))
    monkeypatch.setitem(sys.modules, "transformers", module)
    assert cli.load_tokenizer(cli.TOKENIZER) is tokenizer


@pytest.mark.parametrize("kwargs", [{"max_len": 0}, {"target_new": -1},
                                     {"recombine_fraction": 2}])
def test_invalid_build_limits(kwargs):
    with pytest.raises(ValueError):
        aug.build([], [], random.Random(1), **kwargs)
