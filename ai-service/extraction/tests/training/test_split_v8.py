from training.split_v8 import group_people, quality, select_split
import pytest
import json
from app.services.prompt_v7 import SCHEMA


def test_quality_direction_grounding_and_format():
    label = json.loads(SCHEMA)
    text = "EDUCATION\nSKILLS\nWORK EXPERIENCE\nLANGUAGES\nPROJECTS\n"
    clean = quality(text, label, .99, pdf_text=text)
    poor = quality(text, label, .4, True, pdf_text="broken")
    assert clean["total"] > poor["total"]
    assert clean["label_score"] == 40
    assert poor["label_score"] == 0
    assert clean["standard_headings"] == 5
    label["personal_info"]["email"] = "invented@example.org"
    assert quality(text, label, .99)["ungrounded"] == 1


def test_person_union_transitive_contacts_names_and_old_groups():
    def row(i, text="", name=None, **extra):
        return dict(doc=f"fake-{i}", input=text, group=i,
                    label={"personal_info": {"full_name": name}}, **extra)
    rows = [
        row(0, "github.com/fictional-dev", old_group="legacy"),
        row(1, "GITHUB.COM/Fictional-Dev\n+84 912 345 678"),
        row(2, "0912.345.678\nmade.up@example.org"),
        row(3, "made.up@another.org", "Đặng Hư Cấu"),
        row(4, name="Dang Hu Cau"),
        row(5, old_group="legacy"),
        row(6, "github.com/unrelated-dev", "Another Person"),
    ]
    groups = group_people(rows)
    assert len({groups[f"fake-{i}"] for i in range(6)}) == 1
    assert groups["fake-6"] != groups["fake-0"]
    assert group_people(list(reversed(rows))) == groups


def test_forced_train_blocks_retained_test_and_its_entire_group():
    rows = [dict(doc=f"fake-{i}", group=i) for i in range(8)]
    rows[7]["group"] = 6
    scores = {r["doc"]: {"total": i} for i, r in enumerate(rows)}
    split = select_split(rows, scores, {"fake-0"}, 2, 1,
                         fixed_dev={"fake-0"}, previous_test={"fake-7", "fake-5"},
                         forced_train={"fake-6"})
    assert split["test"] == ["fake-4", "fake-5"]
    assert {"fake-6", "fake-7"} <= set(split["train"])


def test_top_quality_not_random_and_preserve_dev():
    rows = [dict(doc=f"fake-{i}", group=i) for i in range(12)]
    scores = {r["doc"]: {"total": i} for i, r in enumerate(rows)}
    split = select_split(rows, scores, {"fake-0", "fake-11"}, 4, 2)
    assert set(split["test"]) == {f"fake-{i}" for i in range(8, 12)}
    assert "fake-0" in split["dev"]
    assert split == select_split(rows, scores, {"fake-0", "fake-11"}, 4, 2)
    assert len(split["train"]) == 6
    assert not set(split["train"]) & set(split["dev"] + split["test"])


def test_whole_person_groups_and_stable_ties():
    rows = [dict(doc=f"fake-{i}", group=i//2) for i in range(10)]
    scores = {r["doc"]: {"total": 100-i} for i, r in enumerate(rows)}
    split = select_split(rows, scores, {"fake-8", "fake-9"}, 4, 2)
    assert split["test"] == ["fake-0", "fake-1", "fake-2", "fake-3"]
    for group in range(5):
        parts = [p for p in ("train", "dev", "test") if f"fake-{2*group}" in split[p]]
        assert f"fake-{2*group+1}" in split[parts[0]]
    with pytest.raises(ValueError, match="exactly"):
        select_split(rows, scores, set(), 3, 2)


def test_duplicates_are_excluded_not_reassigned_to_train():
    rows = [dict(doc=f"fake-{i}", group=i) for i in range(10)]
    scores = {r["doc"]: {"total": i} for i, r in enumerate(rows)}
    result = select_split(rows, scores, {"fake-0"}, 3, 2,
                          excluded_duplicates=["fake-9", "fake-8"])
    assert result["test"] == ["fake-5", "fake-6", "fake-7"]
    assert result["excluded_duplicates"] == ["fake-8", "fake-9"]
    assert all(not set(result[p]) & {"fake-8", "fake-9"} for p in ("train", "dev", "test"))
    assert len(result["train"]) == 3


def test_load_real_obeys_exclusions_for_all_consumers(tmp_path):
    from training.split_v8 import load_real
    from training.synth.compose_v7c import write_json, write_jsonl

    label = json.loads(SCHEMA)
    for directory in ("labels_v7/out", "ft_compare", "retrain_v8"):
        (tmp_path / directory).mkdir(parents=True)
    for part in ("train", "dev"):
        folder = tmp_path / "retrain_v7/full"
        folder.mkdir(parents=True, exist_ok=True)
        write_jsonl(folder / f"{part}.jsonl", [
            dict(doc=f"fake-{part}", source="real", input="CV", quality="ok", group=part)])
        write_json(tmp_path / f"labels_v7/out/fake-{part}.json", dict(label=label))
    write_jsonl(tmp_path / "ft_compare/gold_reviewed_unseen_v7conv.jsonl", [
        dict(id="fake-test", input="CV", output=label)])
    write_json(tmp_path / "retrain_v8/split.json",
               dict(excluded_duplicates=["fake-train", "fake-test"]))
    rows, dev, test = load_real(tmp_path)
    assert [r["doc"] for r in rows] == ["fake-dev"]
    assert dev == {"fake-dev"} and test == set()
    assert len(load_real(tmp_path, excluded_duplicates=())[0]) == 3
    with pytest.raises(ValueError, match="Unknown excluded"):
        load_real(tmp_path, excluded_duplicates=["missing"])


def test_replacements_preserve_dev_quality_and_force_ocr_groups_to_train():
    rows = [dict(doc=f"fake-{i}", group=i) for i in range(12)]
    rows[10]["group"] = 9
    scores = {r["doc"]: {"total": i} for i, r in enumerate(rows)}
    split = select_split(
        rows, scores, {"fake-8"}, 3, 1, excluded_duplicates=["fake-11"],
        not_test_ocr=["fake-9"], fixed_dev={"fake-8"},
        previous_test={"fake-11", "fake-9", "fake-7"},
        eligible_test={"fake-7", "fake-6", "fake-4"})
    assert split["test"] == ["fake-4", "fake-6", "fake-7"]
    assert split["dev"] == ["fake-8"]
    assert {"fake-9", "fake-10"} <= set(split["train"])
    assert all("fake-11" not in split[p] for p in ("train", "dev", "test"))
