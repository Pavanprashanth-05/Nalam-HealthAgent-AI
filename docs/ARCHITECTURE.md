# Architecture

## Browser → Flask → agent

```
Browser (vanilla JS, no build step, no third-party requests)
   │  JSON + CSRF header
Flask  app/routes.py, app/auth.py        users, sessions, history, evaluation page
   │
HealthAgent  app/agent/orchestrator.py   explicit 8-stage loop, per-request Trace
   ├─ nlp.py        SymptomExtractor     [DL] transformer NER (optional) + rules, negation, duration, severity
   ├─ urgent.py     screen()             rules only; runs before everything; persisted per session
   ├─ intent.py                          small talk, info questions, diagnosis/medication requests
   ├─ retrieval.py  Retriever            [DL] sentence-transformers + FAISS  |  TF-IDF fallback  + relevance guard
   ├─ drafting.py                        assembles answer from retrieved sentences (no free generation)
   ├─ validator.py  validate()           12 checks, independent of drafting; blocks on any failure
   └─ state.py      SessionState         structured facts only (never raw text)
```

## The agent loop (and its bounds)

| # | Stage | Bound / rule |
|---|---|---|
| 1 | understand | one extractor call per message; user-stated facts only |
| 2 | urgent_check | one rule pass; flags are stored in the session and cannot be dismissed |
| 3 | missing_info | slots: symptoms → duration → severity |
| 4 | follow_up | ≤ `MAX_FOLLOWUPS` (2) in total; a slot is never asked twice; skipped for warning-sign, boundary and info questions |
| 5 | retrieve | ≤ 3 searches (one per symptom) + lookups by id for warning-sign sources; ≤ 4 sources; failures are caught |
| 6 | draft | sentences copied from the cited entry; fixed wording from `messages.py` |
| 7 | validate | failure ⇒ replaced by a safe fallback (urgent notice is kept) |
| 8 | present | payload includes trace, validation result and engine status |

There is no tool use beyond these calls, no loops that run until "done", and no network access during a request.

## Where deep learning is used (and where it deliberately is not)

* **Used:** NER span tagging (`d4data/biomedical-ner-all`), dense embeddings (`all-MiniLM-L6-v2`) for semantic retrieval.
* **Not used:** urgency decisions, validation, answer wording, diagnosis. Those are deterministic so they can be inspected and tested.
* Keyword matching and regexes are **not** labelled deep learning anywhere in the UI. The header badge shows *Fallback mode* when the models are absent.

## Reuse from Smart Health Checker

| Legacy | Now |
|---|---|
| Flask + Flask-SQLAlchemy + Flask-Login, `User(email, password)` | Kept. Password → salted hash; added consent timestamp and history opt-in |
| `Symptom-severity.csv` vocabulary | Reused as extra symptom patterns in `lexicon.py` |
| Random Forest/Gradient-Boosting disease predictor with probabilities | **Removed** from the user flow (conflicts with the no-diagnosis rule). Kept for reference in `data/legacy/` |
| `symptom_Description.csv`, `symptom_precaution.csv` | Not used (unattributed text). Replaced by the attributed library |
| `hospitals.py` directory | **Not carried over**: a 600-line hand-compiled list that I could not verify, where stale data could mislead in urgent situations. Kept in `data/legacy/`; can return as a clearly-labelled optional page once verified |
| Hard-coded `SECRET_KEY`, plaintext passwords | Fixed |
| Vercel config | Dropped (SQLite and in-memory limits do not suit serverless) |
| `users.db`, `*.joblib` | Not shipped (contain credentials / disease classifier) |

## Data stored

`user` (email, hash, consent_at, save_history) · `agent_session` (id, user, timestamps, expiry, title, structured state JSON, saved) · `chat_message` (only when history is on).
