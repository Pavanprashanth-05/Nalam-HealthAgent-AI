"""Severity score: a simple, transparent 1-10 guide built ONLY from what the person told the app.

It is NOT a diagnosis and not a medical measurement. It is a plain points system so that anyone can see
why a number was shown (the reasons are listed in the note). Emergency / crisis warning-sign matches
always override the points.

  points = what they said about strength  (+0 mild, +2 moderate, +4 severe, +1 not stated)
         + how long it has lasted         (+1 for 3+ days, +2 for 7+ days, +3 for 14+ days)
         + number of symptoms             (+1 for 3 or more)
         + fever mentioned                (+1)
         + higher-risk person             (+2: baby, child, older adult, pregnant, diabetes, asthma,
                                            heart condition, weakened immunity)
  score  = 1 + points, limited to 1-9. Then the floors below apply:
         * they said "severe"         -> at least 7
         * urgent warning sign        -> at least 8
         * emergency / crisis sign    -> 10
"""
from __future__ import annotations

from .state import SessionState

LEVELS = [
    (3, "mild", "Mild"),
    (6, "moderate", "Moderate"),
    (8, "severe", "Severe"),
    (10, "emergency", "Emergency"),
]

ADVICE = {
    "mild": "Home care is usually enough for now. Watch how you feel over the next few days.",
    "moderate": "Keep an eye on it. If it is not getting better in two to three days, see a doctor or pharmacist.",
    "severe": "Please see a doctor soon, ideally today. Do not wait for it to get worse.",
    "emergency": "Get medical help now. Call your local emergency number or go to the nearest emergency department.",
}

NO_SOURCE_ADVICE = "I have no trusted guide for this yet. Please ask a pharmacist or doctor, especially if it lasts or gets worse."

RISK_CONTEXT = {"infant", "child", "older adult", "pregnant", "diabetes", "asthma", "heart condition", "weakened immunity"}


def level_for(score: int) -> tuple[str, str]:
    for top, key, label in LEVELS:
        if score <= top:
            return key, label
    return "emergency", "Emergency"


def compute(state: SessionState, tier: str, covered: bool = True) -> dict:
    """Return {score, max, level, label, reasons[], advice}. `tier` is the warning-sign tier."""
    reasons: list[str] = []
    pts = 0

    sev = (state.severity or {}).get("level")
    if sev == "severe":
        pts += 4
        reasons.append("You described it as severe.")
    elif sev == "moderate":
        pts += 2
        reasons.append("You described it as moderate.")
    elif sev == "mild":
        reasons.append("You described it as mild.")
    else:
        pts += 1
        reasons.append("How strong it is was not stated.")

    days = (state.duration or {}).get("days")
    if days is not None and days >= 14:
        pts += 3
        reasons.append("It has lasted two weeks or more.")
    elif days is not None and days >= 7:
        pts += 2
        reasons.append("It has lasted a week or more.")
    elif days is not None and days >= 3:
        pts += 1
        reasons.append("It has lasted three days or more.")

    keys = {s["key"] for s in state.symptoms}
    if len(keys) >= 3:
        pts += 1
        reasons.append("Several symptoms together.")
    if "fever" in keys:
        pts += 1
        reasons.append("A fever was mentioned.")

    risk = [c for c in state.context if c in RISK_CONTEXT]
    if risk:
        pts += 2
        reasons.append("Extra care is wise for some people, such as babies, older adults, pregnancy or long-term conditions.")

    score = max(1, min(9, 1 + pts))
    if sev == "severe":
        score = max(score, 7)
    elif sev == "moderate":
        score = max(score, 4)
    if tier == "urgent":
        score = max(score, 8)
        reasons.append("A warning sign was found in your message.")
    if tier in ("emergency", "crisis"):
        score = 10
        reasons = ["A serious warning sign was found in your message."]

    key, label = level_for(score)
    advice = ADVICE[key]
    if not covered and key in ("mild", "moderate"):
        # No trusted source matched, so never say "home care is enough".
        advice = NO_SOURCE_ADVICE
    return {"score": score, "max": 10, "level": key, "label": label, "reasons": reasons[:4], "advice": advice}
