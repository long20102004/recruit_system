from copy import deepcopy
import json
import pytest
from app.services.prompt_v7 import SCHEMA, render_prompt
from training.build_dataset_v8 import build_rows
from training.synth.compose_v7c import fictional_info, personal_values
from training.synth.prepare_v8 import v8_html
import random


def fixture():
    rows = []
    for i in range(6):
        label = json.loads(SCHEMA)
        label["personal_info"]["full_name"] = f"Imaginary Person {i}"
        label["skills"] = ["Python"]
        text = f"Imaginary Person {i}\nSKILLS\nPython\n"
        rows.append(dict(doc=f"fake-{i}", label=label, input=text, quality="ok"))
    split = dict(train=["fake-0", "fake-1", "fake-2", "fake-3"],
                 dev=["fake-4"], test=["fake-5"], groups={r["doc"]: i for i, r in enumerate(rows)})
    label = deepcopy(rows[0]["label"])
    rendered, profiles = [], []
    for i in range(8):
        rendered.append(dict(id=f"synthetic-{i}", input=rows[0]["input"], label=label,
                             status="ok", groups=["wrapped"], layout="W1"))
        profiles.append(dict(id=f"synthetic-{i}", provenance={"skills": ["fake-0", "fake-1"]},
                             groups=["wrapped"]))
    return rows, split, rendered, profiles


def test_format_determinism_cap_and_train_only_aug():
    args = fixture()
    before = deepcopy(args)
    train, dev, summary = build_rows(*args, token_counter=lambda _: 1)
    assert args == before
    assert (train, dev, summary) == build_rows(*args, token_counter=lambda _: 1)
    assert summary["counts"]["real"] == 4
    assert summary["counts"]["aug"] == 4
    assert summary["counts"]["synth"] == 3
    assert summary["ratios"]["synth"] <= .3
    assert {r["doc"] for r in train if r["source"].startswith("real")} <= set(args[1]["train"])
    assert [r["doc"] for r in dev] == args[1]["dev"]
    assert all(r["prompt"] == render_prompt(r["input"]) for r in train + dev)
    assert all(r["completion"] and isinstance(json.loads(r["output"]), dict) for r in train)
    assert not any("aug2" in r["source"] for r in train)


@pytest.mark.parametrize("bad", ["person", "doc", "provenance", "schema", "grounding", "tokens", "ratio"])
def test_fail_closed(bad):
    rows, split, rendered, profiles = fixture()
    kwargs = dict(token_counter=lambda _: 1)
    if bad == "person":
        split["groups"]["fake-0"] = split["groups"]["fake-4"]
    elif bad == "doc":
        split["dev"] = ["fake-0"]
    elif bad == "provenance":
        profiles[0]["provenance"]["skills"] = ["fake-5"]
    elif bad == "schema":
        rendered[0]["label"] = {}
    elif bad == "grounding":
        rendered[0]["input"] = "No labeled content here"
    elif bad == "tokens":
        kwargs["token_counter"] = lambda _: 99999
    else:
        kwargs["max_synth_ratio"] = .31
    with pytest.raises(ValueError):
        build_rows(rows, split, rendered, profiles, **kwargs)


def test_vietnamese_identity_and_one_line_header():
    rng = random.Random(12)
    info = fictional_info(rng, 1, set(), "vi", identity_style="vietnamese")
    assert len(info["full_name"].split()) == 3
    assert not info["full_name"].isascii()
    assert "synth" not in info["email"] + info["github_url"]
    other = fictional_info(random.Random(12), 1, personal_values([{"personal_info": info}]),
                           "vi", identity_style="vietnamese")
    assert not personal_values([{"personal_info": info}]) & personal_values([{"personal_info": other}])
    label = fixture()[0][0]["label"]
    label["personal_info"] = info
    row = dict(profile=label, lang="vi", layout="I1", groups=["header_links"])
    rendered = v8_html(row)
    assert f'{info["email"]} | {info["phone"]} | {info["github_url"]}' in rendered


def test_v8_notebook_preserves_training_config_and_selects_only_dev():
    import ast
    from training.build_dataset_v7 import ROOT
    path = ROOT / "training/retrain_v8_colab.ipynb"
    nb = json.loads(path.read_text())
    old = json.loads((ROOT / "training/retrain_v7_colab.ipynb").read_text())
    for index in (4, 5, 6):
        assert nb["cells"][index]["source"] == old["cells"][index]["source"]
    code = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert 'SELECT_BY = "f1"' in code
    assert 'groups = [("dev", dev)]' in code
    assert "test50/" not in code
    assert 'dev_macro_f1_A' in code
    assert 'checkpoints = sorted' in code
    for cell in nb["cells"]:
        if cell["cell_type"] == "code":
            ast.parse("".join(cell["source"]))


def test_source_loader_obeys_v8_not_obsolete_v7_holdouts(tmp_path):
    from training.synth.compose_v7c import load_sources, write_jsonl, write_json
    rows, split, _, _ = fixture()
    for directory in ("labels_v7/out", "retrain_v7/full", "ft_compare"):
        (tmp_path / directory).mkdir(parents=True)
    records = []
    for i, row in enumerate(rows):
        write_json(tmp_path / f'labels_v7/out/{row["doc"]}.json', dict(label=row["label"]))
        records.append(dict(row, source="real", group=i))
    write_jsonl(tmp_path / "retrain_v7/full/train.jsonl", records[:4])
    write_jsonl(tmp_path / "retrain_v7/full/dev.jsonl", records[4:5])
    write_jsonl(tmp_path / "ft_compare/gold_reviewed_unseen_v7conv.jsonl",
                [dict(id=rows[5]["doc"], input=rows[5]["input"], output=json.dumps(rows[5]["label"]))])
    split["train"] = ["fake-1", "fake-2", "fake-3", "fake-5"]
    split["test"] = ["fake-0"]
    write_json(tmp_path / "split.json", split)
    sources, labels, audit = load_sources(tmp_path, None, tmp_path / "split.json")
    assert set(sources) == set(split["train"])
    assert "fake-5" in sources and "fake-0" not in sources
    split["groups"]["fake-5"] = split["groups"]["fake-0"]
    write_json(tmp_path / "split.json", split)
    with pytest.raises(ValueError, match="people"):
        load_sources(tmp_path, None, tmp_path / "split.json")


def test_language_stratification_survives_synth_cap():
    rows, split, rendered, profiles = fixture()
    for i, p in enumerate(profiles):
        p["lang"] = "vi" if i < 4 else "en"
    _, _, summary = build_rows(rows, split, rendered, profiles, token_counter=lambda _: 1,
                               source_language_counts={"vi": 2, "en": 8})
    assert summary["synth_languages"] == {"vi": 1, "en": 2}
