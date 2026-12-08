"""Composition tests use invented labels only."""
from collections import Counter
from copy import deepcopy
import json

import pytest

from training.synth.compose_v7c import (
    audit_profiles, compose, content_overlap, fictional_info, load_sources, non_overlapping,
    personal_values,
)
from app.services.prompt_v7 import SCHEMA


def fake_label(i):
    label = json.loads(SCHEMA)
    label["personal_info"] = dict(zip(label["personal_info"], [
        f"Invented Person {i}", f"fixture{i}@example.org", f"090{i:07d}",
        f"github.com/fixture-{i}",
    ]))
    label["objective"] = f"Fictional objective {i}"
    label["education"][0].update(school=f"Imaginary Academy {i}", major=f"Imaginary major {i}",
                                 gpa=f"Fictional grade {i}")
    label["experience"] = [
        dict(company=f"Invented Company {i}-{j}", job_title=f"Fictional role {i}-{j}",
             start_date=str(2010+j*3), end_date=str(2012+j*3),
             description=[f"Invented achievement {i}-{j}"])
        for j in range(2)
    ]
    label["personal_projects"] = []
    label["skills"] = ["Python", f"Imaginary skill {i}", f"Fictional tool {i}", f"Invented method {i}"]
    label["languages"] = [{"language": "English", "note": f"Fictional level {i}"}]
    return label


def pool(n=30):
    return {f"fixture-{i:03d}": {"label": fake_label(i), "lang": "en"}
            for i in range(n)}


def test_seed_cap_provenance_and_distribution():
    sources = pool()
    labels = [s["label"] for s in sources.values()]
    rows = compose(sources, labels, n=20, seed=51)
    assert rows == compose(sources, labels, n=20, seed=51)
    assert rows != compose(sources, labels, n=20, seed=52)
    use = Counter()
    for row in rows:
        docs = set(sum(row["provenance"].values(), []))
        assert 2 <= len(docs) <= 4
        assert docs <= sources.keys()
        use.update(docs)
        assert not personal_values([row["profile"]]) & personal_values(labels)
        assert all(content_overlap(row["profile"], real) <= .8 for real in labels)
        for section, docs in row["provenance"].items():
            value = row["profile"][section]
            if isinstance(value, list):
                assert all(any(item in sources[d]["label"][section] for d in docs)
                           for item in value)
            else:
                assert any(value == sources[d]["label"][section] for d in docs)
    assert max(use.values()) <= 4
    groups = Counter(g for r in rows for g in r["groups"])
    assert groups["multi_exp_interleaved"] >= 8
    assert groups["languages"] >= 8
    assert {"I1", "W1", "L2", "L6"} <= {r["layout"] for r in rows}


def test_collision_retry():
    import random
    first = fictional_info(random.Random(4), 1, set())
    second = fictional_info(random.Random(4), 1, personal_values([{"personal_info": first}]))
    assert not personal_values([{"personal_info": first}]) & personal_values([{"personal_info": second}])


def test_collision_normalizes_phone_country_prefix_and_github_scheme():
    left = {"personal_info": {"phone": "0912 345 678", "github_url": "https://github.com/fictional/"}}
    right = {"personal_info": {"phone": "+84 912345678", "github_url": "github.com/fictional"}}
    assert len(personal_values([left]) & personal_values([right])) >= 2


def test_english_identity_from_authored_english_names():
    import random
    assert fictional_info(random.Random(4), 1, set(), lang="en")["full_name"].isascii()


def test_overlap_and_impossible_pool_fail_closed():
    label = fake_label(1)
    assert content_overlap(label, label) == 1
    with pytest.raises(ValueError, match="capacity|compose"):
        compose(pool(2), [label], n=10, seed=1)


def test_audit_rejects_tampering_and_holdout_provenance():
    sources = pool()
    labels = [s["label"] for s in sources.values()]
    rows = compose(sources, labels, n=10, seed=5)
    rows[0]["profile"]["objective"] = "This content was not in any fictional source."
    rows[0]["profile"]["personal_info"] = deepcopy(labels[0]["personal_info"])
    rows[0]["provenance"]["objective"] = ["heldout-fixture"]
    audit = audit_profiles(rows, sources, labels)
    assert audit["untraceable_content"]
    assert audit["personal_collisions"]
    assert audit["ineligible_sources"]


def test_dates_unchanged_and_overlap_removed():
    jobs = fake_label(1)["experience"]
    overlap = deepcopy(jobs[0])
    overlap.update(start_date="2011", end_date="2014")
    selected = non_overlapping(jobs + [overlap])
    assert len(selected) == 2
    assert all(j in jobs + [overlap] for j in selected)
    assert selected[0]["start_date"] == "2013"


def test_load_only_train_excluding_group_person_and_transitive_links(tmp_path):
    data = tmp_path / "data"
    for name in ["retrain_v7/full", "labels_v7/out", "labels_v7/inputs", "ft_compare"]:
        (data / name).mkdir(parents=True)
    labels = [fake_label(i) for i in range(9)]
    labels[8]["objective"] = "これは架空の履歴書です。架空の会社で働きます。" * 10
    labels[2]["personal_info"] = deepcopy(labels[1]["personal_info"])
    labels[3]["personal_info"]["email"] = labels[2]["personal_info"]["email"]
    for i, label in enumerate(labels):
        (data / f"labels_v7/out/fixture-{i}.json").write_text(json.dumps({"label": label}))
        (data / f"labels_v7/inputs/fixture-{i}.txt").write_text(f"Unrelated fictional text {i}")
    train = [dict(doc=f"fixture-{i}", source="real", group=i) for i in range(5)]
    # A test-linked source also excludes a different identity in its source group.
    train += [dict(doc="fixture-7", source="real", group=3)]
    train += [dict(doc="fixture-8", source="real", group=8)]
    train += [dict(doc="fixture-6", source="real_aug:drop", group=6)]
    (data / "retrain_v7/full/train.jsonl").write_text("\n".join(map(json.dumps, train)))
    (data / "retrain_v7/full/dev.jsonl").write_text(json.dumps(dict(doc="fixture-5", group=4)))
    (data / "ft_compare/cases_34.jsonl").write_text(json.dumps({"id": "fixture-1", "input": ""}))
    sources, all_labels, audit = load_sources(data, mapping=None)
    assert set(sources) == {"fixture-0"}
    assert len(all_labels) == 9
    assert audit["excluded_train_docs"] == 5
    assert audit["unsupported_language_docs"] == 1
