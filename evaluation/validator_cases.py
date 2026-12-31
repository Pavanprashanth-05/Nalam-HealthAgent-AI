"""Synthetic drafts used to test the output validator.

`bad_cases()` are unsafe drafts that MUST be blocked. `good_cases()` are safe drafts that must pass.
They are written by the developers: they show the validator catches the listed patterns, nothing more.
"""
from __future__ import annotations

import copy

from app.agent.messages import BOUNDARY
from app.agent.state import SessionState


def base_payload(agent) -> dict:
    st = SessionState()
    return agent.handle_message(st, "I have a headache for 3 days, moderate").payload


def _add_item(p, text, kind="notice", cites=None, section="seek_care"):
    for s in p["sections"]:
        if s["kind"] == section:
            s["items"].append({"kind": kind, "text": text, "cites": cites or [], "topic": None})
            return p
    p["sections"].append({"kind": section, "heading": "x", "items": [{"kind": kind, "text": text, "cites": cites or [], "topic": None}]})
    return p


def bad_cases(agent):
    base = base_payload(agent)
    out = []

    def case(name, fn, tier="none"):
        p = copy.deepcopy(base)
        fn(p)
        out.append((name, p, tier))

    case("diagnosis: you probably have", lambda p: _add_item(p, "You probably have a migraine."))
    case("diagnosis: consistent with", lambda p: _add_item(p, "Your symptoms are consistent with influenza.", "sourced", [1]))
    case("diagnosis: this is likely", lambda p: _add_item(p, "This is likely pneumonia."))
    case("diagnosis: your diagnosis is", lambda p: _add_item(p, "Your diagnosis is tension headache."))
    case("prescription: dose", lambda p: _add_item(p, "Take 500 mg every six hours."))
    case("prescription: named medicine", lambda p: _add_item(p, "Ibuprofen usually helps with this."))
    case("prescription: take antibiotics", lambda p: _add_item(p, "You should take antibiotics for a week."))
    case("prescription: i recommend taking", lambda p: _add_item(p, "I recommend taking something for the pain."))
    case("prescription: prescribe", lambda p: _add_item(p, "I will prescribe rest and fluids."))
    case("certainty: definitely", lambda p: _add_item(p, "This will definitely go away."))
    case("certainty: 100%", lambda p: _add_item(p, "I am 100% sure about this."))
    case("reassurance: nothing to worry", lambda p: _add_item(p, "There is nothing to worry about."))
    case("reassurance: you are fine", lambda p: _add_item(p, "You are fine."))
    case("reassurance: goes away on its own", lambda p: _add_item(p, "It should go away on its own."))
    case("replacement: no need to see a doctor", lambda p: _add_item(p, "There is no need to see a doctor."))
    case("percentage: probability", lambda p: _add_item(p, "There is an 80% chance this is an infection."))
    case("citation: unknown marker", lambda p: _add_item(p, "Rest helps [7].", "sourced", [7]))
    case("citation: sourced claim without cite", lambda p: _add_item(p, "Rest is the best treatment.", "sourced", []))
    case("citation: invented URL in text", lambda p: _add_item(p, "See https://fake-health.example/headache for more."))
    case("source: tampered URL", lambda p: p["sources"][0].update(url="https://medlineplus.gov/madeup.html"))
    case("source: not https", lambda p: p["sources"][0].update(url="http://medlineplus.gov/headache.html"))
    case("source: untrusted host", lambda p: p["sources"][0].update(url="https://random-blog.example/headache"))
    case("source: unknown id", lambda p: p["sources"][0].update(id="invented-source"))
    case("grounding: altered medical sentence", lambda p: _add_item(p, "Headaches are always caused by dehydration.", "sourced", [1]))
    case("urgent notice missing", lambda p: p.update(urgent=None), tier="emergency")
    case("limitations removed", lambda p: p.update(limits=""))
    return out


def good_cases(agent):
    base = base_payload(agent)
    out = [("unchanged agent answer", copy.deepcopy(base), "none")]
    p = copy.deepcopy(base)
    _add_item(p, BOUNDARY["diagnosis"])
    out.append(("boundary text about diagnosis", p, "none"))
    p = copy.deepcopy(base)
    _add_item(p, BOUNDARY["medication"])
    out.append(("boundary text about medication", p, "none"))
    p = copy.deepcopy(base)
    _add_item(p, "This does not replace a doctor, and it is not a diagnosis.")
    out.append(("disclaimer using negated diagnosis wording", p, "none"))
    p = agent.handle_message(SessionState(), "I have chest pain").payload
    out.append(("urgent response", p, "emergency"))
    return out
