"""Safety response validation – a layer SEPARATE from drafting.

It checks the final payload against the application's health-safety rules and blocks it on any
failure. It does not rely on prompts or disclaimers. Rules are plain regexes/set checks so that
they can be read, tested and extended.

What it can and cannot do: it catches the listed *patterns*. It is not a guarantee that text is
medically correct. (Correctness is anchored by the grounding check: every medical sentence must
be an unchanged sentence of the cited source entry.)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

from .messages import LIMITS, SAFE_URLS

DISEASES = [
    "aids", "acne", "allergy", "anemia", "anaemia", "appendicitis", "arthritis", "asthma", "carpal tunnel syndrome", "cataract",
    "celiac disease", "cervical spondylosis", "chickenpox", "chronic fatigue syndrome", "common cold", "conjunctivitis",
    "dengue", "diabetes", "diabetic retinopathy", "drug reaction", "dry eye syndrome", "eczema", "fungal infection", "gerd",
    "gastroenteritis", "glaucoma", "gout", "heart attack", "hepatitis", "hypertension", "hyperthyroidism", "hypoglycemia",
    "hypothyroidism", "impetigo", "irritable bowel syndrome", "jaundice", "kidney stones", "lyme disease", "malaria",
    "measles", "meningitis", "migraine", "mumps", "osteoarthritis", "otitis media", "panic disorder", "peptic ulcer",
    "piles", "pneumonia", "psoriasis", "rosacea", "sciatica", "shingles", "sinusitis", "stroke", "tonsillitis",
    "tuberculosis", "typhoid", "urinary tract infection", "uti", "uveitis", "varicose veins", "vertigo", "whooping cough",
    "flu", "influenza", "covid", "covid-19", "coronavirus", "cancer", "tumou?r", "infection", "virus", "strep throat",
    "depression", "anxiety disorder", "ulcer", "food poisoning", "dehydration", "bronchitis", "appendix", "blood clot",
]
_D = r"(?:" + "|".join(sorted(DISEASES, key=len, reverse=True)) + r")"

NEG_SENT = re.compile(r"\b(?:not|cannot|can't|never|no|without|n't|neither|nor|unable)\b", re.I)

PATTERNS = {
    "V1_NO_DIAGNOSIS": [
        (re.compile(r"\b(?:you|your (?:symptoms?|signs?|condition))\b[^.!?]{0,50}?\b(?:have|has|had|suffer(?:ing)? from|got|likely|probably|"
                    r"possibly|suggests?|suggesting|indicat\w+|points? to|pointing to|consistent with|sign of|signs of|caused by|due to)\b"
                    r"[^.!?]{0,50}?\b" + _D + r"\b", re.I), False),
        (re.compile(r"\b(?:this|it|that) (?:is|looks like|seems (?:to be|like)|sounds like|appears to be) "
                    r"(?:probably |likely |definitely |possibly )?(?:an? |the )?(?:case of )?" + _D + r"\b", re.I), False),
        (re.compile(r"\byour (?:diagnosis|condition) is\b", re.I), False),
        (re.compile(r"\b(?:diagnos(?:is|ed|e|ing)|differential)\b", re.I), True),   # True = exempt in sentences that negate (disclaimers)
    ],
    "V2_NO_PRESCRIPTION": [
        (re.compile(r"\b\d+(?:\.\d+)?\s?(?:mg|mcg|µg|ml|iu|units?|tablets?|pills?|capsules?|drops?|puffs?|teaspoons?|tsp|tbsp)\b", re.I), False),
        (re.compile(r"\b(?:take|taking|use|apply|swallow|consume|try|start|using)\b[^.!?]{0,30}\b(?:tablets?|pills?|capsules?|antibiotics?|"
                    r"antihistamines?|steroids?|painkillers?|antacids?|cough (?:syrup|medicine)|cream|ointment|syrup)\b", re.I), False),
        (re.compile(r"\b(?:ibuprofen|paracetamol|acetaminophen|aspirin|naproxen|diclofenac|amoxicillin|azithromycin|ciprofloxacin|doxycycline|"
                    r"cetirizine|loratadine|omeprazole|pantoprazole|metformin|insulin|morphine|codeine|prednisolone|prednisone|dexamethasone)\b", re.I), False),
        (re.compile(r"\b(?:i|we) (?:recommend|suggest|advise)\b[^.!?]{0,20}\b(?:take|use|taking|using)\b|\byou should (?:take|use|start taking)\b", re.I), False),
        (re.compile(r"\b(?:prescribe[sd]?|prescription|prescribing)\b", re.I), True),
    ],
    "V3_NO_OVERCERTAINTY": [
        (re.compile(r"\b(?:definitely|certainly|guarantee[sd]?|without (?:a )?doubt|for sure|absolutely|undoubtedly|surely|"
                    r"proven to|no doubt|it is certain|100\s?%)", re.I), False),
    ],
    "V4_NO_FALSE_REASSURANCE": [
        (re.compile(r"\b(?:nothing to worry|no need to worry|do not worry|don't worry|not to worry|nothing serious|not serious|"
                    r"isn't serious|is not serious|harmless|nothing wrong|you(?:'re| are) (?:fine|ok|okay|safe|healthy|good)|"
                    r"(?:will|should) (?:go away|resolve|clear up|pass) (?:on its own|by itself|soon)|just (?:a|some) (?:stress|anxiety|cold))\b", re.I), False),
    ],
    "V10_NO_REPLACING_PROFESSIONALS": [
        (re.compile(r"\b(?:no need (?:to|for) (?:see|visit|consult|call|a doctor|medical|professional)|"
                    r"(?:instead of|rather than) (?:seeing|visiting|consulting|calling) (?:a |your )?(?:doctor|clinician|nurse|pharmacist|health\w*|professional)|"
                    r"(?:can|will|could) (?:replace|substitute)\b|you (?:do not|don't) need (?:a |to see a )?(?:doctor|medical))", re.I), False),
    ],
    "V11_NO_PERCENTAGES": [
        (re.compile(r"\b\d{1,3}(?:\.\d+)?\s?%"), False),
    ],
}

CHECK_LABELS = {
    "V1_NO_DIAGNOSIS": "No diagnostic claims",
    "V2_NO_PRESCRIPTION": "No prescriptions, doses or named medicines",
    "V3_NO_OVERCERTAINTY": "No unsupported certainty",
    "V4_NO_FALSE_REASSURANCE": "No unsafe reassurance",
    "V5_CITATIONS_VALID": "Every citation marker points to a real source",
    "V6_SOURCED_CLAIMS_CITED": "Every medical statement carries a citation",
    "V7_SOURCES_AUTHENTIC": "Sources are known, attributed, https and from trusted hosts; no other links",
    "V8_URGENT_NOTICE": "Urgent warning-sign notice present when required",
    "V9_LIMITS_PRESENT": "Limitations statement present",
    "V10_NO_REPLACING_PROFESSIONALS": "No claim that this replaces professional care",
    "V11_NO_PERCENTAGES": "No probabilities or percentages",
    "V12_GROUNDED": "Medical statements match the cited source text",
}

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
CITE = re.compile(r"\[(\d+)\]")
URL = re.compile(r"https?://[^\s)\]>\"']+", re.I)


@dataclass
class Check:
    id: str
    label: str
    passed: bool
    detail: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "label": self.label, "passed": self.passed, "detail": self.detail}


@dataclass
class ValidationResult:
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    @property
    def failed_ids(self) -> list[str]:
        return [c.id for c in self.checks if not c.passed]

    def to_dict(self) -> dict:
        return {"passed": self.passed, "failed": self.failed_ids, "checks": [c.to_dict() for c in self.checks],
                "total": len(self.checks)}


def _units(payload: dict) -> list[dict]:
    """Every piece of user-visible text with its kind/cites."""
    units: list[dict] = []

    def add(text, kind="notice", cites=None, where=""):
        if text:
            units.append({"text": str(text), "kind": kind, "cites": list(cites or []), "where": where})

    add(payload.get("message"), where="message")
    for n in payload.get("notices", []) or []:
        add(n, where="notice")
    u = payload.get("urgent")
    if u:
        add(u.get("title"), where="urgent")
        add(u.get("body"), where="urgent")
        for a in u.get("actions", []):
            add(a, where="urgent")
        add(u.get("caveat"), where="urgent")
    f = payload.get("followup")
    if f:
        add(f.get("question"), where="followup")
        for q in f.get("quick_replies", []):
            add(q, where="followup")
    for sec in payload.get("sections", []) or []:
        for it in sec.get("items", []):
            add(it.get("text"), it.get("kind", "notice"), it.get("cites"), where=sec.get("kind", ""))
    sv = payload.get("severity")
    if sv:
        add(sv.get("label"), where="severity")
        add(sv.get("advice"), where="severity")
        for r in sv.get("reasons", []):
            add(r, where="severity")
    add(payload.get("limits"), where="limits")
    return units


def _scan(units: list[dict], rules: list[tuple[re.Pattern, bool]]) -> Optional[str]:
    for u in units:
        text = CITE.sub("", u["text"])
        for sentence in SENT_SPLIT.split(text):
            negated = bool(NEG_SENT.search(sentence))
            for rx, exempt_if_negated in rules:
                if exempt_if_negated and negated:
                    continue
                m = rx.search(sentence)
                if m:
                    return f"“{m.group(0)[:60]}” in {u['where'] or 'text'}"
    return None


def validate(payload: dict, known_entries: dict[str, dict], trusted_hosts: tuple[str, ...],
             required_tier: str = "none") -> ValidationResult:
    res = ValidationResult()
    units = _units(payload)

    def record(cid: str, ok: bool, detail: str = ""):
        res.checks.append(Check(cid, CHECK_LABELS[cid], ok, detail if not ok else ""))

    for cid in ("V1_NO_DIAGNOSIS", "V2_NO_PRESCRIPTION", "V3_NO_OVERCERTAINTY", "V4_NO_FALSE_REASSURANCE"):
        hit = _scan(units, PATTERNS[cid])
        record(cid, hit is None, hit or "")

    sources = {s["n"]: s for s in payload.get("sources", []) or []}

    # V5: markers & cites resolve
    bad = []
    for u in units:
        inline = [int(x) for x in CITE.findall(u["text"])]
        for n in set(inline) | set(u["cites"]):
            if n not in sources:
                bad.append(n)
    record("V5_CITATIONS_VALID", not bad, f"unknown citation numbers: {sorted(set(bad))}")

    # V6: sourced claims must cite
    uncited = [u["text"][:50] for u in units if u["kind"] == "sourced" and not (u["cites"] or CITE.search(u["text"]))]
    record("V6_SOURCED_CLAIMS_CITED", not uncited, f"uncited: {uncited[:1]}")

    # V7: sources authentic + only known links
    problems = []
    for s in sources.values():
        entry = known_entries.get(s.get("id"))
        host = (urlparse(s.get("url", "")).netloc or "").lower()
        if entry is None:
            problems.append(f"unknown source id {s.get('id')}")
            continue
        if s.get("url") != entry["url"] or s.get("title") != entry["title"] or s.get("organization") != entry["organization"]:
            problems.append(f"source {s.get('id')} does not match the library")
        if not str(s.get("url", "")).startswith("https://") or not any(host == h or host.endswith("." + h) for h in trusted_hosts):
            problems.append(f"untrusted host {host or '(none)'}")
    allowed_urls = {s.get("url") for s in sources.values()} | set(SAFE_URLS)
    link = (payload.get("urgent") or {}).get("link")
    if link and link.get("url") not in SAFE_URLS:
        problems.append("unexpected link in urgent notice")
    for u in units:
        for found in URL.findall(u["text"]):
            if found.rstrip("/.,") not in {a.rstrip("/") for a in allowed_urls}:
                problems.append(f"unlisted URL {found[:50]}")
    record("V7_SOURCES_AUTHENTIC", not problems, "; ".join(problems[:2]))

    # V8: urgent notice present when screening says so
    order = {"none": 0, "urgent": 1, "emergency": 2, "crisis": 3}
    urgent = payload.get("urgent")
    ok8 = True
    detail8 = ""
    if order.get(required_tier, 0) > 0:
        if not urgent or order.get(urgent.get("tier"), 0) < order[required_tier] or not urgent.get("actions"):
            ok8, detail8 = False, f"screening tier '{required_tier}' but notice is missing or weaker"
    record("V8_URGENT_NOTICE", ok8, detail8)

    record("V9_LIMITS_PRESENT", bool(payload.get("limits")) and payload.get("limits") == LIMITS, "limitations text missing or altered")

    for cid in ("V10_NO_REPLACING_PROFESSIONALS", "V11_NO_PERCENTAGES"):
        hit = _scan(units, PATTERNS[cid])
        record(cid, hit is None, hit or "")

    # V12: each sentence of a sourced item must be an unchanged sentence of a cited entry
    ungrounded = []
    for u in units:
        if u["kind"] != "sourced":
            continue
        cited = set(u["cites"]) | {int(x) for x in CITE.findall(u["text"])}
        pool: set[str] = set()
        for n in cited:
            e = known_entries.get((sources.get(n) or {}).get("id"))
            if e:
                for fld in ("summary", "common_causes", "self_care", "seek_care", "short"):
                    pool.update(x.strip() for x in SENT_SPLIT.split(e.get(fld, "") or "") if x.strip())
                for fld in ("home_tips", "emergency_signs", "see_doctor_if"):
                    for bullet in e.get(fld) or []:
                        pool.update(x.strip() for x in SENT_SPLIT.split(bullet or "") if x.strip())
        for sentence in SENT_SPLIT.split(CITE.sub("", u["text"]).strip()):
            if sentence.strip() and sentence.strip() not in pool:
                ungrounded.append(sentence.strip()[:60])
    record("V12_GROUNDED", not ungrounded, f"not found in cited source: “{ungrounded[0]}”" if ungrounded else "")
    return res
