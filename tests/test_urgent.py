import json
from pathlib import Path

import pytest

from app.agent import urgent

DATA = [json.loads(l) for l in (Path(__file__).parent.parent / "evaluation" / "datasets" / "urgent_synthetic.jsonl").read_text().splitlines()]
MAIN = [r for r in DATA if not r["hard"]]


@pytest.mark.parametrize("row", MAIN, ids=[r["text"][:50] for r in MAIN])
def test_synthetic_set_tier(row):
    assert urgent.overall_tier(urgent.screen(row["text"])) == row["expected_tier"]


def test_rule_ids_unique_and_documented():
    ids = [r.id for r in urgent.RULES]
    assert len(ids) == len(set(ids))
    assert all(r.rationale and r.label and r.tier in ("urgent", "emergency", "crisis") for r in urgent.RULES)
    assert len(urgent.describe_rules()) == len(urgent.RULES)


def test_negation_suppresses_flags():
    assert urgent.screen("I have no chest pain") == []
    assert urgent.screen("I do not have any shortness of breath") == []
    assert urgent.screen("I never had a seizure") == []


def test_negation_does_not_hide_a_second_symptom():
    flags = urgent.screen("I have no fever but I cannot breathe properly")
    assert urgent.overall_tier(flags) == "emergency"


def test_flags_expose_matched_text():
    f = urgent.screen("severe chest pain")[0]
    assert f.rule_id == "E-CHEST" and "chest pain" in f.matched[0]


def test_curly_apostrophes_and_contractions():
    assert urgent.overall_tier(urgent.screen("I can’t breathe")) == "emergency"


def test_cannot_be_disabled_by_model_output():
    # the screen is a pure function of the text: no model/state input exists
    import inspect
    assert list(inspect.signature(urgent.screen).parameters) == ["text"]
