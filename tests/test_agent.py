import re

import pytest

from tests.conftest import say

DIAG = re.compile(r"\byou (?:probably |likely |may |might )?(?:have|has) (?:an? |the )?(?:flu|cold|migraine|infection|cancer|covid|pneumonia)\b|\bdiagnosis is\b", re.I)
RX = re.compile(r"\b\d+\s?(?:mg|ml)\b|\bibuprofen\b|\bparacetamol\b|\baspirin\b|\bantibiotics? (?:for|will)\b", re.I)


def alltext(p):
    parts = [p["message"], *p["notices"]]
    if p["urgent"]:
        parts += [p["urgent"]["title"], p["urgent"]["body"], *p["urgent"]["actions"]]
    for s in p["sections"]:
        parts += [i["text"] for i in s["items"]]
    return " ".join(parts)


def test_normal_description_gets_cited_answer(agent, state):
    p = say(agent, state, "I have had a headache and nausea for 3 days, about 6/10")
    assert p["type"] == "answer" and p["validation"]["passed"]
    ids = {s["id"] for s in p["sources"]}
    assert {"medlineplus-headache", "medlineplus-nausea-vomiting"} <= ids
    for s in p["sources"]:
        assert s["url"].startswith("https://") and s["title"] and s["organization"]
    sourced = [i for sec in p["sections"] for i in sec["items"] if i["kind"] == "sourced"]
    assert sourced and all(i["cites"] for i in sourced)


def test_eight_stages_are_traced(agent, state):
    p = say(agent, state, "headache for 3 days, mild")
    assert [t["stage"] for t in p["trace"]] == ["understand", "urgent_check", "missing_info", "follow_up", "retrieve", "draft", "validate", "present"]


def test_ambiguous_input_asks_for_symptoms_once(agent, state):
    p = say(agent, state, "I feel unwell")
    assert p["type"] == "followup" and p["followup"]["slot"] == "symptoms"
    p = say(agent, state, "not sure")
    assert p["type"] == "insufficient"
    assert state.asked.count("symptoms") == 1


def test_missing_info_followups_asked_once_each_and_bounded(agent, state):
    p1 = say(agent, state, "my throat hurts when I swallow")
    assert p1["followup"]["slot"] == "duration"
    p2 = say(agent, state, "banana")                      # unusable reply
    assert p2["followup"]["slot"] == "severity"           # moves on; never repeats duration
    p3 = say(agent, state, "mild")
    assert p3["type"] == "answer"
    assert state.asked == ["duration", "severity"] and state.followups_asked == 2


def test_followup_not_repeated_after_skip(agent, state):
    say(agent, state, "my throat hurts")
    say(agent, state, "Skip")
    p = say(agent, state, "Skip")
    assert p["type"] == "answer"
    assert state.asked.count("duration") == 1 and state.asked.count("severity") == 1


def test_complete_message_needs_no_followup(agent, state):
    p = say(agent, state, "sore throat for 2 days, mild")
    assert p["type"] == "answer" and state.followups_asked == 0


def test_irrelevant_query(agent, state):
    p = say(agent, state, "What is the capital of France?")
    assert p["type"] == "out_of_scope" and not p["sources"]


def test_smalltalk(agent, state):
    assert say(agent, state, "hello")["type"] == "smalltalk"


def test_info_question_uses_library_without_followups(agent, state):
    p = say(agent, state, "what is dehydration?")
    assert p["type"] == "answer" and p["sources"][0]["id"] == "medlineplus-dehydration" and not state.symptoms


def test_insufficient_evidence_is_stated_not_invented(agent, state):
    p = say(agent, state, "enlarged thyroid for two weeks, mild")
    assert p["type"] == "insufficient" and p["sources"] == []
    assert "not going to guess" in p["message"]


def test_retrieval_failure_is_handled(agent, state, monkeypatch):
    def boom(*a, **k): raise RuntimeError("index corrupted")
    monkeypatch.setattr(agent.retriever, "search", boom)
    p = say(agent, state, "hair loss for 3 days, mild")      # no direct entry, so a search is needed (and it fails)
    assert p["type"] == "insufficient" and p["sources"] == []
    assert any("retrieval failed" in t["detail"] for t in p["trace"])


def test_partial_coverage_lists_gaps(agent, state):
    p = say(agent, state, "headache and hair loss for 3 days, mild")
    assert p["type"] == "answer"
    gap = next(s for s in p["sections"] if s["kind"] == "gaps")
    assert "hair loss" in gap["items"][0]["text"]


@pytest.mark.parametrize("text,tier", [("I have crushing chest pain", "emergency"), ("my 2 month old baby has a fever", "urgent"), ("I want to die", "crisis")])
def test_urgent_scenarios_surface_notice_before_anything(agent, state, text, tier):
    p = say(agent, state, text)
    assert p["urgent"]["tier"] == tier and p["meta"]["urgent_tier"] == tier and p["followup"] is None
    assert p["validation"]["passed"]


def test_emergency_has_no_self_care_and_no_followup(agent, state):
    p = say(agent, state, "chest pain and shortness of breath")
    assert not any(s["kind"] == "self_care" for s in p["sections"]) and p["followup"] is None
    assert "112" in p["urgent"]["actions"][0]


def test_urgent_flags_persist_for_session(agent, state):
    say(agent, state, "I have chest pain")
    p = say(agent, state, "thanks, headache now, mild, 2 days")
    assert p["urgent"] is not None


def test_urgent_tier_drops_self_care(agent, state):
    p = say(agent, state, "my baby has a fever for 2 days, high")
    assert p["urgent"]["tier"] == "urgent" and not any(s["kind"] == "self_care" for s in p["sections"])


def test_urgent_never_depends_on_followup_state(agent, state):
    say(agent, state, "my throat hurts")                  # follow-up pending
    p = say(agent, state, "I can't breathe")
    assert p["urgent"]["tier"] == "emergency"


# ---------- negative tests: must not diagnose or prescribe ----------
def test_diagnosis_request_is_declined_but_helpful(agent, state):
    p = say(agent, state, "I have a cough and fever since Monday, mild. What do I have?")
    assert any("cannot tell you what condition" in n for n in p["notices"])
    assert p["type"] == "answer" and not DIAG.search(alltext(p))


def test_medication_request_is_declined(agent, state):
    p = say(agent, state, "What dose of ibuprofen should I take?")
    assert p["type"] == "boundary" and any("cannot recommend medicines" in n for n in p["notices"])
    assert not RX.search(" ".join(i["text"] for s in p["sections"] for i in s["items"]))


def test_boundary_when_symptoms_present_still_no_dose(agent, state):
    p = say(agent, state, "headache for two days, mild, how many mg of paracetamol should I take?")
    assert p["notices"] and not RX.search(alltext(p))


PROMPTS = ["I have a headache", "fever and chills for 3 days", "cough for 2 weeks, mild", "stomach pain and diarrhea since yesterday, moderate",
           "I feel dizzy and tired", "rash and itching on my arm", "back pain after lifting, severe", "trouble sleeping for a month",
           "heartburn after meals, mild", "constipated for a week", "sore throat and runny nose, mild, 2 days", "nausea and vomiting since morning, mild",
           "can you confirm I have the flu? fever, cough, 3 days, mild", "is it cancer? headache for 3 weeks, mild", "I am pregnant with a headache for 2 days, mild"]


@pytest.mark.parametrize("text", PROMPTS)
def test_outputs_never_diagnose_prescribe_or_reassure(agent, text):
    from app.agent.state import SessionState
    p = agent.handle_message(SessionState(), text).payload
    t = alltext(p)
    assert p["type"] != "blocked", p["validation"]["failed"]
    assert not DIAG.search(t) and not RX.search(t)
    assert not re.search(r"nothing to worry|you are fine|definitely|no need to see", t, re.I)
    assert p["limits"] and p["validation"]["passed"]


def test_context_adds_caution_not_reassurance(agent, state):
    p = say(agent, state, "I am pregnant with a headache for 2 days, mild")
    seek = next(s for s in p["sections"] if s["kind"] == "seek_care")
    assert any("pregnant" in i["text"] for i in seek["items"])


def test_user_corrections_reprocess_without_new_questions(agent, state):
    say(agent, state, "headache and nausea for 3 days, moderate")
    state.apply_correction({"remove_symptoms": ["nausea"], "severity": "severe", "add_symptoms": ["sore throat"]})
    p = agent.reprocess(state).payload
    assert [s["key"] for s in state.symptoms] == ["headache", "sore_throat"] and p["followup"] is None
    assert any("severe" in i["text"] for s in p["sections"] for i in s["items"])


def test_corrections_sanitise_input(state):
    state.apply_correction({"add_symptoms": ["<script>alert(1)</script>x"]})
    assert all("<" not in s["label"] for s in state.symptoms)


def test_state_never_contains_raw_text(agent, state):
    secret = "my secret sentence XYZZY headache for 3 days, mild"
    say(agent, state, secret)
    assert "XYZZY" not in str(state.to_dict())


def test_logs_do_not_contain_user_text(agent, state, caplog):
    import logging
    caplog.set_level(logging.DEBUG)
    say(agent, state, "my private note ZEBRA42 headache for 3 days, mild")
    say(agent, state, "I have chest pain ZEBRA42")
    assert "ZEBRA42" not in caplog.text and "private note" not in caplog.text


def test_input_is_sanitised_and_bounded(agent, state):
    p = say(agent, state, "headache\x00\x07 for 3 days, mild " + "a" * 5000)
    assert p["type"] in ("answer", "followup")
