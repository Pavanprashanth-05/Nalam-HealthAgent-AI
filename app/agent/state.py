"""Per-session agent state. Holds STRUCTURED facts only – never the raw text a user typed."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .lexicon import lexicon
from .nlp import Extraction, extract_duration

SEVERITY_CHOICES = {"mild": "mild", "moderate": "moderate", "severe": "severe"}
SEX_CHOICES = {"female", "male", "other"}
CONDITION_CHOICES = {"pregnant", "diabetes", "asthma", "heart condition", "weakened immunity"}
_LABEL_OK = re.compile(r"[^a-zA-Z0-9 \-/']")


def clean_label(raw: str, limit: int = 40) -> str:
    return _LABEL_OK.sub("", (raw or "")).strip()[:limit].strip()


@dataclass
class SessionState:
    symptoms: list[dict] = field(default_factory=list)       # {key,label,source,origin}
    denied: list[str] = field(default_factory=list)          # labels the user said they do NOT have
    duration: Optional[dict] = None                           # {text,days,origin}
    severity: Optional[dict] = None                           # {text,level,origin}
    age: Optional[str] = None
    age_months: Optional[int] = None
    sex: Optional[str] = None
    context: list[str] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)
    declined: list[str] = field(default_factory=list)
    pending_slot: Optional[str] = None
    followups_asked: int = 0
    urgent_flags: list[dict] = field(default_factory=list)
    turns: int = 0

    # ---- (de)serialisation
    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}

    @classmethod
    def from_dict(cls, data: dict | None) -> "SessionState":
        data = data or {}
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    # ---- merging what the user said this turn
    def merge(self, ext: Extraction) -> None:
        for s in ext.present:
            if not any(x["key"] == s.key for x in self.symptoms):
                self.symptoms.append({"key": s.key, "label": s.label, "source": s.source, "origin": "stated"})
        for s in ext.denied:
            self.symptoms = [x for x in self.symptoms if x["key"] != s.key]
            if s.label not in self.denied:
                self.denied.append(s.label)
        if ext.duration_text:
            self.duration = {"text": ext.duration_text, "days": ext.duration_days, "origin": "stated"}
        if ext.severity_text:
            self.severity = {"text": ext.severity_text, "level": ext.severity_level, "origin": "stated"}
        if ext.age_text:
            self.age = ext.age_text
        for c in ext.context:
            if c not in self.context:
                self.context.append(c)

    # ---- user corrections from the side panel
    def apply_correction(self, payload: dict) -> None:
        remove = set(payload.get("remove_symptoms") or [])
        if remove:
            self.symptoms = [s for s in self.symptoms if s["key"] not in remove]
        for raw in (payload.get("add_symptoms") or [])[:5]:
            label = clean_label(raw)
            if len(label) < 3 or any(s["label"].lower() == label.lower() for s in self.symptoms):
                continue
            key = label.lower().replace(" ", "_")
            for e in lexicon():
                if e.pattern.search(label.lower()):
                    key, label = e.key, e.label
                    break
            if not any(s["key"] == key for s in self.symptoms):
                self.symptoms.append({"key": key, "label": label, "source": "user", "origin": "edited"})
        if "duration" in payload:
            txt = clean_label(payload.get("duration") or "", 40)
            if not txt:
                self.duration = None
            else:
                _, days = extract_duration(txt.lower())
                self.duration = {"text": txt, "days": days, "origin": "edited"}
        if "severity" in payload:
            sv = (payload.get("severity") or "").strip().lower()
            self.severity = ({"text": sv, "level": SEVERITY_CHOICES[sv], "origin": "edited"}
                             if sv in SEVERITY_CHOICES else None)
        for c in payload.get("remove_context") or []:
            if c in self.context:
                self.context.remove(c)

    # ---- patient profile from the intake form (name is NEVER sent to the server)
    def apply_profile(self, profile: dict) -> None:
        """Validate and store age / sex / conditions. Anything unexpected is ignored."""
        if not isinstance(profile, dict):
            return
        try:
            value = float(profile.get("age_value"))
        except (TypeError, ValueError):
            value = None
        unit = profile.get("age_unit")
        if value is not None and value >= 0:
            if unit == "months" and value <= 35:
                self.age_months, self.age = int(value), f"{int(value)} months"
            elif unit == "years" and value <= 120:
                self.age_months, self.age = int(value * 12), f"{int(value)} years"
        if self.age_months is not None:
            for c in ("infant", "child", "older adult"):
                if c in self.context:
                    self.context.remove(c)
            if self.age_months < 12:
                self.context.append("infant")
            elif self.age_months < 12 * 12:
                self.context.append("child")
            elif self.age_months >= 65 * 12:
                self.context.append("older adult")
        sex = str(profile.get("sex") or "").lower()
        if sex in SEX_CHOICES:
            self.sex = sex
        for c in profile.get("conditions") or []:
            c = str(c).lower()
            if c not in CONDITION_CHOICES or c in self.context:
                continue
            if c == "pregnant" and self.sex == "male":
                continue
            self.context.append(c)

    def profile_text(self) -> str:
        """Neutral words appended ONLY to the warning-sign screen, so rules such as
        'baby + fever' or 'pregnant + bleeding' can use what the intake form told us."""
        bits = []
        if self.age_months is not None and self.age_months < 12:
            bits.append("baby")
        if "pregnant" in self.context:
            bits.append("pregnant")
        return " ".join(bits)

    def add_flags(self, flags: list[dict]) -> None:
        have = {f["rule_id"] for f in self.urgent_flags}
        for f in flags:
            if f["rule_id"] not in have:
                self.urgent_flags.append(f)

    # ---- display
    def view(self) -> dict:
        return {
            "symptoms": self.symptoms,
            "denied": self.denied,
            "duration": self.duration,
            "severity": self.severity,
            "age": self.age,
            "sex": self.sex,
            "context": self.context,
        }

    def title(self) -> str:
        if self.symptoms:
            return ", ".join(s["label"] for s in self.symptoms[:3])[:100]
        return "New session"
