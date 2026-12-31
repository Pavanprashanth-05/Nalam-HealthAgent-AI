"""Symptom lexicon.

Curated patterns cover the symptoms that the knowledge library has pages for. The rest of the
vocabulary is reused from the legacy Smart Health Checker file `Symptom-severity.csv`
(its symptom names become extra, auto-generated patterns).

IMPORTANT: this lexicon only recognises *words a user wrote*. It does not infer anything.
"""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

LEGACY_CSV = Path(__file__).resolve().parents[2] / "data" / "legacy" / "Symptom-severity.csv"

# Legacy "symptoms" that are not symptoms (history/risk-factor items) – never extracted.
LEGACY_EXCLUDE = {
    "family_history", "extra_marital_contacts", "receiving_blood_transfusion",
    "receiving_unsterile_injections", "history_of_alcohol_consumption", "toxic_look",
    "altered_sensorium", "coma", "obesity", "scurring", "symptom", "muscle_pai",
}


@dataclass(frozen=True)
class LexEntry:
    key: str
    label: str
    pattern: re.Pattern
    curated: bool


def _c(p: str) -> re.Pattern:
    return re.compile(p, re.IGNORECASE)


CURATED: dict[str, tuple[str, str]] = {
    "fever": ("fever", r"\b(?:fever(?:ish)?|high temperature|running a temperature|febrile|temperature of)\b"),
    "headache": ("headache", r"\b(?:head ?aches?|migraines?|head (?:is |has been )?(?:pounding|hurting|aching)|my head hurts)\b"),
    "cough": ("cough", r"\b(?:cough(?:s|ing|ed)?)\b"),
    "sore_throat": ("sore throat", r"\b(?:sore throat|throat (?:pain|is sore|hurts|is scratchy)|scratchy throat|painful swallowing|hurts to swallow)\b"),
    "common_cold": ("cold", r"\b(?:(?:i |i've |ive |we |he |she )?(?:have|has|had|got|caught|catch|having|suffering from)\s+(?:(?:a|the)\s+)?(?:(?:bad|severe|heavy|nasty|terrible)\s+)?(?:common )?(?:cold|colds)|common cold|cold and cough|cough and cold|cold(?:s)? (?:for|since))\b(?!\s+(?:sweats?|hands?|feet|sores?|weather|intolerance|urticaria))"),
    "runny_nose": ("runny or blocked nose", r"\b(?:runny nose|stuffy nose|blocked nose|nasal congestion|congestion|sneezing|sniffles|cold symptoms)\b"),
    "nausea": ("nausea", r"\b(?:nausea|nauseous|nauseated|queasy|feel(?:ing)? sick|sick to my stomach)\b"),
    "vomiting": ("vomiting", r"\b(?:vomit(?:ing|ed|s)?|throwing up|threw up)\b"),
    "diarrhea": ("diarrhea", r"\b(?:diarrh?o?ea|loose (?:stools?|motions)|watery (?:stools?|poop))\b"),
    "dizziness": ("dizziness", r"\b(?:dizz(?:y|iness)|light-?headed(?:ness)?|vertigo|room (?:is )?spinning|spinning sensation)\b"),
    "fatigue": ("tiredness / fatigue", r"\b(?:fatigue[d]?|tired(?:ness)?|exhaust(?:ed|ion)|no energy|low energy|lethargic|lethargy|worn out)\b"),
    "back_pain": ("back pain", r"\b(?:back ?(?:pain|ache)|(?:lower |upper )?back (?:hurts|is sore|is aching|is stiff)|sore back)\b"),
    "abdominal_pain": ("stomach / belly pain", r"\b(?:(?:stomach|abdominal|belly|tummy) (?:pain|ache|cramps?)|stomach ?ache|stomach hurts|belly hurts|tummy hurts|cramps?)\b"),
    "heartburn": ("heartburn", r"\b(?:heartburn|acid reflux|acidity|indigestion)\b"),
    "rash": ("skin rash or itching", r"\b(?:rash(?:es)?|hives|itchy skin|itching|itchy(?!\s+(?:eyes?|nose|throat|ears?))|skin irritation)\b"),
    "shortness_of_breath": ("shortness of breath", r"\b(?:shortness of breath|short of breath|breathless(?:ness)?|out of breath|difficulty breathing|trouble breathing|hard to breathe|wheez(?:e|ing))\b"),
    "chest_pain": ("chest pain or tightness", r"\b(?:chest (?:pain|pressure|tightness|discomfort|heaviness)|tight chest|pain in (?:my |the )?chest)\b"),
    "insomnia": ("trouble sleeping", r"\b(?:insomnia|(?:can(?:'|’)?t|cannot|unable to) sleep|trouble sleeping|not sleeping|poor sleep|sleep problems|sleepless)\b"),
    "constipation": ("constipation", r"\b(?:constipat(?:ed|ion)|hard stools?)\b"),
    "dehydration": ("dehydration / thirst", r"\b(?:dehydrat(?:ed|ion)|very thirsty|dry mouth)\b"),
    "knee_pain": ("knee pain", r"\b(?:knee (?:pain|hurts|ache|clicks|clicking|is sore)|sore knee)\b"),
    "joint_pain": ("joint pain", r"\b(?:joint (?:pain|ache|aches)|aching joints|painful joints)\b"),
    "muscle_pain": ("muscle pain", r"\b(?:muscle (?:pain|ache|aches|soreness)|muscle ?ache|body ?ache|body pain)\b"),
    "ear_pain": ("ear pain", r"\b(?:ear ?(?:ache|pain)|ear hurts)\b"),
    "toothache": ("toothache", r"\b(?:tooth ?ache|tooth pain)\b"),
    "eye_irritation": ("eye irritation", r"\b(?:itchy eyes?|red eyes?|watery eyes?|eye irritation|irritated eyes?|burning eyes|eye pain|sore eyes|gritty eyes|pink eye)\b"),
    "anxiety": ("anxiety / worry", r"\b(?:anxiety|anxious|panic attacks?|feeling panicky)\b"),
    "low_mood": ("low mood", r"\b(?:feeling (?:very )?(?:low|down|sad)|depressed|low mood)\b"),
}


@lru_cache(maxsize=1)
def lexicon() -> tuple[LexEntry, ...]:
    entries: list[LexEntry] = [LexEntry(k, label, _c(pat), True) for k, (label, pat) in CURATED.items()]
    seen_labels = {e.label for e in entries}
    if LEGACY_CSV.exists():
        with open(LEGACY_CSV, newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                raw = (row.get("Symptom") or "").strip().lower().replace(" ", "_")
                if not raw or raw in LEGACY_EXCLUDE or raw in CURATED:
                    continue
                label = raw.replace("_", " ").strip()
                if label in seen_labels or len(label) < 5:
                    continue
                seen_labels.add(label)
                # allow simple word-boundary match with flexible whitespace
                pat = r"\b" + r"\s+".join(re.escape(w) for w in label.split()) + r"\b"
                entries.append(LexEntry(raw, label, _c(pat), False))
    return tuple(entries)


def label_for(key: str) -> str:
    for e in lexicon():
        if e.key == key:
            return e.label
    return key.replace("_", " ")


# Words that indicate the message is about health even if no symptom term matched.
HEALTH_WORDS = re.compile(
    r"\b(symptoms?|pain|ache|aching|hurts?|sick|ill|illness|unwell|doctor|medicine|medication|"
    r"hospital|clinic|health|healthy|injur(?:y|ed)|infection|allerg(?:y|ic)|bleeding|swelling|swollen|"
    r"treatment|self-care|dehydrat\w*|nutrition|sleep|stress|diet|weight|vitamins?|exercise|fitness|blood pressure|"
    r"cholesterol|pregnan\w*|vaccin\w*|cancer|diabetes|asthma|heart|medic\w*|pharmac\w*)\b", re.IGNORECASE)
