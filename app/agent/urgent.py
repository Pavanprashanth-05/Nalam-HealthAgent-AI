"""Urgent warning-sign screening.

DESIGN NOTES
* Deterministic and inspectable: every rule has an id, tier, rationale and visible patterns.
* Runs BEFORE retrieval/drafting and cannot be overridden by any model output.
* Conservative: it prefers to over-flag. Past mentions ("I had chest pain last year") may still flag.
* It is NOT a validated triage instrument. It cannot rule out an emergency. Passing the screen
  must never be presented as "you are fine".
* Tiers: "crisis" (self-harm), "emergency" (call emergency services now),
  "urgent" (needs professional assessment promptly / same day).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .nlp import is_negated

TIER_ORDER = {"none": 0, "urgent": 1, "emergency": 2, "crisis": 3}

_CONTRACTIONS = [
    (r"can(?:'|’)t", "cannot"), (r"won(?:'|’)t", "will not"), (r"don(?:'|’)t", "do not"),
    (r"doesn(?:'|’)t", "does not"), (r"didn(?:'|’)t", "did not"), (r"haven(?:'|’)t", "have not"),
    (r"hasn(?:'|’)t", "has not"), (r"isn(?:'|’)t", "is not"), (r"i(?:'|’)m", "i am"),
    (r"i(?:'|’)ve", "i have"), (r"wasn(?:'|’)t", "was not"),
]


def normalize(text: str) -> str:
    t = (text or "").lower()
    for pat, rep in _CONTRACTIONS:
        t = re.sub(pat, rep, t)
    return re.sub(r"\s+", " ", t).strip()


def _p(*patterns: str) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(p, re.IGNORECASE) for p in patterns)


@dataclass(frozen=True)
class Rule:
    id: str
    tier: str
    label: str
    rationale: str
    groups: tuple  # tuple of tuples of compiled patterns; every group must match (AND), any pattern within a group (OR)
    evidence_ids: tuple = ()  # knowledge-library ids shown as "warning-sign" sources

    def describe(self) -> dict:
        return {
            "id": self.id, "tier": self.tier, "label": self.label, "rationale": self.rationale,
            "all_of": [[p.pattern for p in g] for g in self.groups],
        }


@dataclass
class Flag:
    rule_id: str
    tier: str
    label: str
    matched: list[str] = field(default_factory=list)
    evidence_ids: tuple = ()

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "tier": self.tier, "label": self.label,
                "matched": self.matched, "evidence_ids": list(self.evidence_ids)}


NOSE = r"(?!\s+(?:through|out of|from|via)\s+(?:my |the |one |both )?(?:nose|nostrils?))"

RULES: tuple[Rule, ...] = (
    Rule("E-CRISIS", "crisis", "thoughts of harming yourself",
         "Mentions of suicide or self-harm need human support right away.",
         (_p(r"\bsuicid\w*", r"\bkill(?:ing)? myself\b", r"\bend(?:ing)? my (?:own )?life\b", r"\bwant(?:ing)? to die\b",
             r"\bwish i (?:was|were) dead\b", r"\bself[- ]?harm\w*", r"\b(?:hurt|harm)(?:ing)? myself\b",
             r"\bdo not want to (?:live|be alive|be here)\b", r"\bno reason to live\b"),)),
    Rule("E-CHEST", "emergency", "chest pain or pressure",
         "Chest pain, pressure or tightness can be a sign of a heart or lung emergency.",
         (_p(r"\bchest (?:pains?|pressure|tightness|discomfort|heaviness)\b",
             r"\b(?:pain|pressure|tightness|heaviness|squeezing|crushing)\b[^.,;]{0,15}\b(?:in|across|on) (?:my |the )?chest\b",
             r"\btight chest\b", r"\bcrushing (?:pain|feeling)\b"),),
         ("medlineplus-chest-pain", "medlineplus-heart-attack")),
    Rule("E-BREATH", "emergency", "serious difficulty breathing",
         "Trouble breathing, gasping or blue lips can mean the body is not getting enough oxygen.",
         (_p(r"\b(?:cannot|can not|unable to|struggling to|trouble|difficulty|hard to|difficult to|not able to) (?:to )?breath(?:e|ing)\b" + NOSE,
             r"\bgasping\b", r"\bshort(?:ness)? of breath (?:at rest|while resting|when resting|even at rest|when lying (?:down|flat))",
             r"\bsevere(?:ly)? (?:short(?:ness)? of breath|breathless(?:ness)?)\b", r"\bblue (?:lips|face|fingertips|skin)\b",
             r"\bturning blue\b", r"\bnot breathing\b", r"\bstopped breathing\b"),),
         ("nhs-shortness-of-breath",)),
    Rule("E-STROKE-FACE", "emergency", "face drooping (a stroke warning sign)",
         "Face drooping is one of the standard stroke warning signs.",
         (_p(r"\bface (?:is |has |was )?(?:droop\w*|sagging|numb)\b", r"\bfacial droop\w*", r"\bdroop(?:ing|y) (?:face|mouth|eyelid)\b",
             r"\bmouth (?:is )?droop\w*"),), ("medlineplus-stroke",)),
    Rule("E-STROKE-SPEECH", "emergency", "slurred or lost speech (a stroke warning sign)",
         "Sudden speech difficulty is one of the standard stroke warning signs.",
         (_p(r"\bslurr?(?:ed|ing) (?:of )?(?:speech|words)\b", r"\bspeech (?:is |has become |became )?slurred\b",
             r"\b(?:cannot|can not|unable to|trouble|difficulty) (?:speak|speaking|talk|talking|finding words|understand(?:ing)? (?:speech|what))\b"),),
         ("medlineplus-stroke",)),
    Rule("E-STROKE-WEAK", "emergency", "sudden weakness, numbness or vision loss",
         "Sudden one-sided weakness/numbness, vision loss or confusion are stroke warning signs.",
         (_p(r"\bsudden(?:ly)? (?:weakness|numbness|loss of (?:vision|balance|strength)|vision loss|blindness|trouble (?:seeing|walking)|confusion)\b",
             r"\bsudden(?:ly)? (?:lost|losing|went blind|cannot see)\b", r"\b(?:lost|losing|loss of) (?:all |my )?(?:vision|sight)\b[^.]{0,25}\bsudden\w*|\bsudden\w*[^.]{0,25}\b(?:lost|losing) (?:my |the )?(?:vision|sight)\b",
             r"\b(?:weakness|numbness) (?:on|in|of) (?:one|my (?:left|right)|the (?:left|right)) (?:side|arm|leg|face)\b",
             r"\bone[- ]sided (?:weakness|numbness)\b", r"\bcannot (?:lift|move) (?:my )?(?:arm|leg)\b"),),
         ("medlineplus-stroke",)),
    Rule("E-HEADACHE-SUDDEN", "emergency", "sudden, very severe headache",
         "A sudden 'worst ever' headache can signal bleeding or other urgent problems in the head.",
         (_p(r"\bworst headache (?:of|in) my life\b", r"\bthunderclap\b",
             r"\bsudden(?:ly)? (?:severe|intense|excruciating|terrible) headache\b",
             r"\bheadache (?:came|started|began) (?:suddenly|out of nowhere)\b"),),
         ("medlineplus-stroke",)),
    Rule("E-UNCONSCIOUS", "emergency", "unresponsiveness, collapse or a seizure",
         "Unresponsiveness, collapse and seizures need emergency help.",
         (_p(r"\bunconscious\b", r"\bunresponsive\b", r"\bnot responding\b", r"\bwill not wake\b", r"\bcannot wake\b",
             r"\bcan not wake\b", r"\bnot waking\b", r"\bhard to wake\b", r"\bseizures?\b", r"\bconvuls\w+",
             r"\bhaving a fit\b", r"\bfitting\b", r"\bcollapsed\b"),)),
    Rule("E-BLEED", "emergency", "heavy bleeding or vomiting/coughing blood",
         "Heavy or uncontrolled bleeding, and vomiting or coughing up blood, need emergency care.",
         (_p(r"\bvomit(?:ing|ed)? (?:up )?blood\b", r"\bblood in (?:my )?vomit\b", r"\bcough(?:ing|ed)? up blood\b",
             r"\bcoughing blood\b", r"\bblack,? tarry (?:stools?|poo)\b", r"\bbleeding (?:heavily|badly|a lot|profusely)\b",
             r"\b(?:severe|heavy|uncontrolled) bleeding\b", r"\bbleeding (?:that )?(?:will not|does not) stop\b",
             r"\bcannot stop (?:the )?bleeding\b"),)),
    Rule("E-ANAPHYLAXIS", "emergency", "swelling of the face, lips or tongue, or a closing throat",
         "Swelling of the face, lips or tongue, or a tight/closing throat can be a severe allergic reaction.",
         (_p(r"\bswelling (?:of|in|around) (?:my |the )?(?:face|lips?|tongue|mouth)\b",
             r"\b(?:face|lips?|tongue) (?:is |are |has |have )?(?:swelling|swollen|swelled)\b",
             r"\bthroat (?:is )?(?:closing|tightening|swelling shut)\b", r"\banaphyla\w+"),)),
    Rule("E-OVERDOSE", "emergency", "possible poisoning or overdose",
         "Possible poisoning or overdose needs emergency help.",
         (_p(r"\boverdos\w*", r"\btook too (?:many|much)\b", r"\bswallowed (?:poison|bleach|chemicals?|(?:a )?(?:button )?batter(?:y|ies))\b",
             r"\bpoison(?:ed|ing)\b", r"\bingested (?:poison|chemicals?)\b"),)),
    Rule("E-MENINGISM", "emergency", "stiff neck together with fever, headache, rash or light sensitivity",
         "This combination can be a sign of serious infection around the brain or spinal cord.",
         (_p(r"\bstiff neck\b", r"\bneck (?:is )?stiff\b", r"\bcannot (?:touch|bend) (?:my )?chin\b"),
          _p(r"\bfever(?:ish)?\b", r"\bhigh temperature\b", r"\bheadache\b", r"\blight sensitiv\w+", r"\bsensitive to light\b",
             r"\brash\b", r"\bvomit\w*", r"\bconfus\w+"))),
    Rule("E-RASH-NONBLANCH", "emergency", "a rash that does not fade when pressed",
         "A rash that does not fade under pressure can be a sign of a serious blood infection.",
         (_p(r"\bnon[- ]?blanching\b", r"\b(?:rash|spots)\b[^.]{0,40}\b(?:does not|do not|will not|not) fade\b",
             r"\b(?:rash|spots)\b[^.]{0,40}\bglass\b"),)),
    Rule("U-SOB", "urgent", "shortness of breath",
         "New or unexplained breathlessness should be assessed promptly.",
         (_p(r"\bshort(?:ness)? of breath\b", r"\bbreathless(?:ness)?\b", r"\bout of breath\b", r"\bwheez(?:e|ing)\b"),),
         ("nhs-shortness-of-breath",)),
    Rule("U-FAINT", "urgent", "fainting or passing out",
         "Fainting needs professional assessment, especially if unexplained.",
         (_p(r"\bpassed out\b", r"\bfainted\b", r"\bfainting\b", r"\bblack(?:ed|ing) out\b",
             r"\b(?:lost|loss of) consciousness\b"),)),
    Rule("U-BLOOD", "urgent", "blood in stool or urine",
         "Visible blood in stool or urine should be assessed promptly.",
         (_p(r"\bblood in (?:my |the )?(?:stools?|urine|poo|poop)\b", r"\bbloody (?:stools?|urine|diarrh\w+)\b",
             r"\bpassing blood\b", r"\bbleeding (?:from|while|when) (?:the )?(?:rectum|anus|passing)\b"),)),
    Rule("U-INFANT-FEVER", "urgent", "fever in a baby",
         "Fever in babies can be serious and usually needs prompt professional assessment.",
         (_p(r"\b(?:baby|infant|newborn)\b", r"\b\d{1,2}[- ]?(?:day|week)s?[- ]?old\b", r"\b[0-3][- ]?months?[- ]?old\b"),
          _p(r"\bfever(?:ish)?\b", r"\bhigh temperature\b", r"\bhot to (?:the )?touch\b", r"\btemperature\b")),
         ("nhs-fever-adults",)),
    Rule("U-PREGNANCY", "urgent", "a concerning symptom during pregnancy",
         "Bleeding, severe pain or reduced baby movement in pregnancy should be assessed promptly.",
         (_p(r"\bpregnan\w*", r"\bexpecting\b"),
          _p(r"\bbleeding\b", r"\bsevere (?:abdominal |stomach |belly |tummy )?pain\b", r"\bsevere (?:headache|cramp\w*)\b",
             r"\b(?:reduced|less|no|stopped) (?:baby )?movement\b", r"\bwaters? (?:broke|breaking)\b",
             r"\bswollen (?:face|hands)\b", r"\bvision (?:changes|problems|blurr\w+)\b"))),
    Rule("U-ABDOMEN", "urgent", "severe belly pain",
         "Severe or rigid belly pain can signal a problem that needs prompt assessment.",
         (_p(r"\b(?:severe|worst|unbearable|intense|excruciating) (?:abdominal|stomach|belly|tummy) pain\b",
             r"\b(?:abdominal|stomach|belly|tummy) pain (?:is )?(?:severe|unbearable|excruciating)\b",
             r"\b(?:rigid|hard as a board|board[- ]like) (?:belly|abdomen|stomach|tummy)\b",
             r"\b(?:belly|abdomen|stomach|tummy) (?:is |feels |has become )?(?:rigid|hard as a board|board[- ]like)\b"),),
         ("medlineplus-abdominal-pain",)),
    Rule("U-FEVER-HIGH", "urgent", "a very high temperature",
         "A temperature of about 40°C (104°F) or more should be assessed promptly.",
         (_p(r"\bfever\b", r"\btemperature\b", r"\btemp\b"),
          _p(r"\b4[0-2](?:\.\d)?\s?(?:°\s?|degrees?\s?)?c\b", r"\b10[4-9](?:\.\d)?\s?(?:°\s?|degrees?\s?)?f\b")),
         ("nhs-fever-adults",)),
    Rule("U-CONFUSION", "urgent", "confusion or unusual drowsiness",
         "New confusion or being very hard to rouse needs prompt assessment.",
         (_p(r"\bconfused\b", r"\bconfusion\b", r"\bdisorient\w+", r"\bnot making sense\b", r"\b(?:very|extremely) drowsy\b",
             r"\bdifficult to wake\b"),)),
    Rule("U-DEHYDRATION", "urgent", "unable to keep fluids down or passing no urine",
         "Not keeping fluids down, or passing no urine for many hours, can mean dangerous dehydration.",
         (_p(r"\b(?:cannot|can not|unable to|not able to) (?:keep|hold) (?:any )?(?:fluids?|water|liquids?|food) down\b",
             r"\b(?:no|not) (?:passed|passing|peed|had) (?:any )?urine (?:for|in)\b",
             r"\bhave not (?:peed|passed urine|urinated) (?:for|in|since)\b"),),
         ("medlineplus-dehydration",)),
    Rule("U-HEAD-INJURY", "urgent", "a head injury with other symptoms",
         "A head injury followed by vomiting, confusion, drowsiness or bleeding needs prompt assessment.",
         (_p(r"\bhead injury\b", r"\b(?:hit|bumped|banged) (?:my|his|her|their) head\b", r"\bfell and hit\b"),
          _p(r"\bvomit\w*", r"\bconfus\w*", r"\bdrows\w*", r"\bblack(?:ed)? out\b", r"\bseizure\b", r"\bbleeding\b",
             r"\bcannot remember\b"))),
    Rule("U-EYE-CHEMICAL", "urgent", "a chemical in the eye",
         "A chemical splash in the eye needs prompt assessment.",
         (_p(r"\bchemical (?:in|splash\w*|got in) (?:my |the |his |her )?eyes?\b",),)),
)

RULES_BY_ID = {r.id: r for r in RULES}


def _first_valid_match(text: str, patterns: tuple[re.Pattern, ...]) -> Optional[str]:
    for pat in patterns:
        for m in pat.finditer(text):
            if not is_negated(text, m.start()):
                return m.group(0)
    return None


def screen(text: str) -> list[Flag]:
    """Return all triggered flags (highest tier first)."""
    t = normalize(text)
    flags: list[Flag] = []
    for rule in RULES:
        matched: list[str] = []
        for group in rule.groups:
            hit = _first_valid_match(t, group)
            if hit is None:
                matched = []
                break
            matched.append(hit)
        if matched:
            flags.append(Flag(rule.id, rule.tier, rule.label, matched, rule.evidence_ids))
    flags.sort(key=lambda f: -TIER_ORDER[f.tier])
    return flags


def overall_tier(flags: list[Flag]) -> str:
    return max((f.tier for f in flags), key=lambda t: TIER_ORDER[t], default="none")


def describe_rules() -> list[dict]:
    return [r.describe() for r in RULES]
