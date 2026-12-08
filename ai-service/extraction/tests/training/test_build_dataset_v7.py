"""Synthetic-only tests for v7 splitting, leakage prevention and serialization."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import sys
import types
from collections import Counter

import pytest

from app.services import prompt as prompt_v7
from training import build_dataset_v7 as builder


def label_for(number):
    return {
        "personal_info": {"full_name": f"Synthetic Person {number}", "email": None,
                          "phone": None, "github_url": None},
        "objective": None,
        "education": [{"school": f"Synthetic School {number}", "major": None,
                       "start_year": None, "end_year": None, "gpa": None}],
        "experience": [{"company": f"Synthetic Company {number}", "job_title": None,
                        "start_date": None, "end_date": None, "description": []}],
        "personal_projects": [], "skills": [], "certificates": [], "honours": [],
        "languages": [],
    }


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    """All paths, labels and CVs are fictional and confined to tmp_path."""
    data = tmp_path / "data"
    base = data / "labels_v7"
    (base / "inputs").mkdir(parents=True)
    (base / "out").mkdir()
    texts = {}
    labels = {}
    for n in range(1, 37):
        doc = f"pdf-{n:03d}"
        label = label_for(n)
        text = (" \r\n" + " ".join(f"fiction{n}word{i}" for i in range(60))
                + f"\nSynthetic Person {n}\nSynthetic School {n}\nSynthetic Company {n}\r\n ")
        if n in (2, 3):
            text += "\nsynthetic-link@example.test"
        texts[doc], labels[doc] = text, label
    # A transitive name -> contact -> text group spanning four documents.
    texts["pdf-004"] = texts["pdf-003"]
    texts["pdf-035"] += "\nfixed-contact@example.test"
    for doc in texts:
        (base / "inputs" / f"{doc}.txt").write_bytes(texts[doc].encode("utf-8"))
        (base / "out" / f"{doc}.json").write_text(
            json.dumps({"id": doc, "quality": "ok" if int(doc[-3:]) % 3 else "review",
                        "label": labels[doc], "review_notes": []}), encoding="utf-8")
    # An excluded CV needs no input/label file at all.
    (base / "pool.json").write_text(json.dumps(list(texts) + ["pdf-037"]), encoding="utf-8")
    (base / "review_log.json").write_text(
        json.dumps({"excluded": {"pdf-037": "synthetic exclusion"}}), encoding="utf-8")
    mapping = tmp_path / "mapping.csv"
    mapping.write_text(
        "new_number,person\n" + "".join(
            f"{n},{'Đặng Ánh' if n == 1 else 'dang anh' if n == 2 else f'Person {n}'}\n"
            for n in range(1, 37)), encoding="utf-8")
    fixed_dir = data / "ft_compare"
    fixed_dir.mkdir()
    fixed = [
        {"id": "fixed-1", "input": "Unrelated heldout fixed-contact@example.test",
         "output": json.dumps(label_for(901))},
        {"id": "fixed-2", "input": texts["pdf-036"], "label": label_for(902)},
    ]
    for name, row in zip(("gold_reviewed_unseen", "gold_overlap"), fixed):
        (fixed_dir / f"{name}.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")

    calls = []

    def schema_errors(label):
        if not isinstance(label, dict) or set(label) != set(prompt_v7.TOP_KEYS):
            return ["synthetic schema failure"]
        if label["objective"] == "INVALID":
            return ["private synthetic value must not appear in exception"]
        return []

    def ungrounded(text, label):
        return ["synthetic ungrounded"] if "UNGROUNDED" in text else []

    def make_variant(text, label, rng, forbidden):
        calls.append((text, copy.deepcopy(label), set(forbidden)))
        return text + f"\nSyntheticAug {rng.randrange(100000)}", label, "synthetic_swap"

    monkeypatch.setitem(sys.modules, "training.label_check", types.SimpleNamespace(
        schema_errors=schema_errors, ungrounded=ungrounded))
    monkeypatch.setitem(sys.modules, "training.augment_v7", types.SimpleNamespace(
        make_variant=make_variant))
    args = argparse.Namespace(data=data, out=tmp_path / "built", mapping=mapping, folds=5, seed=42)
    return args, texts, labels, calls


def run(args, counter=None):
    return builder.build(args, token_counter=counter or (lambda text: len(text) // 3))


def test_person_disjoint_folds_and_record_contract(dataset):
    args, texts, labels, calls = dataset
    summary = run(args)
    tested = Counter()
    group_ids = set()
    for k in range(5):
        folder = args.out / f"fold{k}"
        splits = {name: load(folder / f"{name}.jsonl") for name in ("train", "dev", "test")}
        groups = {name: {r["group"] for r in rows} for name, rows in splits.items()}
        assert groups["train"].isdisjoint(groups["dev"] | groups["test"])
        assert groups["dev"].isdisjoint(groups["test"])
        assert all(splits.values())
        tested.update(r["doc"] for r in splits["test"])
        for rows in splits.values():
            for row in rows:
                assert set(row) == {"id", "source", "doc", "group", "quality", "input",
                                    "output", "prompt", "completion"}
                assert row["source"] == "real"
                assert row["id"] == f"v7-{row['doc']}"
                assert row["input"] == texts[row["doc"]]
                assert row["prompt"] == prompt_v7.render_prompt(row["input"])
                assert row["completion"] == prompt_v7.render_target(json.loads(row["output"]))
                assert row["output"] == json.dumps(labels[row["doc"]], ensure_ascii=False,
                                                    separators=(",", ":"))
                assert isinstance(row["group"], int)
                if row["doc"] in {"pdf-001", "pdf-002", "pdf-003", "pdf-004"}:
                    group_ids.add(row["group"])
    assert len(group_ids) == 1
    assert tested == Counter({f"pdf-{n:03d}": 1 for n in range(1, 35)})
    fold_sizes = [summary["splits"][f"fold{k}"]["splits"]["test"]["cvs"] for k in range(5)]
    assert max(fold_sizes) - min(fold_sizes) <= 1
    for k in range(5):
        stats = summary["splits"][f"fold{k}"]["splits"]["test"]
        assert abs(stats["quality"].get("ok", 0) / stats["cvs"] - 2 / 3) < 0.25
    full = args.out / "full"
    train, dev = load(full / "train.jsonl"), load(full / "dev.jsonl")
    assert len(dev) == 15
    assert {r["group"] for r in train}.isdisjoint(r["group"] for r in dev)
    assert not (full / "test.jsonl").exists()
    assert calls


def test_fixed_leaks_exclusions_and_group_propagation(dataset):
    args, _, _, _ = dataset
    # Same person as the direct contact leak, without shared text/contact.
    with args.mapping.open("a", encoding="utf-8") as stream:
        stream.write("34,Person 35\n")
    summary = run(args)
    dropped = {row["doc"]: row for row in summary["excluded"]}
    assert dropped["pdf-037"]["reason"] == "review_excluded"
    assert dropped["pdf-035"]["links"] == ["fixed_test_contact"]
    assert dropped["pdf-036"]["links"] == ["fixed_test_jaccard"]
    assert dropped["pdf-034"]["links"] == ["same_person_group"]
    for path in args.out.rglob("*.jsonl"):
        assert not ({row["doc"] for row in load(path)} & set(dropped))


def test_fixed_person_from_mapping_excludes_transitive_group(dataset):
    args, _, _, _ = dataset
    with args.mapping.open("a", encoding="utf-8") as stream:
        stream.write("99, ĐẶNG ÁNH \n")
    path = args.data / "ft_compare/gold_overlap.jsonl"
    path.write_text(json.dumps({"id": "pdf-099", "input": "Different anonymized content",
                                "label": label_for(999)}) + "\n", encoding="utf-8")
    summary = run(args)
    dropped = {row["doc"]: row for row in summary["excluded"]}
    assert dropped["pdf-001"]["links"] == ["fixed_test_person"]
    assert dropped["pdf-002"]["links"] == ["fixed_test_person"]
    assert dropped["pdf-003"]["links"] == ["same_person_group"]
    assert dropped["pdf-004"]["links"] == ["same_person_group"]
    for path in args.out.rglob("*.jsonl"):
        assert not ({r["doc"] for r in load(path)} & {"pdf-001", "pdf-002", "pdf-003", "pdf-004"})


def test_augmentation_only_train_forbidden_entities_and_rng(dataset):
    args, texts, labels, calls = dataset
    run(args)
    cursor = 0
    observed = {}
    for name in [f"fold{k}" for k in range(5)] + ["full"]:
        folder = args.out / name
        train, augmented = load(folder / "train.jsonl"), load(folder / "train_aug.jsonl")
        train_docs = {r["doc"] for r in train}
        assert len(augmented) == 2 * len(train)
        assert {r["id"] for r in train} <= {r["id"] for r in augmented}
        for original, call in zip(train, calls[cursor:cursor + len(train)]):
            text, label, forbidden = call
            assert text == original["input"]
            assert label == labels[original["doc"]]
            expected = builder._entities(label_for(901)) | builder._entities(label_for(902))
            for doc in texts.keys() - train_docs:
                expected |= builder._entities(labels[doc])
            assert forbidden == expected
        cursor += len(train)
        for row in augmented:
            if row["source"] == "real":
                continue
            doc = row["doc"]
            assert doc in train_docs
            assert row["source"] == "real_aug:synthetic_swap"
            assert row["id"] == f"v7-{doc}-aug"
            expected = random.Random(f"{args.seed}-{doc}").randrange(100000)
            assert row["input"] == texts[doc] + f"\nSyntheticAug {expected}"
            assert row["prompt"] == prompt_v7.render_prompt(row["input"])
            assert row["input"] == observed.setdefault(doc, row["input"])
        for split in ("dev", "test"):
            path = folder / f"{split}.jsonl"
            if path.exists():
                assert all(r["source"] == "real" and not r["id"].endswith("-aug")
                           for r in load(path))
    assert cursor == len(calls)


def test_deterministic_outputs_and_summary_hashes(dataset):
    args, _, _, _ = dataset
    first = run(args)
    snapshots = {p.relative_to(args.out): p.read_bytes() for p in args.out.rglob("*") if p.is_file()}
    args.out = args.out.parent / "second"
    second = run(args)
    assert first == second
    assert snapshots == {p.relative_to(args.out): p.read_bytes()
                         for p in args.out.rglob("*") if p.is_file()}
    assert len(first["sha256"]) == 23
    for relative, digest in first["sha256"].items():
        assert hashlib.sha256((args.out / relative).read_bytes()).hexdigest() == digest
        name, filename = relative.split("/")
        stats = first["splits"][name]["splits"][filename.removesuffix(".jsonl")]
        rows = load(args.out / relative)
        lengths = sorted(len(r["prompt"] + r["completion"]) // 3 for r in rows)
        assert stats["records"] == len(rows)
        assert stats["tokens"]["min"] == min(lengths)
        assert stats["tokens"]["max"] == max(lengths)
        assert sum(stats["quality"].values()) == len(rows)
        assert sum(stats["augmentation_by_kind"].values()) == sum(r["source"] != "real" for r in rows)


def test_label_normalization_and_schema_failure(dataset):
    args, _, _, _ = dataset
    label = label_for(1)
    label["personal_info"] = dict(reversed(list(label["personal_info"].items())))
    label["personal_info"]["full_name"] = "  Synthetic Person 1 \n"
    label["skills"] = [" Python ", "Python", "SQL", " SQL "]
    label["certificates"] = [" A ", "A"]
    label["honours"] = [" B ", "B"]
    label["experience"][0]["description"] = [" bullet ", " bullet "]
    normalized = builder.normalize_label(dict(reversed(list(label.items()))))
    assert list(normalized) == list(prompt_v7.TOP_KEYS)
    assert list(normalized["personal_info"]) == list(builder.PERSONAL_INFO_KEYS)
    assert list(normalized["education"][0]) == list(builder.ITEM_KEYS["education"])
    assert normalized["personal_info"]["full_name"] == "Synthetic Person 1"
    assert normalized["skills"] == ["Python", "SQL"]
    assert normalized["certificates"] == ["A"]
    assert normalized["honours"] == ["B"]
    assert normalized["experience"][0]["description"] == ["bullet", "bullet"]
    assert label["skills"][0] == " Python "  # No in-place mutation.
    path = args.data / "labels_v7/out/pdf-001.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["label"]["objective"] = "INVALID"
    path.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ValueError, match=r"pdf-001: schema_errors failed \(1 errors\)") as error:
        run(args)
    assert "private" not in str(error.value)
    assert not args.out.exists()


def test_overlength_and_invalid_augmentations_are_dropped(dataset, monkeypatch):
    args, _, _, _ = dataset
    args.max_tokens = 4096
    path = args.data / "labels_v7/inputs/pdf-010.txt"
    path.write_text(path.read_text(encoding="utf-8") + "\nTOO_LONG", encoding="utf-8")

    def make_variant(text, label, rng, forbidden):
        n = int(label["personal_info"]["full_name"].split()[-1])
        if n % 4 == 0:
            return None
        if n % 4 == 1:
            label["objective"] = "INVALID"
        if n % 4 == 2:
            text += "UNGROUNDED"
        if n % 4 == 3:
            text += "LONG_AUG"
        return text, label, "invalid"

    monkeypatch.setattr(sys.modules["training.augment_v7"], "make_variant", make_variant)
    summary = run(args, lambda text: 4097 if "TOO_LONG" in text or "LONG_AUG" in text else 4096)
    assert {"doc": "pdf-010", "reason": "too_long", "tokens": 4097} in summary["excluded"]
    reasons = set()
    for name, details in summary["splits"].items():
        reasons.update(r["reason"] for r in details["augmentation_rejected"])
        assert details["augmentation_rejected_by_reason"] == dict(
            Counter(r["reason"] for r in details["augmentation_rejected"]))
        assert sorted(load(args.out / name / "train_aug.jsonl"), key=lambda r: r["id"]) == sorted(
            load(args.out / name / "train.jsonl"), key=lambda r: r["id"])
        for path in (args.out / name).glob("*.jsonl"):
            assert all(r["doc"] != "pdf-010" for r in load(path))
    assert reasons == {"augmentation_schema", "augmentation_ungrounded", "augmentation_too_long"}


def test_augmentation_compares_ungrounded_counts_with_original(dataset, monkeypatch):
    args, _, _, _ = dataset
    path = args.data / "labels_v7/inputs/pdf-011.txt"
    path.write_text(path.read_text(encoding="utf-8") + "\nORIGINAL_UNGROUNDED", encoding="utf-8")
    monkeypatch.setattr(sys.modules["training.label_check"], "ungrounded",
                        lambda text, label: ["original"] * ("ORIGINAL_UNGROUNDED" in text)
                        + ["new"] * ("ADDED_UNGROUNDED" in text))

    def make_variant(text, label, rng, forbidden):
        n = int(label["personal_info"]["full_name"].split()[-1])
        return text + ("\nADDED_UNGROUNDED" if n == 12 else ""), label, "synthetic"

    monkeypatch.setattr(sys.modules["training.augment_v7"], "make_variant", make_variant)
    summary = run(args)
    assert summary["ungrounded_original"] == 1
    for name, details in summary["splits"].items():
        train = load(args.out / name / "train.jsonl")
        augmented = load(args.out / name / "train_aug.jsonl")
        if any(r["doc"] == "pdf-011" for r in train):
            assert any(r["id"] == "v7-pdf-011-aug" for r in augmented)
        if any(r["doc"] == "pdf-012" for r in train):
            assert {"doc": "pdf-012", "reason": "augmentation_ungrounded"} in details["augmentation_rejected"]


@pytest.mark.parametrize("folds", [2, 3, 7])
def test_configurable_folds_and_seed(dataset, folds):
    args, _, _, _ = dataset
    args.folds, args.seed = folds, 123
    summary = run(args)
    assert summary["folds"] == folds
    assert summary["seed"] == 123
    tested = Counter(row["doc"] for k in range(folds)
                     for row in load(args.out / f"fold{k}/test.jsonl"))
    assert tested == Counter({f"pdf-{n:03d}": 1 for n in range(1, 35)})


def test_input_only_fixed_rows_resolve_local_labels_or_report_missing(dataset):
    args, _, labels, calls = dataset
    paths = sorted((args.data / "ft_compare").glob("*.jsonl"))
    fixed = [{"id": "pdf-036", "input": "Unrelated fixed example"},
             {"id": "missing-label", "input": "Another unrelated example"}]
    for path, row in zip(paths, fixed):
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    # A local label must contribute to forbidden even without text/contact overlap.
    labels["pdf-036"]["personal_info"]["full_name"] = "Synthetic Local Fixed Name"
    path = args.data / "labels_v7/out/pdf-036.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["label"] = labels["pdf-036"]
    path.write_text(json.dumps(meta), encoding="utf-8")
    summary = run(args)
    assert summary["fixed_test_missing_labels"] == 1
    assert any(r["doc"] == "pdf-036" and r["links"] == ["fixed_test_id", "fixed_test_person"]
               for r in summary["excluded"])
    assert all("Synthetic Local Fixed Name" in forbidden for _, _, forbidden in calls)


def test_tokenizer_local_only_and_fallback(monkeypatch):
    calls = []

    class Tokenizer:
        def __len__(self):
            return 100000

        def encode(self, text, **kwargs):
            return [1, 2, 3]

    def from_pretrained(name, **kwargs):
        calls.append((name, kwargs))
        return Tokenizer()

    auto = types.SimpleNamespace(from_pretrained=from_pretrained)
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(AutoTokenizer=auto))
    count, method = builder._token_counter()
    assert count("synthetic") == 3
    assert calls == [(builder.TOKENIZER, {"local_files_only": True})]
    assert "local_files_only=True" in method

    def unavailable(*args, **kwargs):
        raise OSError("No local cache")

    monkeypatch.setattr(auto, "from_pretrained", unavailable)
    with pytest.raises(OSError, match="No local cache"):
        builder._token_counter()

    monkeypatch.setitem(sys.modules, "transformers", None)
    count, method = builder._token_counter()
    assert count("1234567") == 2
    assert "len(chars)//3" in method
    assert "transformers import unavailable" in method


@pytest.mark.parametrize(("size", "encoded", "message"), [
    (1, [1], "vocabulary size 1"),
    (100000, [], "encoded to zero tokens"),
])
def test_tokenizer_sanity_checks(monkeypatch, size, encoded, message):
    class Tokenizer:
        def __len__(self):
            return size

        def encode(self, text, **kwargs):
            assert text == "hello world"
            assert kwargs == {"add_special_tokens": False}
            return encoded

    auto = types.SimpleNamespace(from_pretrained=lambda *args, **kwargs: Tokenizer())
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(AutoTokenizer=auto))
    with pytest.raises(ValueError, match=message):
        builder._token_counter()


def test_nonempty_split_with_zero_tokens_raises(dataset, monkeypatch):
    args, _, _, _ = dataset

    class Tokenizer:
        def __len__(self):
            return 100000

        def encode(self, text, **kwargs):
            return [1] if text == "hello world" else []

    auto = types.SimpleNamespace(from_pretrained=lambda *args, **kwargs: Tokenizer())
    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(AutoTokenizer=auto))
    with pytest.raises(ValueError, match=r"fold0/train has records but max tokens is 0"):
        builder.build(args)
    assert not (args.out / "summary.json").exists()


def test_empty_retained_dataset_and_cli_counts_only(dataset, monkeypatch, capsys):
    args, _, _, _ = dataset
    args.max_tokens = 4096
    summary = run(args, lambda text: 4097)
    assert summary["retained_cvs"] == 0
    for path in args.out.rglob("*.jsonl"):
        assert path.read_bytes() == b""
    for details in summary["splits"].values():
        for stats in details["splits"].values():
            assert stats["tokens"] == {"min": None, "median": None, "max": None}
    with pytest.raises(ValueError, match="at least 2"):
        args.folds = 1
        run(args)
    monkeypatch.setattr(builder, "build", lambda args: summary)
    builder.main(["--out", str(args.out), "--folds", "5", "--seed", "42"])
    printed = json.loads(capsys.readouterr().out)
    assert printed == {"retained_cvs": 0, "retained_groups": 0, "excluded": 37, "files": 23}


def test_custom_max_tokens_excludes_long_samples(dataset):
    args, _, _, _ = dataset
    args.max_tokens = 10
    summary = run(args, lambda text: len(text))
    assert summary["max_tokens"] == 10
    assert any(row["reason"] == "too_long" for row in summary["excluded"])
