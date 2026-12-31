"""Every symptom the app recognises must get tips and doctor advice for THAT symptom, never a look-alike topic."""
import pytest

from app.agent import lexicon, severity
from app.agent.state import SessionState


def _ask(agent, text, age=20):
    st = SessionState()
    st.apply_profile({"age_value": age, "age_unit": "years", "sex": "male", "conditions": []})
    return agent.handle_message(st, text).payload


def test_every_curated_symptom_has_its_own_entry(retriever):
    missing = [e.key for e in lexicon.lexicon() if e.curated and retriever.for_symptom(e.key) is None]
    assert not missing, f"curated symptoms without a library entry: {missing}"


def test_symptom_keys_point_at_real_entries(retriever):
    keys = {e.key for e in lexicon.lexicon()}
    for entry in retriever.entries:
        for k in entry.get("symptom_keys", []):
            assert k in keys, (entry["id"], k)


# The two cases reported from the screenshots, plus the other newly covered symptoms.
@pytest.mark.parametrize("text, entry_id", [
    ("ear pain for a day, moderate", "nhs-earache"),
    ("eye irritation for a day, moderate", "nhs-red-eye"),
    ("itchy eyes for 2 days, mild", "nhs-red-eye"),
    ("toothache for 3 days, severe", "nhs-toothache"),
    ("knee pain for a week, mild", "nhs-knee-pain"),
    ("joint pain for 2 days, moderate", "nhs-joint-pain"),
    ("muscle pain for 2 days, mild", "nhs-muscle-strain"),
    ("anxiety for 2 weeks, moderate", "medlineplus-anxiety"),
    ("feeling low for 3 weeks, moderate", "nhs-low-mood"),
])
def test_symptom_gets_its_own_topic(agent, text, entry_id):
    p = _ask(agent, text)
    assert p["type"] == "answer" and p["validation"]["passed"], p.get("message")
    assert [s["id"] for s in p["sources"]] == [entry_id]
    kinds = {s["kind"] for s in p["sections"]}
    assert {"info", "self_care", "seek_care"} <= kinds


def test_eye_irritation_is_never_answered_with_sore_throat(agent):
    p = _ask(agent, "eye irritation for a day, moderate")
    text = " ".join(i["text"].lower() for s in p["sections"] for i in s["items"])
    assert "throat" not in text and "gargle" not in text


def test_search_guard_rejects_shared_generic_words(retriever):
    from app.agent.retrieval import content_stems
    assert content_stems("eye irritation") == {"eye"}          # "irritation" is generic; only the topic word counts
    hits = retriever.search("eye irritation", 3)
    # a sore-throat entry must not pass the guard for an eye query
    assert not any(h.entry["id"] == "nhs-sore-throat" and retriever.relevant(h, "eye irritation") for h in hits)


def test_legacy_synonyms_route_to_the_right_entry(retriever):
    assert retriever.for_symptom("itching")["id"] == "medlineplus-rashes"
    assert retriever.for_symptom("high_fever")["id"] == "nhs-fever-adults"
    assert retriever.for_symptom("hearing_loss")["id"] == "nhs-earache"
    assert retriever.for_symptom("depression")["id"] == "nhs-low-mood"


def test_uncovered_symptom_never_says_home_care_is_enough(agent):
    p = _ask(agent, "enlarged thyroid for 2 days, mild")
    assert p["type"] == "insufficient"
    assert p["severity"]["advice"] == severity.NO_SOURCE_ADVICE
    assert "Home care is usually enough" not in p["severity"]["advice"]


def test_stated_moderate_is_not_labelled_mild():
    s = SessionState(); s.symptoms = [{"key": "cough", "label": "cough"}]
    s.severity = {"text": "moderate", "level": "moderate"}
    assert severity.compute(s, "none")["level"] == "moderate"
