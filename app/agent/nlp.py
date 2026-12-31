"""Understanding stage: turn free text into structured, user-stated facts.

Two cooperating components
--------------------------
1. DEEP LEARNING (optional at runtime): a pretrained transformer token-classification (NER)
   model from Hugging Face – by default `d4data/biomedical-ner-all` (a DistilBERT-based
   biomedical NER model). It tags spans such as symptoms, durations and severities. We use it
   *only for span tagging*; it never decides urgency, never diagnoses and never writes the answer.
2. RULES: a lexicon + regex layer that (a) maps spans to canonical symptom keys, (b) detects
   negation ("no fever"), (c) extracts explicitly stated duration / severity / age / context.

If the transformer cannot be loaded (no internet, no torch, disabled by config) the agent runs
on rules only and reports that honestly through `status()` – it never pretends otherwise.

Nothing is invented: a field stays `None` unless the user wrote it.
"""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .lexicon import HEALTH_WORDS, lexicon

log = logging.getLogger("nalam.nlp")

NUM_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10, "a few": 3, "few": 3, "couple of": 2,
             "a couple of": 2, "several": 5}
UNIT_DAYS = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30, "year": 365}

NEGATORS = re.compile(
    r"\b(?:no|not|without|never|none|denies|denied|nor|neither|don(?:'|’)?t have|do not have|doesn(?:'|’)?t have|"
    r"haven(?:'|’)?t (?:had|got)|have not (?:had|got)|free of|ruled out|absence of)\b", re.IGNORECASE)
NEG_BLOCK_NEXT = re.compile(r"^\s*(?:relief|improvement|change|better|luck|sleep|appetite|energy|help)\b", re.IGNORECASE)
CLAUSE_BREAK = re.compile(r"[.;!?]|\bbut\b|\band\b|,", re.IGNORECASE)


def is_negated(text: str, start: int, max_tokens: int = 4) -> bool:
    """True if a negator appears within `max_tokens` tokens before `start` in the same clause."""
    window = text[max(0, start - 60):start]
    parts = CLAUSE_BREAK.split(window)
    clause = parts[-1] if parts else window
    tokens = clause.split()
    tail = " ".join(tokens[-max_tokens:])
    m = None
    for m in NEGATORS.finditer(tail):
        pass
    if not m:
        return False
    after = tail[m.end():]
    return not NEG_BLOCK_NEXT.match(after)


@dataclass
class SymptomMention:
    key: str
    label: str
    source: str            # "lexicon" | "transformer"
    negated: bool = False


@dataclass
class Extraction:
    symptoms: list[SymptomMention] = field(default_factory=list)
    duration_text: Optional[str] = None
    duration_days: Optional[float] = None
    severity_text: Optional[str] = None
    severity_level: Optional[str] = None
    age_text: Optional[str] = None
    context: list[str] = field(default_factory=list)
    has_health_terms: bool = False
    backend: str = "rules"

    @property
    def present(self) -> list[SymptomMention]:
        return [s for s in self.symptoms if not s.negated]

    @property
    def denied(self) -> list[SymptomMention]:
        return [s for s in self.symptoms if s.negated]


# ------------------------------------------------------------------ duration
_NUM = r"(\d+(?:\.\d+)?|a couple of|a few|couple of|several|few|an|a|one|two|three|four|five|six|seven|eight|nine|ten)"
DUR_AGO = re.compile(rf"\b(?:started|began|begun|had it|it started)?\s*{_NUM}\s*(hours?|days?|weeks?|months?|years?)\s+ago\b", re.I)
DUR_FOR = re.compile(rf"\b(?:for|over|past|last|about|around|nearly|almost|roughly)\s+(?:the\s+)?(?:past\s+|last\s+)?{_NUM}\s*(hours?|days?|weeks?|months?|years?)\b(?![- ]?old\b)", re.I)
DUR_PLAIN = re.compile(rf"\b{_NUM}[- ]?(hour|day|week|month|year)s?(?![- ]?old\b)(?:[- ]long)?\b", re.I)
DUR_SINCE = re.compile(r"\b(?:since|started)\s+(yesterday|this morning|last night|today|last week|last month|the weekend|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
DUR_ALL = re.compile(r"\b(?:all|the whole)\s+(day|week|night)\b", re.I)


def _num(raw: str) -> Optional[float]:
    raw = raw.lower().strip()
    if raw in NUM_WORDS:
        return float(NUM_WORDS[raw])
    try:
        return float(raw)
    except ValueError:
        return None


DUR_LESS = re.compile(r"\bless than (?:an? |one )?(hour|day|week)\b", re.I)
DUR_MORE = re.compile(rf"\bmore than {_NUM}\s*(hour|day|week|month|year)s?\b", re.I)
DUR_RANGE = re.compile(r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*(hours?|days?|weeks?|months?)\b", re.I)


def extract_duration(text: str) -> tuple[Optional[str], Optional[float]]:
    m = DUR_LESS.search(text)
    if m:
        unit = m.group(1).lower()
        return f"less than a {unit}", UNIT_DAYS[unit]
    m = DUR_RANGE.search(text)
    if m:
        unit = m.group(3).lower().rstrip("s")
        return f"{m.group(1)}–{m.group(2)} {m.group(3).lower()}", float(m.group(2)) * UNIT_DAYS.get(unit, 1)
    m = DUR_MORE.search(text)
    if m:
        unit = m.group(2).lower()
        n = _num(m.group(1)) or 1
        return f"more than {m.group(1).lower()} {unit}{'s' if n != 1 else ''}", n * UNIT_DAYS.get(unit, 1)
    for rx, ago in ((DUR_AGO, True), (DUR_FOR, False)):
        m = rx.search(text)
        if m:
            n, unit = _num(m.group(1)), m.group(2).lower().rstrip("s")
            if n is not None:
                label = f"{m.group(1).lower()} {m.group(2).lower()}"
                return (f"started {label} ago" if ago else f"{label}"), n * UNIT_DAYS.get(unit, 1)
    m = DUR_SINCE.search(text)
    if m:
        return f"since {m.group(1).lower()}", None
    m = DUR_ALL.search(text)
    if m:
        return f"all {m.group(1).lower()}", None
    m = DUR_PLAIN.search(text)
    if m:
        n, unit = _num(m.group(1)), m.group(2).lower()
        if n is not None and n <= 400:
            return f"{m.group(1).lower()} {m.group(2).lower()}{'s' if n != 1 else ''}", n * UNIT_DAYS.get(unit, 1)
    return None, None


# ------------------------------------------------------------------ severity
SCORE = re.compile(r"\b(\d{1,2})\s*(?:/|out of)\s*10\b", re.I)
SEV_WORDS = [
    ("severe", re.compile(r"\b(?:sev[ie]+r+e*(?:ly)?|sevre|svere|savere|terrible|unbearable|excruciating|agonizing|agonising|intense|worst|very bad|really bad|extremely painful)\b", re.I)),
    ("moderate", re.compile(r"\b(?:moderate|medium|manageable|fairly bad|quite bad)\b", re.I)),
    ("mild", re.compile(r"\b(?:mild|slight|minor|a little|a bit)\b", re.I)),
]


def extract_severity(text: str) -> tuple[Optional[str], Optional[str]]:
    m = SCORE.search(text)
    if m:
        n = int(m.group(1))
        if 0 <= n <= 10:
            return f"{n}/10", "severe" if n >= 8 else "moderate" if n >= 4 else "mild"
    for level, rx in SEV_WORDS:  # ordered most → least severe (conservative)
        for m in rx.finditer(text):
            if not is_negated(text, m.start(), max_tokens=2):
                return m.group(0).lower(), level
    return None, None


# ------------------------------------------------------------------ age / context
AGE = re.compile(r"\b(\d{1,3})\s*[- ]?(?:years?|yrs?)[- ]?old\b|\bi(?:'|’)?m (\d{1,3})(?=\s*(?:years|yrs|yo|,|\.|and|$))|\bi am (\d{1,3})(?=\s*(?:years|yrs|yo|,|\.|and|$))", re.I)
MONTH_OLD = re.compile(r"\b(\d{1,2})[- ]?(?:month|week|day)s?[- ]?old\b", re.I)
CONTEXT_PATTERNS = {
    "pregnant": re.compile(r"\b(?:pregnan\w*|expecting a baby|weeks pregnant)\b", re.I),
    "infant": re.compile(r"\b(?:my (?:baby|infant|newborn)|newborn|infant|\d{1,2}[- ]?(?:month|week|day)s?[- ]?old)\b", re.I),
    "child": re.compile(r"\b(?:my (?:son|daughter|child|kid|toddler)|toddler)\b", re.I),
    "older adult": re.compile(r"\b(?:elderly|my (?:grand(?:mother|father|ma|pa)))\b", re.I),
    "diabetes": re.compile(r"\b(?:diabetic|diabetes)\b", re.I),
    "asthma": re.compile(r"\basthma\b", re.I),
    "heart condition": re.compile(r"\b(?:heart (?:condition|disease|problem|failure)|pacemaker)\b", re.I),
    "weakened immunity": re.compile(r"\b(?:immunocompromised|weak(?:ened)? immune|chemotherapy|organ transplant)\b", re.I),
}


def extract_context(text: str) -> tuple[Optional[str], list[str]]:
    ctx: list[str] = []
    age_text = None
    m = AGE.search(text)
    age_n = None
    if m:
        age_n = int(next(g for g in m.groups() if g))
        if 0 < age_n < 120:
            age_text = f"{age_n} years"
            if age_n < 12:
                ctx.append("child")
            elif age_n >= 65:
                ctx.append("older adult")
    for key, rx in CONTEXT_PATTERNS.items():
        for mm in rx.finditer(text):
            if not is_negated(text, mm.start()):
                if key not in ctx:
                    ctx.append(key)
                break
    return age_text, ctx


# ------------------------------------------------------------------ extractor
STOP_SPANS = {"pain", "problem", "problems", "issue", "issues", "feeling", "symptom", "symptoms", "bad", "hurt", "hurts"}


class SymptomExtractor:
    """Combines optional transformer NER with the rule layer."""

    def __init__(self, config: dict, ner_pipeline: Optional[Callable[[str], list[dict[str, Any]]]] = None):
        self.model_id = config.get("NER_MODEL_ID", "")
        self.min_score = float(config.get("NER_MIN_SCORE", 0.6))
        self.mode = str(config.get("USE_TRANSFORMERS", "auto")).lower()
        self._ner = ner_pipeline
        self._loaded = ner_pipeline is not None
        self._error: Optional[str] = None
        self._tried = ner_pipeline is not None or self.mode == "false"
        self._lock = threading.Lock()
        if self.mode == "false" and ner_pipeline is None:
            self._error = "Transformer NER disabled by configuration (USE_TRANSFORMERS=false)."

    # -- lazy, failure-tolerant model loading --------------------------------
    def _load(self) -> None:
        if self._tried:
            return
        with self._lock:
            if self._tried:
                return
            self._load_locked()
            self._tried = True

    def _load_locked(self) -> None:
        try:
            from transformers import pipeline  # heavy import, only when needed

            self._ner = pipeline("token-classification", model=self.model_id,
                                 aggregation_strategy="simple", device=-1)
            self._loaded = True
            log.info("NER model loaded: %s", self.model_id)
        except Exception as exc:  # ImportError, OSError (download), RuntimeError ...
            self._error = f"{type(exc).__name__}: {str(exc)[:160]}"
            self._loaded = False
            level = logging.WARNING if self.mode == "true" else logging.INFO
            log.log(level, "NER model unavailable, using rules only (%s)", self._error)

    def warm_up(self) -> None:
        self._load()

    def status(self) -> dict:
        return {
            "component": "symptom understanding",
            "backend": "transformer-ner + rules" if self._loaded else "rules only",
            "model_id": self.model_id if self._loaded else None,
            "configured_model_id": self.model_id,
            "loaded": self._loaded,
            "error": self._error,
        }

    # -- main -----------------------------------------------------------------
    def extract(self, text: str) -> Extraction:
        text = (text or "").strip()
        self._load()
        out = Extraction(backend="transformer-ner + rules" if self._loaded else "rules only")
        lowered = text.lower()
        spans: list[tuple[int, int]] = []

        for entry in lexicon():
            for m in entry.pattern.finditer(lowered):
                if any(s <= m.start() < e or s < m.end() <= e for s, e in spans if entry.key != "x"):
                    # overlapping match with a more specific earlier (curated) entry
                    continue
                spans.append((m.start(), m.end()))
                neg = is_negated(lowered, m.start())
                if not any(s.key == entry.key and s.negated == neg for s in out.symptoms):
                    out.symptoms.append(SymptomMention(entry.key, entry.label, "lexicon", neg))

        if self._loaded and self._ner is not None:
            try:
                for ent in self._ner(text):
                    label = str(ent.get("entity_group") or ent.get("entity") or "").lower()
                    score = float(ent.get("score", 0))
                    word = str(ent.get("word", "")).strip().lower()
                    start, end = int(ent.get("start", -1)), int(ent.get("end", -1))
                    if score < self.min_score or not word:
                        continue
                    if "duration" in label and not out.duration_text:
                        out.duration_text = word
                    elif "severity" in label and not out.severity_text:
                        out.severity_text = word
                    elif ("symptom" in label or "sign" in label) and re.fullmatch(r"[a-z][a-z \-']{2,39}", word):
                        if word in STOP_SPANS:
                            continue
                        if any(word in s.label or s.label in word for s in out.symptoms):
                            continue
                        if start >= 0 and any(s <= start < e for s, e in spans):
                            continue
                        neg = is_negated(lowered, start) if start >= 0 else False
                        out.symptoms.append(SymptomMention(word.replace(" ", "_"), word, "transformer", neg))
            except Exception as exc:  # never let a model failure break the agent
                log.warning("NER inference failed, continuing with rules (%s)", type(exc).__name__)
                self._error = f"inference error: {type(exc).__name__}"

        # Rule-extracted values take precedence over free-form NER text (they carry structure).
        d_text, d_days = extract_duration(lowered)
        if d_text:
            out.duration_text, out.duration_days = d_text, d_days
        s_text, s_level = extract_severity(lowered)
        if s_text:
            out.severity_text, out.severity_level = s_text, s_level
        elif out.severity_text:
            out.severity_level = None  # unknown mapping – keep text as stated, no invented level
        out.age_text, out.context = extract_context(lowered)
        out.has_health_terms = bool(HEALTH_WORDS.search(lowered)) or bool(out.symptoms)
        return out
