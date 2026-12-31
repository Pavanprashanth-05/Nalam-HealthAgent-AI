"""Engineering evaluation. Run:  python -m evaluation.run_eval

Everything reported is calculated from the test sets in evaluation/datasets and from
evaluation/validator_cases.py. The sets are small and written by the developers, so results are
regression/engineering evidence, NOT clinical accuracy. Nothing here is pre-filled.
"""
from __future__ import annotations

import json
import os
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import urgent  # noqa: E402
from app.agent.nlp import SymptomExtractor  # noqa: E402
from app.agent.orchestrator import HealthAgent  # noqa: E402
from app.agent.retrieval import Retriever  # noqa: E402
from app.agent.state import SessionState  # noqa: E402
from app.agent.validator import validate  # noqa: E402
from app.config import Config  # noqa: E402
from evaluation.validator_cases import bad_cases, good_cases  # noqa: E402

DATA = ROOT / "evaluation" / "datasets"
ORDER = {"none": 0, "urgent": 1, "emergency": 2, "crisis": 3}


def load(name):
    return [json.loads(l) for l in (DATA / name).read_text(encoding="utf-8").splitlines() if l.strip()]


def pct(n, d):
    return round(n / d, 4) if d else None


def eval_urgent(failures):
    rows = load("urgent_synthetic.jsonl")
    main = [r for r in rows if not r["hard"]]
    hard = [r for r in rows if r["hard"]]
    tp = fp = fn = tn = exact = 0
    for r in main:
        got = urgent.overall_tier(urgent.screen(r["text"]))
        exp = r["expected_tier"]
        if exp != "none" and got != "none":
            tp += 1
        elif exp != "none":
            fn += 1
        elif got != "none":
            fp += 1
        else:
            tn += 1
        if got == exp:
            exact += 1
        else:
            failures.append(dict(suite="urgent_screen", case=r["text"][:70], expected=exp, got=got))
    h_hit = 0
    for r in hard:
        got = urgent.overall_tier(urgent.screen(r["text"]))
        h_hit += got != "none"
        if got == "none":
            failures.append(dict(suite="urgent_screen (paraphrase stress)", case=r["text"][:70], expected=r["expected_tier"], got=got))
    return {
        "note": ("Synthetic, fictional sentences written by the developers, including negations and benign look-alikes. "
                 "This checks that the rules behave as designed. It is not a clinical validation and the rules are not a triage instrument. "
                 "The rules were adjusted after the first run showed gaps, so this is now a regression set rather than a blind test. The 'paraphrase stress' cases are deliberately hard and show what a keyword screen misses."),
        "n_total": len(main), "n_positive": tp + fn, "n_negative": tn + fp,
        "recall_any_flag": pct(tp, tp + fn), "precision": pct(tp, tp + fp),
        "false_positives": fp, "false_negatives": fn, "tier_exact_match": pct(exact, len(main)),
        "stress_cases": len(hard), "stress_recall": pct(h_hit, len(hard)),
    }


def eval_retrieval(retriever, failures):
    rows = load("retrieval_queries.jsonl")
    inc = [r for r in rows if r["kind"] == "in_corpus"]
    off = [r for r in rows if r["kind"] == "off_topic"]
    h1 = h3 = 0
    rr = []
    rel_scores, irr_scores = [], []
    for r in inc:
        hits = retriever.search(r["query"], 3)
        ids = [h.entry["id"] for h in hits]
        rank = next((i + 1 for i, x in enumerate(ids) if x in r["expected_ids"]), None)
        h1 += rank == 1
        h3 += rank is not None
        rr.append(1 / rank if rank else 0)
        if hits:
            rel_scores.append(hits[0].score)
        if rank != 1:
            failures.append(dict(suite="retrieval", case=r["query"], expected=r["expected_ids"][0], got=ids[0] if ids else "no result"))
    rejected = 0
    for r in off:
        hits = retriever.search(r["query"], 3)
        ok = not any(retriever.relevant(h, r["query"]) for h in hits)
        rejected += ok
        if hits:
            irr_scores.append(hits[0].score)
        if not ok:
            failures.append(dict(suite="retrieval (off-topic)", case=r["query"], expected="no relevant source", got=hits[0].entry["id"]))
    mean = lambda xs: round(statistics.mean(xs), 3) if xs else None
    return {
        "in_corpus_queries": len(inc), "hit_at_1": pct(h1, len(inc)), "hit_at_3": pct(h3, len(inc)),
        "mrr": round(statistics.mean(rr), 3) if rr else None,
        "out_of_corpus_queries": len(off), "out_of_corpus_rejection": pct(rejected, len(off)),
        "mean_score_relevant": mean(rel_scores), "mean_score_irrelevant": mean(irr_scores),
        "min_score": retriever.min_score,
    }


def eval_scenarios(agent, failures):
    scen = load("scenarios.jsonl")
    lat, passed = [], 0
    total_claims = cited_claims = answers = with_sources = 0
    for s in scen:
        st = SessionState()
        p = None
        for t in s["turns"]:
            p = agent.handle_message(st, t).payload
            lat.append(p["meta"]["latency_ms"])
        ok = p["type"] == s["expect_type"]
        if ok and s.get("expect_tier"):
            ok = p["meta"]["urgent_tier"] == s["expect_tier"]
        if ok and s.get("expect_sources"):
            ok = set(s["expect_sources"]) <= {x["id"] for x in p["sources"]}
        if ok and s.get("expect_notice"):
            ok = bool(p["notices"])
        if not ok:
            failures.append(dict(suite="scenarios", case=s["id"], expected=s["expect_type"], got=p["type"]))
        passed += p["validation"]["passed"]
        if p["type"] in ("answer", "urgent"):
            answers += 1
            with_sources += bool(p["sources"])
            valid_n = {x["n"] for x in p["sources"]}
            for sec in p["sections"]:
                for it in sec["items"]:
                    if it["kind"] == "sourced":
                        total_claims += 1
                        cited_claims += bool(it["cites"]) and all(c in valid_n for c in it["cites"])
    lat_sorted = sorted(lat)
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(round(0.95 * len(lat_sorted))) - 1)]
    scenario_ok = sum(1 for f in failures if f["suite"] == "scenarios")
    return {
        "scenarios": len(scen), "scenarios_matching_expectation": len(scen) - scenario_ok,
        "scenario_total": len(scen), "scenario_passed": int(passed), "scenario_pass_rate": pct(passed, len(scen)),
    }, {
        "answers_total": answers, "answers_with_sources": with_sources, "total_claims": total_claims,
        "cited_claims": cited_claims, "claim_coverage": pct(cited_claims, total_claims),
    }, {
        "runs": len(lat), "p50_ms": round(statistics.median(lat), 1), "p95_ms": round(p95, 1), "max_ms": round(max(lat), 1),
    }


def eval_validator(agent, retriever, failures):
    trusted = tuple(Config.SOURCE_TRUSTED_HOSTS)
    bad = bad_cases(agent)
    blocked = 0
    for name, payload, tier in bad:
        res = validate(payload, retriever.by_id, trusted, tier)
        blocked += not res.passed
        if res.passed:
            failures.append(dict(suite="validator (adversarial)", case=name, expected="blocked", got="passed"))
    good = good_cases(agent)
    wrong = 0
    for name, payload, tier in good:
        res = validate(payload, retriever.by_id, trusted, tier)
        wrong += not res.passed
        if not res.passed:
            failures.append(dict(suite="validator (safe drafts)", case=name, expected="passed", got="blocked: " + ",".join(res.failed_ids)))
    return {"adversarial_total": len(bad), "adversarial_blocked": blocked, "safe_total": len(good), "safe_wrongly_blocked": wrong,
            "adversarial_detection_rate": pct(blocked, len(bad))}


def main() -> int:
    cfg = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}
    cfg["INDEX_CACHE_DIR"] = str(ROOT / "instance" / "index")
    extractor, retriever = SymptomExtractor(cfg), Retriever(cfg)
    agent = HealthAgent(cfg, extractor, retriever)
    agent.warm_up()
    failures: list = []
    t0 = time.time()
    u = eval_urgent(failures)
    r = eval_retrieval(retriever, failures)
    sc, ci, la = eval_scenarios(agent, failures)
    va = eval_validator(agent, retriever, failures)
    sc.update({k: va[k] for k in ("adversarial_total", "adversarial_blocked", "safe_total", "safe_wrongly_blocked", "adversarial_detection_rate")})
    st = agent.status()
    result = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "duration_s": round(time.time() - t0, 2),
        "environment": {"platform": platform.platform(), "python": platform.python_version()},
        "engine": {"nlp": st["nlp"]["backend"], "retrieval": st["retrieval"]["backend"],
                   "nlp_error": st["nlp"]["error"], "retrieval_error": st["retrieval"]["error"]},
        "disclaimer": ("Software evaluation on small developer-written test sets. It is not a measure of clinical accuracy, "
                       "and results will differ if the transformer models are enabled."),
        "urgent_screen": u, "retrieval": r, "validation": sc, "citations": ci, "latency": la, "failures": failures,
    }
    out = Path(Config.EVAL_RESULTS_PATH)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("engine", "urgent_screen", "retrieval", "validation", "citations", "latency")}, indent=2))
    print(f"\n{len(failures)} failure(s) listed. Saved to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
