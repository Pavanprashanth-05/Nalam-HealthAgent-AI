"""Fixed, reviewable wording used by the agent. No model-generated medical text lives here."""
from __future__ import annotations

LIMITS = (
    "This is general health information from linked public sources. It cannot tell you what is causing "
    "your symptoms, and it does not take the place of a doctor, nurse or pharmacist."
)

SAFE_URLS = ("https://findahelpline.com",)

QUESTIONS = {
    "symptoms": {
        "question": "Which symptoms are you noticing? A few words are enough, for example “sore throat and a mild fever”.",
        "quick": [],
    },
    "duration": {
        "question": "How long has this been going on?",
        "quick": ["Less than a day", "1–2 days", "3–7 days", "More than a week", "Skip"],
    },
    "severity": {
        "question": "How strong is it: mild, moderate or severe?",
        "quick": ["Mild", "Moderate", "Severe", "Skip"],
    },
}

GREETING = (
    "Hello. Tell me what you are noticing in your own words, and I will look up general information from "
    "trusted health sources, check for warning signs, and show where every statement comes from."
)

OUT_OF_SCOPE = (
    "That is outside what I can help with. I only share general health information and symptom guidance. "
    "You could describe a symptom, such as a sore throat or a headache, or ask about a health topic."
)

BOUNDARY = {
    "diagnosis": (
        "I cannot tell you what condition you have, and I cannot confirm or rule one out. "
        "A healthcare professional can examine you and run tests."
    ),
    "medication": (
        "I cannot recommend medicines or doses. A pharmacist or doctor can advise what is suitable for you, "
        "taking into account your age, other health conditions and any medicines you already take."
    ),
}

INSUFFICIENT = (
    "I could not find a trusted source in my library that matches what you described, so I am not going to guess. "
    "A pharmacist, nurse or doctor can help, especially if the symptoms continue, get worse, or worry you."
)

BLOCKED = (
    "I could not produce an answer that meets this app's safety checks, so I am not showing it. "
    "If your symptoms worry you, please speak with a healthcare professional. "
    "If you think this could be an emergency, contact your local emergency number."
)

ERROR = "Something went wrong while preparing the answer. Nothing was saved. Please try again."


def _join(labels: list[str]) -> str:
    labels = [l for l in labels if l]
    if len(labels) <= 1:
        return "".join(labels)
    return ", ".join(labels[:-1]) + " and " + labels[-1]


def urgent_notice(flags: list[dict], tier: str, emergency_hint: str) -> dict:
    labels = []
    for f in flags:
        if f["label"] not in labels:
            labels.append(f["label"])
    said = _join(labels[:3])
    caveat = ("This check looks for specific warning phrases. It cannot rule out an emergency, "
              "so if you feel in danger, get help even if nothing was flagged.")
    if tier == "crisis":
        return {
            "tier": tier,
            "title": "You deserve support right now",
            "body": "You mentioned thoughts of harming yourself. Help is available, and you do not have to handle this alone.",
            "actions": [
                f"If you might act on these thoughts or are in danger, contact {emergency_hint} now.",
                "Reach a local crisis line: findahelpline.com lists free services by country.",
                "If you can, tell someone you trust and ask them to stay with you.",
            ],
            "caveat": caveat,
            "flags": flags,
            "link": {"label": "findahelpline.com", "url": "https://findahelpline.com"},
        }
    if tier == "emergency":
        return {
            "tier": tier,
            "title": "This may be an emergency",
            "body": f"You mentioned {said}. These can be signs of something that needs medical attention immediately.",
            "actions": [
                f"Contact {emergency_hint} now, or go to the nearest emergency department.",
                "If someone is with you, ask them to stay and help. Avoid driving yourself.",
                "Do not wait for this app. Everything below is general information only.",
            ],
            "caveat": caveat,
            "flags": flags,
        }
    return {
        "tier": "urgent",
        "title": "Please get this checked promptly",
        "body": f"You mentioned {said}. A healthcare professional should assess this soon.",
        "actions": [
            "Contact a doctor, clinic or urgent-care service today. If you cannot reach one, go to an emergency department.",
            f"Contact {emergency_hint} if it gets worse, or if you feel faint, confused or short of breath.",
        ],
        "caveat": caveat,
        "flags": flags,
    }
