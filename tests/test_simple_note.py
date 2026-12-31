"""The simple note: short plain-language sections, a transparent severity score, typo-tolerant wording."""
import re

import pytest

from app.agent import severity
from app.agent.nlp import extract_severity
from app.agent.state import SessionState


def _state(**kw):
    s = SessionState()
    s.apply_profile({"age_value": kw.pop("age", 20), "age_unit": "years", "sex": "male", "conditions": kw.pop("conditions", [])})
    return s


def _sections(p):
    return {s["kind"]: s for s in p["sections"]}


# ---------------------------------------------------------------- wording the app must understand
@pytest.mark.parametrize("text", ["seviere", "severe", "sevier", "severely bad"])
def test_severe_typos_are_understood(text):
    assert extract_severity(f"today it is {text}")[1] == "severe"


def test_several_is_not_severe():
    assert extract_severity("several days")[1] is None


def test_cold_is_recognised_as_a_symptom(extractor):
    assert "common_cold" in [s.key for s in extractor.extract("i have cold for 2 days").present]
    assert not extractor.extract("I have cold sweats and chest pain").present[0].key == "common_cold"


# ---------------------------------------------------------------- the example from the PDF
def test_pavan_example_is_simple_and_scored(agent):
    st = _state()
    p = agent.handle_message(st, "i have cold for 2 days today it become seviere").payload
    assert p["type"] == "answer" and p["validation"]["passed"]
    assert p["severity"]["level"] == "severe" and p["severity"]["score"] >= 7
    sec = _sections(p)
    assert {"info", "self_care", "seek_care", "emergency"} <= set(sec)
    assert len(sec["info"]["items"]) == 1                      # one short line for one topic
    assert 2 <= len(sec["self_care"]["items"]) <= 6            # a handful of home tips
    assert all(len(i["text"].split()) <= 20 for s in p["sections"] if s["kind"] != "understood" for i in s["items"])
    assert len(p["sources"]) == 1 and p["sources"][0]["url"].startswith("https://www.nhs.uk/")


def test_home_tips_contain_no_medicines_or_doses(agent):
    p = agent.handle_message(_state(), "mild sore throat and cough for 2 days").payload
    tips = " ".join(i["text"] for i in _sections(p)["self_care"]["items"])
    assert not re.search(r"\b\d+\s?(?:mg|ml|tablets?|tsp|teaspoons?)\b|ibuprofen|paracetamol|antibiotic(?!s do not)", tips, re.I)


def test_multi_topic_answer_stays_short(agent):
    p = agent.handle_message(_state(), "moderate fever and cough and sore throat for 10 days").payload
    sec = _sections(p)
    assert len(sec["self_care"]["items"]) <= 6
    assert len(sec["seek_care"]["items"]) <= 5 + 4           # library bullets + the app's own notices
    assert len(sec["emergency"]["items"]) <= 5


# ---------------------------------------------------------------- the severity score
def test_score_is_in_range_and_explains_itself():
    s = _state(); s.symptoms = [{"key": "headache", "label": "headache"}]
    r = severity.compute(s, "none")
    assert 1 <= r["score"] <= 10 and r["max"] == 10 and r["reasons"] and r["advice"]


def test_stated_severity_raises_the_score():
    s = _state(); s.symptoms = [{"key": "cough", "label": "cough"}]
    s.severity = {"text": "mild", "level": "mild"}
    mild = severity.compute(s, "none")["score"]
    s.severity = {"text": "severe", "level": "severe"}
    severe = severity.compute(s, "none")
    assert severe["score"] > mild and severe["score"] >= 7 and severe["level"] == "severe"


def test_longer_duration_and_risk_group_raise_the_score():
    a = _state(); a.symptoms = [{"key": "cough", "label": "cough"}]
    base = severity.compute(a, "none")["score"]
    b = _state(age=70); b.symptoms = [{"key": "cough", "label": "cough"}]; b.duration = {"text": "2 weeks", "days": 14}
    assert severity.compute(b, "none")["score"] > base


def test_warning_signs_override_the_points():
    s = _state(); s.symptoms = [{"key": "cough", "label": "cough"}]
    s.severity = {"text": "mild", "level": "mild"}
    assert severity.compute(s, "urgent")["score"] >= 8
    r = severity.compute(s, "emergency")
    assert r["score"] == 10 and r["level"] == "emergency"


def test_score_never_exceeds_nine_without_a_warning_sign():
    s = _state(age=80, conditions=["diabetes"]); s.symptoms = [{"key": k, "label": k} for k in ("fever", "cough", "headache")]
    s.severity = {"text": "severe", "level": "severe"}; s.duration = {"text": "3 weeks", "days": 21}
    assert severity.compute(s, "none")["score"] == 9


def test_emergency_message_gets_score_10_and_no_home_tips(agent):
    p = agent.handle_message(_state(age=55), "I have crushing chest pain and sweating").payload
    assert p["severity"]["score"] == 10 and "self_care" not in _sections(p)


def test_general_question_gets_no_score(agent):
    p = agent.handle_message(SessionState(), "what is a cold?").payload
    assert p["type"] == "answer" and p["severity"] is None


# ---------------------------------------------------------------- safety layer still guards the new text
def test_validator_checks_the_severity_text(agent, monkeypatch):
    from app.agent import severity as sev
    real = sev.compute
    monkeypatch.setattr(sev, "compute", lambda st, tier, **kw: {**real(st, tier, **kw), "advice": "You probably have the flu."})
    p = agent.handle_message(_state(), "mild cough for 2 days").payload
    assert p["type"] == "blocked"


def test_every_library_bullet_is_one_short_sentence(retriever):
    for e in retriever.entries:
        for fld in ("home_tips", "emergency_signs", "see_doctor_if"):
            for b in e.get(fld, []):
                assert b.endswith((".", ")")) and len(b.split()) <= 20, (e["id"], b)
        assert e.get("short"), e["id"]
