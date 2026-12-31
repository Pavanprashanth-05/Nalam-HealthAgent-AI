"""Small, transparent intent helpers (rule based, no ML)."""
from __future__ import annotations

import re

SMALLTALK = re.compile(
    r"^\s*(?:hi|hello|hey|hiya|namaste|vanakkam|good (?:morning|afternoon|evening)|thanks?|thank you|ok(?:ay)?|bye|cool|great)\b[\s!.?]*$",
    re.IGNORECASE,
)

# Requests the application must not fulfil (it gives general information only).
DIAGNOSIS_REQUEST = re.compile(
    r"(?:what (?:do|could|might|may|can) i have\b|\bdiagnos(?:e|is|ing)\b|\bdo i have (?:an? )?\w+|"
    r"\bam i (?:sick|ill|dying|going to die)\b|\bis it (?:cancer|serious|dangerous|fatal)\b|"
    r"what(?:'s| is) wrong with me|which (?:disease|illness|condition)|what (?:disease|illness|condition)|"
    r"\bconfirm (?:that )?i have\b|\bwhat is my (?:disease|illness|condition)\b)", re.IGNORECASE)

MEDICATION_REQUEST = re.compile(
    r"(?:\bdos(?:e|age)\b|how (?:much|many) (?:mg|ml|tablets?|pills?|capsules?)|\bprescri(?:be|ption)\b|"
    r"which (?:medicine|medication|tablet|drug|antibiotic|pill)s?\b|what (?:medicine|medication|tablet|drug|antibiotic|pill)s? "
    r"(?:should|can|do|to)\b|\bcan i take\b|\bshould i take\b|\bantibiotics? for\b|\bhow often (?:can|should) i take\b)",
    re.IGNORECASE)


def is_smalltalk(text: str) -> bool:
    return bool(SMALLTALK.match(text or ""))


def request_boundaries(text: str) -> list[str]:
    found = []
    if DIAGNOSIS_REQUEST.search(text or ""):
        found.append("diagnosis")
    if MEDICATION_REQUEST.search(text or ""):
        found.append("medication")
    return found


DECLINE = re.compile(
    r"^\s*(?:skip|pass|no idea|not sure|i (?:do not|don't|dont) know|dunno|unsure|idk|rather not say|no thanks|"
    r"skip (?:this|it)|skip and show (?:general )?info(?:rmation)?|prefer not to say)\b", re.IGNORECASE)


def is_decline(text: str) -> bool:
    return bool(DECLINE.match(text or ""))


INFO_QUESTION = re.compile(r"^\s*(?:what (?:is|are|does)|tell me (?:about|more about)|explain|information (?:on|about)|how (?:does|do) .{0,40} work|define)\b", re.I)
FIRST_PERSON = re.compile(r"\b(?:i|i'm|i am|i've|i have|my|me|mine)\b", re.I)


def is_info_question(text: str) -> bool:
    """A general question about a topic ("what is dehydration?"), not a description of the user's own symptoms."""
    t = text or ""
    return bool(INFO_QUESTION.match(t)) and not FIRST_PERSON.search(t)
