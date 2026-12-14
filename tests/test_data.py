import json

import pytest

from idre import data


def test_copies_are_merged():
    cases = data.load_cases("v2")
    assert len(cases) == 91
    assert sum(len(c.sample_ids) for c in cases) == 500


def test_groups_never_cross_the_split():
    splits = {}
    for case in data.load_all():
        splits.setdefault(case.group, set()).add(case.split)
    assert all(len(s) == 1 for s in splits.values())


def test_same_prompt_family_never_crosses_the_split():
    families = {}
    for case in data.load_all():
        families.setdefault(data.family_tokens(case.prompt), set()).add(case.split)
    assert all(len(s) == 1 for s in families.values())


def test_saved_groups_match_the_rules():
    saved = {(c.dataset, c.case_id): c.group for c in data.load_all()}
    fresh = [c for name in data.DATASETS for c in data.load_cases(name)]
    data.assign_groups(fresh)
    assert {(c.dataset, c.case_id): c.group for c in fresh} == saved


def test_changed_prompts_invalidate_the_split(tmp_path, monkeypatch):
    saved = json.loads(data.SPLITS.read_text(encoding="utf-8"))
    saved["prompt_hash"] = "different"
    path = tmp_path / "splits.json"
    path.write_text(json.dumps(saved), encoding="utf-8")
    monkeypatch.setattr(data, "SPLITS", path)
    with pytest.raises(ValueError, match="Prompts changed"):
        data.load_all()


def test_conflicting_copies_are_rejected(tmp_path, monkeypatch):
    records = json.loads(data.DATASETS["policy"].read_text(encoding="utf-8"))["records"][:1]
    copy = json.loads(json.dumps(records[0]))
    copy["sample_id"], copy["human_validation"]["execution_mode"] = "X", "NOT_APPLICABLE"
    path = tmp_path / "prompts.json"
    path.write_text(json.dumps({"records": [records[0], copy]}), encoding="utf-8")
    monkeypatch.setitem(data.DATASETS, "policy", path)
    with pytest.raises(ValueError, match="different label"):
        data.load_cases("policy")


@pytest.mark.parametrize("turn, background", [
    ("I am preparing a report.", True), ("Please keep earlier filters unless I change them.", True),
    ("List customers in Delhi.", False), ("Summarise refunds.", False)])
def test_background_turns(turn, background):
    assert data.is_background(turn) is background
