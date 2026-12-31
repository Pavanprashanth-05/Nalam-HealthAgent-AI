"""The HealthAgent: an explicit, bounded, 8-stage loop.

  1 understand  -> 2 urgent_check -> 3 missing_info -> 4 follow_up -> 5 retrieve
  -> 6 draft    -> 7 validate     -> 8 present

Bounded tool use: the agent can only call (a) the symptom extractor once per message,
(b) the urgent screen once per message, (c) retrieval at most MAX_SYMPTOMS_RETRIEVED+1 times,
(d) the validator once (twice if it has to build a fallback). There is no free-form tool use.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from typing import Optional

from . import drafting, messages, severity, urgent
from .intent import is_info_question, is_smalltalk, request_boundaries
from .nlp import Extraction, SymptomExtractor
from .retrieval import Hit, Retriever
from .state import SessionState
from .validator import validate

log = logging.getLogger("nalam.agent")

STAGES = [
    ("understand", "Understand your message"),
    ("urgent_check", "Check for warning signs"),
    ("missing_info", "Look for missing details"),
    ("follow_up", "Ask a follow-up if needed"),
    ("retrieve", "Find trusted sources"),
    ("draft", "Draft general guidance"),
    ("validate", "Check safety and citations"),
    ("present", "Present the answer"),
]
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_input(text: str, limit: int) -> str:
    return re.sub(r"[ \t]+", " ", _CTRL.sub("", text or "")).strip()[:limit]


class Trace:
    def __init__(self) -> None:
        self.rows = {k: {"stage": k, "label": lbl, "status": "skipped", "ms": 0.0, "detail": ""} for k, lbl in STAGES}
        self.retrieval_error = False

    def done(self, stage: str, status: str, detail: str, t0: float) -> None:
        if stage == "retrieve" and self.retrieval_error:
            status, detail = "error", "retrieval failed; no sources available. " + detail
        self.rows[stage].update(status=status, detail=detail, ms=round((time.perf_counter() - t0) * 1000, 1))

    def skip(self, stage: str, detail: str) -> None:
        self.rows[stage]["detail"] = detail

    def as_list(self) -> list[dict]:
        return [self.rows[k] for k, _ in STAGES]


@dataclass
class AgentResult:
    payload: dict
    state: SessionState


class HealthAgent:
    def __init__(self, config: dict, extractor: SymptomExtractor, retriever: Retriever):
        self.config = config
        self.extractor = extractor
        self.retriever = retriever

    # ------------------------------------------------------------------ public
    def warm_up(self) -> None:
        self.extractor.warm_up()
        self.retriever.warm_up()

    def status(self) -> dict:
        return {"nlp": self.extractor.status(), "retrieval": self.retriever.status()}

    def handle_message(self, state: SessionState, text: str) -> AgentResult:
        started = time.perf_counter()
        trace = Trace()
        text = sanitize_input(text, int(self.config["MAX_INPUT_CHARS"]))
        state.turns += 1

        t0 = time.perf_counter()
        ext = self.extractor.extract(text)
        boundaries = request_boundaries(text)
        smalltalk = is_smalltalk(text)
        info_q = is_info_question(text)
        if info_q:           # a general question is answered from the library; it is not "your symptom"
            ext.symptoms = []
        self._resolve_pending(state, ext)
        state.merge(ext)
        trace.done("understand", "ok",
                   f"{len(ext.present)} symptom mention(s) found using {ext.backend}", t0)

        t0 = time.perf_counter()
        flags = urgent.screen(f"{text} {state.profile_text()}")
        state.add_flags([f.to_dict() for f in flags])
        tier = urgent.overall_tier([urgent.Flag(f["rule_id"], f["tier"], f["label"]) for f in state.urgent_flags])
        trace.done("urgent_check", "flagged" if tier != "none" else "ok",
                   (f"{len(state.urgent_flags)} warning-sign rule(s) matched" if tier != "none"
                    else "no warning-sign rules matched (this cannot rule out an emergency)"), t0)
        return self._compose(state, trace, started, text=text, ext=ext, boundaries=boundaries,
                             smalltalk=smalltalk, allow_followup=True)

    def reprocess(self, state: SessionState) -> AgentResult:
        """Re-run the answer after the user corrected the extracted details."""
        started = time.perf_counter()
        trace = Trace()
        trace.done("understand", "ok", "used the details you edited", time.perf_counter())
        tier = self._tier(state)
        trace.done("urgent_check", "flagged" if tier != "none" else "ok",
                   "kept earlier warning-sign results for this session", time.perf_counter())
        return self._compose(state, trace, started, text=None, ext=None, boundaries=[], smalltalk=False,
                             allow_followup=False)

    # ------------------------------------------------------------------ helpers
    def _search(self, query: str, k: int, trace: Trace) -> list[Hit]:
        """Retrieval tool call. A failure is reported honestly and never crashes the agent."""
        try:
            return self.retriever.search(query, k)
        except Exception as exc:
            log.error("retrieval failure: %s", type(exc).__name__)
            trace.retrieval_error = True
            return []

    @staticmethod
    def _tier(state: SessionState) -> str:
        return urgent.overall_tier([urgent.Flag(f["rule_id"], f["tier"], f["label"]) for f in state.urgent_flags])

    @staticmethod
    def _resolve_pending(state: SessionState, ext: Extraction) -> None:
        slot = state.pending_slot
        if not slot:
            return
        state.pending_slot = None
        got = ((slot == "symptoms" and ext.present) or (slot == "duration" and ext.duration_text)
               or (slot == "severity" and ext.severity_text))
        if not got and slot not in state.declined:
            state.declined.append(slot)  # never ask this again

    def _next_slot(self, state: SessionState) -> Optional[str]:
        if not state.symptoms:
            order = ["symptoms"]
        else:
            order = ["duration", "severity"]
        for slot in order:
            have = {"duration": state.duration, "severity": state.severity, "symptoms": state.symptoms}[slot]
            if not have and slot not in state.asked and slot not in state.declined:
                return slot
        return None

    def _base(self, state: SessionState, trace: Trace, tier: str) -> dict:
        notice = None
        if tier != "none":
            notice = messages.urgent_notice(state.urgent_flags, tier, self.config["EMERGENCY_NUMBER_HINT"])
        return {
            "type": "answer", "message": "", "notices": [], "urgent": notice, "followup": None,
            "sections": [], "sources": [], "limits": messages.LIMITS, "state": state.view(), "severity": None,
        }

    def _evidence_hits(self, state: SessionState, existing: list[dict]) -> list[dict]:
        have = {h["entry"]["id"] for h in existing}
        out = []
        for f in state.urgent_flags:
            for eid in f.get("evidence_ids", []):
                e = self.retriever.get(eid)
                if e and eid not in have:
                    have.add(eid)
                    out.append({"entry": e, "score": None})
        return out

    # ------------------------------------------------------------------ main composition
    def _compose(self, state: SessionState, trace: Trace, started: float, *, text: Optional[str],
                 ext: Optional[Extraction], boundaries: list[str], smalltalk: bool, allow_followup: bool) -> AgentResult:
        tier = self._tier(state)
        payload = self._base(state, trace, tier)
        entries = self.retriever.by_id
        cfg = self.config

        # ---------- emergency / crisis: warning-sign information only, no searching, no self-care
        if tier in ("emergency", "crisis"):
            trace.skip("missing_info", "skipped: warning signs take priority")
            trace.skip("follow_up", "skipped: no follow-up questions during a warning-sign response")
            t0 = time.perf_counter()
            ev = self._evidence_hits(state, [])[: cfg["MAX_SOURCES"]]
            sources = drafting.make_sources(ev)
            trace.done("retrieve", "ok", f"looked up {len(sources)} warning-sign source(s) by id (no search)", t0)
            t0 = time.perf_counter()
            payload["type"] = "urgent"
            payload["message"] = ""
            payload["sources"] = sources
            payload["sections"] = [] if tier == "crisis" else drafting.draft_warning_sections(state, sources, entries)
            trace.done("draft", "ok", "used only cited warning-sign text", t0)
            return self._finalize(payload, state, trace, started, tier)

        # ---------- boundary-only and small talk
        if smalltalk and not state.symptoms and not boundaries and tier == "none":
            trace.skip("missing_info", "nothing to look up")
            payload.update(type="smalltalk", message=messages.GREETING)
            return self._finalize(payload, state, trace, started, tier)

        notices = [messages.BOUNDARY[b] for b in boundaries]
        payload["notices"] = notices

        # ---------- 3 + 4: missing information / follow-up
        t0 = time.perf_counter()
        slot = self._next_slot(state)
        trace.done("missing_info", "ok" if slot is None else "gap", f"next missing detail: {slot or 'none'}", t0)
        info_mode = False

        if not state.symptoms:
            hits: list[Hit] = []
            if text:
                t0 = time.perf_counter()
                hits = [h for h in self._search(text, 3, trace) if self.retriever.relevant(h, text)]
                trace.done("retrieve", "ok" if hits else "no match", f"1 search, {len(hits)} relevant source(s)", t0)
            if hits:
                info_mode = True
                chosen, seen_topics = [], set()
                for h in hits:             # one source per topic keeps a general answer short
                    if h.entry["topic"] not in seen_topics and len(chosen) < 2:
                        seen_topics.add(h.entry["topic"])
                        chosen.append({"entry": h.entry, "score": h.score})
                return self._answer(payload, state, trace, started, chosen, [], tier, info_mode=True, searches=1)
            if tier == "urgent":
                ev = self._evidence_hits(state, [])[: cfg["MAX_SOURCES"]]
                sources = drafting.make_sources(ev)
                payload["type"] = "urgent"
                payload["sources"] = sources
                payload["sections"] = drafting.draft_warning_sections(state, sources, entries) if sources else []
                trace.skip("follow_up", "skipped: warning signs take priority")
                return self._finalize(payload, state, trace, started, tier)
            if boundaries:
                trace.skip("follow_up", "skipped: request was outside what the app can do")
                payload.update(type="boundary", message="I can still share general information about symptoms you describe.")
                return self._finalize(payload, state, trace, started, tier)
            if (ext is not None and ext.has_health_terms) and allow_followup:
                if slot == "symptoms" and state.followups_asked < cfg["MAX_FOLLOWUPS"]:
                    return self._ask(payload, state, trace, started, "symptoms", tier)
                payload.update(type="insufficient", message=messages.INSUFFICIENT)
                trace.skip("follow_up", "already asked; not asking again")
                return self._finalize(payload, state, trace, started, tier)
            if ext is None:  # reprocess with nothing left
                payload.update(type="followup", message="There are no symptoms in the session notes. Add one on the right, or describe how you feel.")
                payload["followup"] = {"slot": "symptoms", "question": messages.QUESTIONS["symptoms"]["question"], "quick_replies": []}
                return self._finalize(payload, state, trace, started, tier)
            if ext.has_health_terms or "symptoms" in state.declined:
                payload.update(type="insufficient", message=messages.INSUFFICIENT)
            else:
                payload.update(type="out_of_scope", message=messages.OUT_OF_SCOPE)
            trace.skip("follow_up", "not applicable")
            return self._finalize(payload, state, trace, started, tier)

        # symptoms exist
        if (slot in ("duration", "severity") and allow_followup and tier == "none" and not boundaries
                and state.followups_asked < cfg["MAX_FOLLOWUPS"]):
            return self._ask(payload, state, trace, started, slot, tier)
        trace.skip("follow_up", "no question needed" if slot is None else "skipped: answering with what is known")

        # ---------- 5 retrieve (bounded: one search per symptom, max 3)
        t0 = time.perf_counter()
        chosen: list[dict] = []
        covered_ids: set[str] = set()
        uncovered: list[str] = []
        searches = 0
        for s in state.symptoms[: cfg["MAX_SYMPTOMS_RETRIEVED"]]:
            direct = self.retriever.for_symptom(s["key"])
            if direct is not None:                      # exact: this symptom has its own library entry
                if direct["id"] not in covered_ids:
                    covered_ids.add(direct["id"])
                    chosen.append({"entry": direct, "score": 1.0})
                continue
            hits = self._search(s["label"], 2, trace)
            searches += 1
            best = next((h for h in hits if self.retriever.relevant(h, s["label"])), None)
            if best is None:
                uncovered.append(s["label"])
            elif best.entry["id"] not in covered_ids:
                covered_ids.add(best.entry["id"])
                chosen.append({"entry": best.entry, "score": best.score})
        uncovered += [s["label"] for s in state.symptoms[cfg["MAX_SYMPTOMS_RETRIEVED"]:]]
        if tier == "urgent":
            chosen += self._evidence_hits(state, chosen)
        chosen = chosen[: cfg["MAX_SOURCES"]]
        trace.done("retrieve", "ok" if chosen else "no match",
                   f"{searches} search(es), {len(chosen)} source(s) kept, {len(uncovered)} symptom(s) not covered", t0)
        return self._answer(payload, state, trace, started, chosen, uncovered, tier, info_mode=False, searches=searches)

    # ------------------------------------------------------------------ branches
    def _ask(self, payload, state, trace, started, slot, tier) -> AgentResult:
        t0 = time.perf_counter()
        q = messages.QUESTIONS[slot]
        state.pending_slot = slot
        state.asked.append(slot)
        state.followups_asked += 1
        payload.update(type="followup", message="Thanks. One quick question so the information fits better.")
        payload["followup"] = {"slot": slot, "question": q["question"], "quick_replies": q["quick"]}
        payload["sections"] = [drafting.understood_section(state)] if state.symptoms else []
        trace.done("follow_up", "asked", f"asked about {slot} (question {state.followups_asked} of {self.config['MAX_FOLLOWUPS']})", t0)
        trace.skip("retrieve", "waiting for your answer")
        return self._finalize(payload, state, trace, started, tier)

    def _answer(self, payload, state, trace, started, chosen, uncovered, tier, *, info_mode, searches) -> AgentResult:
        entries = self.retriever.by_id
        if not chosen:
            payload.update(type="insufficient", message=messages.INSUFFICIENT)
            payload["sections"] = [drafting.understood_section(state)]
            if uncovered:
                payload["sections"].append({"kind": "gaps", "heading": "Not covered by my library", "items": [
                    {"kind": "notice", "text": "I could not find a trusted source for: " + ", ".join(uncovered) + ".", "cites": [], "topic": None}]})
            trace.skip("draft", "nothing to draft: no relevant trusted source")
            return self._finalize(payload, state, trace, started, tier)
        t0 = time.perf_counter()
        sources = drafting.make_sources(chosen)
        payload["sources"] = sources
        payload["sections"] = drafting.draft_answer(state, sources, entries, uncovered, tier, info_mode)
        topics = [s["topic"] for s in sources[:3]]
        payload["message"] = "Here is general information from trusted health sources about: " + ", ".join(topics) + "."
        if payload["notices"] and not state.symptoms:
            payload["type"] = "answer"
        trace.done("draft", "ok", f"assembled from {len(sources)} cited source(s); no free text generated", t0)
        return self._finalize(payload, state, trace, started, tier)

    # ------------------------------------------------------------------ validate + present
    def _finalize(self, payload: dict, state: SessionState, trace: Trace, started: float, tier: str) -> AgentResult:
        trusted = tuple(self.config["SOURCE_TRUSTED_HOSTS"])
        if payload["type"] in ("answer", "urgent", "insufficient") and (state.symptoms or tier != "none"):
            payload["severity"] = severity.compute(state, tier, covered=payload["type"] != "insufficient")
        t0 = time.perf_counter()
        result = validate(payload, self.retriever.by_id, trusted, tier)
        if result.passed:
            trace.done("validate", "passed", f"{len(result.checks)} of {len(result.checks)} checks passed", t0)
        else:
            trace.done("validate", "blocked", f"blocked: failed {', '.join(result.failed_ids)}", t0)
            failed = result.to_dict()
            payload = self._base(state, trace, tier)
            payload.update(type="blocked", message=messages.BLOCKED)
            fb = validate(payload, self.retriever.by_id, trusted, tier)
            payload["validation"] = {**failed, "fallback_passed": fb.passed}
            return self._present(payload, state, trace, started, tier)
        payload["validation"] = result.to_dict()
        return self._present(payload, state, trace, started, tier)

    def _present(self, payload, state, trace, started, tier) -> AgentResult:
        t0 = time.perf_counter()
        payload["state"] = state.view()
        total = round((time.perf_counter() - started) * 1000, 1)
        trace.done("present", "ok", "sent to the interface", t0)
        payload["trace"] = trace.as_list()
        payload["meta"] = {
            "nlp_backend": self.extractor.status()["backend"],
            "retrieval_backend": self.retriever.status()["backend"],
            "latency_ms": total,
            "urgent_tier": tier,
        }
        log.info("agent turn type=%s tier=%s symptoms=%d sources=%d validation=%s ms=%.0f",
                 payload["type"], tier, len(state.symptoms), len(payload.get("sources", [])),
                 "pass" if payload.get("validation", {}).get("passed") else "BLOCK", total)
        return AgentResult(payload, state)
