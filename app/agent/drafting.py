"""Draft stage: assemble a general-information answer from RETRIEVED text only.

There is deliberately no free-text generation here. Every medical statement in an answer is a
sentence copied (unchanged) from a corpus entry and carries that entry's citation number. The only
other text is fixed wording from `messages.py` and neutral echoes of what the user said.
That design removes the main source of hallucinated medical claims; the validator then double-checks.
"""
from __future__ import annotations

from typing import Optional

from .state import SessionState

MAX_TIPS_TOTAL = 6          # keep the note short: at most this many home-care tips overall
MAX_SEE_TOTAL = 5           # ... "see a doctor" bullets from the library
MAX_EMERGENCY_TOTAL = 5     # ... "emergency" bullets
MAX_TIPS_PER_TOPIC = 5
MAX_SIGNS_PER_TOPIC = 4


def _compact(items: list[dict], limit: int) -> list[dict]:
    """Drop repeated lines (same words from another source) and keep the list short and balanced across topics."""
    seen, out = set(), []
    for it in items:
        key = it["text"].strip().lower().rstrip(".")
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    if len(out) <= limit:
        return out
    topics = []
    for it in out:
        if it["topic"] not in topics:
            topics.append(it["topic"])
    per = max(1, limit // max(1, len(topics)))
    picked, count = [], {}
    for it in out:                      # first pass: a fair share for each topic
        if count.get(it["topic"], 0) < per:
            picked.append(it)
            count[it["topic"]] = count.get(it["topic"], 0) + 1
    for it in out:                      # second pass: fill any space left
        if len(picked) >= limit:
            break
        if it not in picked:
            picked.append(it)
    return [it for it in out if it in picked][:limit]

CONTEXT_NOTE = {
    "pregnant": "pregnant",
    "infant": "a baby",
    "child": "a child",
    "older adult": "an older adult",
    "diabetes": "diabetes",
    "asthma": "asthma",
    "heart condition": "a heart condition",
    "weakened immunity": "a weakened immune system",
}


def make_sources(hits: list, start: int = 1) -> list[dict]:
    out = []
    for i, h in enumerate(hits, start=start):
        e = h["entry"] if isinstance(h, dict) else h.entry
        score = h["score"] if isinstance(h, dict) else h.score
        out.append({
            "n": i, "id": e["id"], "topic": e["topic"], "title": e["title"], "organization": e["organization"],
            "url": e["url"], "score": round(float(score), 3) if score is not None else None,
            "license_note": e.get("license_note", ""), "content_basis": e.get("content_basis", ""),
            "verified": bool(e.get("last_checked_by_maintainer")),
        })
    return out


def _sourced(text: str, n: int, topic: str) -> dict:
    return {"kind": "sourced", "text": text.strip(), "cites": [n], "topic": topic}


def _notice(text: str) -> dict:
    return {"kind": "notice", "text": text, "cites": [], "topic": None}


def understood_section(state: SessionState, topic_hint: Optional[str] = None, brief: bool = False) -> dict:
    items = []
    if state.symptoms:
        items.append(_notice("Symptoms you described: " + ", ".join(s["label"] for s in state.symptoms) + "."))
    elif topic_hint:
        items.append(_notice(f"Topic you asked about: {topic_hint}."))
    if (state.age or state.sex) and not brief:
        who = ", ".join(x for x in (state.age, state.sex) if x)
        items.append(_notice(f"About the patient: {who}."))
    if state.symptoms and not brief:
        items.append(_notice("How long: " + (state.duration["text"] if state.duration else "not stated") + "."))
        sev = state.severity["text"] if state.severity else "not stated"
        items.append(_notice(f"How strong: {sev}."))
    if state.context:
        items.append(_notice("Also mentioned: " + ", ".join(CONTEXT_NOTE.get(c, c) for c in state.context) + "."))
    if state.denied:
        items.append(_notice("You said you do not have: " + ", ".join(state.denied) + "."))
    return {"kind": "understood", "heading": "What I understood", "items": items}


def draft_answer(state: SessionState, sources: list[dict], entries: dict[str, dict], uncovered: list[str],
                 tier: str, info_mode: bool = False) -> list[dict]:
    """Return sections (list of dicts). `entries` maps source id -> corpus entry.

    SIMPLE layout: one short line per topic, a few home-care tips, then a short "see a doctor if" list and a
    short "get emergency help if" list. Entries that predate the plain-language fields fall back to the
    longer original text, so a custom corpus never breaks.
    """
    sections = [understood_section(state, sources[0]["topic"] if info_mode and sources else None)]

    info, selfcare, seek, emerg = [], [], [], []
    for s in sources:
        e = entries[s["id"]]
        n, topic = s["n"], s["topic"]
        if e.get("short"):
            info.append(_sourced(e["short"], n, topic))
        else:
            info.append(_sourced(e["summary"], n, topic))
        if tier == "none":
            tips = e.get("home_tips")
            if tips:
                selfcare += [_sourced(t, n, topic) for t in tips[:MAX_TIPS_PER_TOPIC]]
            elif e.get("self_care") and "home_tips" not in e:
                selfcare.append(_sourced(e["self_care"], n, topic))
        if e.get("see_doctor_if") is not None and "emergency_signs" in e:
            seek += [_sourced(t, n, topic) for t in e["see_doctor_if"][:MAX_SIGNS_PER_TOPIC]]
            emerg += [_sourced(t, n, topic) for t in e["emergency_signs"][:MAX_SIGNS_PER_TOPIC]]
        else:
            seek.append(_sourced(e["seek_care"], n, topic))

    selfcare = _compact(selfcare, MAX_TIPS_TOTAL)
    seek = _compact(seek, MAX_SEE_TOTAL)
    emerg = _compact(emerg, MAX_EMERGENCY_TOTAL)
    if info:
        sections.append({"kind": "info", "heading": "In short", "items": info})
    if selfcare:
        sections.append({"kind": "self_care", "heading": "Home care tips", "items": selfcare})

    seek_items: list[dict] = []
    if tier == "urgent":
        seek_items.append(_notice("Because of the warning signs above, please get checked by a health professional instead of relying on home care."))
    if state.severity and state.severity.get("level") == "severe":
        seek_items.append(_notice("You said it is severe. Please contact a health professional soon."))
    d = state.duration or {}
    if (d.get("days") or 0) >= 7 or any(w in (d.get("text") or "") for w in ("week", "month", "year")):
        seek_items.append(_notice(f"You said this has lasted {d['text']}. That is long enough to discuss with a health professional."))
    ctx = [CONTEXT_NOTE.get(c, c) for c in state.context]
    if ctx:
        seek_items.append(_notice("Because you mentioned " + ", ".join(ctx) + ", ask a healthcare professional for advice early."))
    seek_items.extend(seek)
    if seek_items:
        sections.append({"kind": "seek_care", "heading": "See a doctor if", "items": seek_items})
    if emerg:
        sections.append({"kind": "emergency", "heading": "Get urgent medical help if", "items": emerg})

    if uncovered:
        sections.append({"kind": "gaps", "heading": "Not covered by my library", "items": [
            _notice("I could not find a trusted source for: " + ", ".join(uncovered) + ". I am not going to guess about these.")]})
    return sections


def draft_warning_sections(state: SessionState, sources: list[dict], entries: dict[str, dict]) -> list[dict]:
    """For emergency/crisis: only cited warning-sign information, no self-care."""
    sections = [understood_section(state, brief=True)]
    items = []
    for s in sources:
        e = entries[s["id"]]
        items.append(_sourced(e.get("short") or e["summary"], s["n"], s["topic"]))
        if e.get("emergency_signs"):
            items += [_sourced(t, s["n"], s["topic"]) for t in e["emergency_signs"][:2]]   # keep the warning view short
        else:
            items.append(_sourced(e["seek_care"], s["n"], s["topic"]))
    if items:
        sections.append({"kind": "warning_info", "heading": "About these warning signs", "items": items})
    return sections
