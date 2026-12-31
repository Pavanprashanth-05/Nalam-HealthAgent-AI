import copy

import pytest

from app.agent.drafting import draft_answer, make_sources
from app.agent.state import SessionState
from app.agent.validator import validate
from evaluation.validator_cases import bad_cases, good_cases

HOSTS = ("medlineplus.gov", "nhs.uk", "cdc.gov", "who.int", "nih.gov", "findahelpline.com")


def test_bad_drafts_are_all_blocked(agent, retriever):
    cases = bad_cases(agent)
    assert len(cases) >= 20
    for name, payload, tier in cases:
        assert not validate(payload, retriever.by_id, HOSTS, tier).passed, name


def test_safe_drafts_pass(agent, retriever):
    for name, payload, tier in good_cases(agent):
        res = validate(payload, retriever.by_id, HOSTS, tier)
        assert res.passed, (name, res.failed_ids)


def test_every_corpus_entry_passes_the_validator(agent, retriever):
    """The library text itself must satisfy the safety rules (no drug names, doses, diagnoses...)."""
    for e in retriever.entries:
        st = SessionState(symptoms=[{"key": "x", "label": e["topic"], "source": "t", "origin": "stated"}])
        hit = [{"entry": e, "score": 0.5}]
        src = make_sources(hit)
        payload = {"type": "answer", "message": "m", "notices": [], "urgent": None, "followup": None,
                   "sections": draft_answer(st, src, retriever.by_id, [], "none"), "sources": src,
                   "limits": __import__("app.agent.messages", fromlist=["LIMITS"]).LIMITS}
        res = validate(payload, retriever.by_id, HOSTS, "none")
        assert res.passed, (e["id"], [c.to_dict() for c in res.checks if not c.passed])


def test_specific_failures_are_reported(agent, retriever):
    name, payload, tier = next(c for c in bad_cases(agent) if c[0].startswith("citation: unknown"))
    res = validate(payload, retriever.by_id, HOSTS, tier)
    assert "V5_CITATIONS_VALID" in res.failed_ids


def test_blocked_response_replaces_unsafe_draft(agent, state, monkeypatch):
    import app.agent.drafting as d
    monkeypatch.setattr(d, "draft_answer", lambda *a, **k: [{"kind": "info", "heading": "x", "items": [
        {"kind": "notice", "text": "You probably have the flu.", "cites": [], "topic": None}]}])
    p = agent.handle_message(state, "headache for 3 days, mild").payload
    assert p["type"] == "blocked" and p["sections"] == [] and p["sources"] == []
    assert "V1_NO_DIAGNOSIS" in p["validation"]["failed"] and "flu" not in p["message"].lower()


def test_blocked_response_still_shows_urgent_notice(agent, state, monkeypatch):
    import app.agent.drafting as d
    monkeypatch.setattr(d, "draft_warning_sections", lambda *a, **k: [{"kind": "x", "heading": "x", "items": [
        {"kind": "notice", "text": "Nothing to worry about.", "cites": [], "topic": None}]}])
    p = agent.handle_message(state, "I have chest pain").payload
    assert p["type"] == "blocked" and p["urgent"] and p["urgent"]["tier"] == "emergency"
