# Nalam · HealthAgent AI

**A deep-learning-assisted agent that gives general health information with sources, built from the earlier *Smart Health Checker*.**

Nalam (நலம், Tamil for "wellbeing") is the website brand. **HealthAgent AI** is the project name.

> **Important.** This is a student prototype. It gives **general health information only**. It does **not** diagnose, confirm or rule out any condition, recommend medicines or doses, or replace a doctor, nurse or pharmacist. In an emergency, call your local emergency number (for example 112 in India).

---

## What it does

0. **Landing page:** black screen with a moving green ECG line and a glass sign-in box.
1. **Robot consultation:** a mini robot (Nalo) asks one question at a time (name, age, sex, conditions, then your problem). Your name stays in the browser. You describe symptoms in plain language.
2. **Understand**: a Hugging Face transformer NER model (when available) plus rules extract symptoms, duration, strength and context. Nothing missing is invented, and you can correct it in the side panel.
3. **Check warning signs first**: transparent, testable rules (listed on the *How it works* page) show an emergency/urgent notice immediately. No model can override them.
4. **Ask** at most 2 follow-up questions, one at a time, never the same one twice.
5. **Retrieve** from a small, attributed library (MedlinePlus, NHS) using sentence-transformer embeddings and FAISS (or TF-IDF fallback).
6. **Draft** only from retrieved sentences, each with a citation. There is no free-text generation, which removes the main source of invented medical claims.
7. **Validate**: a separate layer blocks diagnostic claims, prescriptions, named medicines, unsupported certainty, false reassurance, invented or mismatched citations, and any sentence not found in the cited source.
8. **Present** a printable **Health Information Note** laid out like a prescription sheet (patient box, reported problem, cited information, sources). It deliberately contains **no medicines or doses** and says it is not a prescription.

## Honest status of the deep-learning parts

| Component | Model (default) | Role | Status in a fresh install |
|---|---|---|---|
| Symptom understanding | `d4data/biomedical-ner-all` (DistilBERT-based biomedical NER) | Tags symptom / duration / severity spans | Loads if you install `requirements-ml.txt` and have internet once. Otherwise **rules only** is used, and the app says so in the header badge. |
| Retrieval | `sentence-transformers/all-MiniLM-L6-v2` + FAISS | Semantic search over the library | Same. Otherwise **TF-IDF** is used. |

The models are **not medically validated**. They never decide urgency, never diagnose, and never write the answer. See `docs/MODEL_CARD.md`.

## The simple note (v2.1)

The printed/saved note was reworked so people can read it in seconds:

- **Severity score (1-10)** with a label (Mild, Moderate, Severe, Emergency), a colour bar and a one-line "what to do". It is a plain
  points system built only from what the person said (how strong, how long, number of symptoms, fever, higher-risk person) and is
  explained in a short "Why" line. Warning-sign matches override the points. See `app/agent/severity.py`. It is **not** a diagnosis.
- **In short** - one plain sentence per topic instead of long paragraphs.
- **Home care tips** - at most 6 short tips (rest, fluids, warm lemon-and-honey drink, salt-water gargle, steam ...). No medicines or doses.
- **See a doctor if** and **Get urgent medical help if** - short warning-sign lists. When the score is Severe or Emergency the box turns red.
- **Where this comes from** - one line per source with a link (organisation + page title).
- Prints on one A4 page.

Everything still comes from `data/knowledge/corpus.json`. New fields per entry: `short`, `home_tips`, `emergency_signs`, `see_doctor_if`
(one short sentence per item). The validator checks each of those sentences against the cited entry, exactly as before.
A new entry `nhs-common-cold` was added (it carries the honey-and-lemon and salt-water tips).

**Before real-world use** a qualified reviewer must compare the new `home_tips`, `emergency_signs` and `see_doctor_if` lines with
the linked pages and fill `last_checked_by_maintainer` (they are marked "project paraphrase, unverified" like the rest of the library).
`scripts/add_simple_fields.py` shows exactly what text was added.

Also fixed: "I have cold ..." is now recognised as a symptom, and common typos of "severe" (e.g. "seviere") are understood.

### Symptom coverage (v2.2)

Each recognised symptom is now mapped **directly** to the library entry written for it (`symptom_keys` in `corpus.json`), so the tips,
"see a doctor" and "urgent" lists always match the symptom the person gave. Previously a symptom such as "eye irritation" could be matched to
an unrelated page (sore throat) through a shared word, and symptoms such as ear pain had no entry at all.

- New entries: ear pain, red/irritated eye, toothache, knee pain, joint pain, muscle pain or strain, anxiety, low mood.
- 131 of the 227 symptom names the app recognises now have a direct entry (all 28 curated ones, plus clear synonyms from the legacy CSV).
  The rest still say plainly "no trusted source yet", and the severity card then asks the person to see a pharmacist or doctor instead of
  saying home care is enough. To cover another symptom, add `symptom_keys` to an entry (see `scripts/add_symptom_coverage.py`).
- "Itchy eyes" is no longer read as a skin rash. A stated "moderate" now scores at least 4 (Moderate).
- The heading is now "Get urgent medical help if". Tests: `tests/test_symptom_coverage.py`.
- The new entries are unverified paraphrases like the rest: a reviewer must compare them with the linked pages
  (the muscle-pain entry uses the NHS sprains-and-strains page, which fits injury-type muscle pain best).

## Folder layout

```
app/                 Flask app (auth, API, templates, static: CSS, JS, fonts, logo)
  agent/             nlp · urgent · retrieval · drafting · validator · orchestrator · state
data/knowledge/      corpus.json (attributed library) + SOURCES.md
data/legacy/         files kept from Smart Health Checker (reference only)
scripts/             init_db · download_models · verify_sources · ingest_sources · run_demo · migrate_legacy_users
evaluation/          datasets · run_eval.py · results/latest.json
tests/               177 tests
docs/                ARCHITECTURE · MODEL_CARD · DEMO_SCRIPT · EVALUATION_REPORT_TEMPLATE · LEGACY_MIGRATION · PROJECT_EXPLANATION
```

---

## Windows setup (PowerShell)

Requires **Python 3.10 – 3.12** (check with `py --version`).

```powershell
# 1. open the project folder
cd path\to\nalam-healthagent

# 2. create and activate a virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
#    If PowerShell blocks scripts:  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# 3. install the core dependencies (small, fully offline afterwards)
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. create .env (random SECRET_KEY) and the database
python scripts/init_db.py

# 5. run the tests
python -m pytest -q

# 6. start the app
python run.py
```

Open **http://127.0.0.1:5000**, choose *Create an account*, and start.
With only the core install the app runs in **fallback mode** (rules + TF-IDF). That is fully functional.

### Optional: enable the deep-learning models

```powershell
pip install -r requirements-ml.txt        # torch, transformers, sentence-transformers, faiss-cpu (large download)
python scripts/download_models.py         # downloads ~300 MB from Hugging Face once, then prints the status
python run.py
```

The header badge on the Assistant page changes to **Deep-learning models active** only if both models really loaded. After switching models, run the evaluation (below) and re-check the retrieval thresholds `RETRIEVAL_MIN_SCORE_DENSE` / `RETRIEVAL_STRONG_SCORE_DENSE` in `.env`. The defaults are **uncalibrated guesses**.

### Console demo (no browser, no login)

```powershell
python scripts/run_demo.py          # seven fictional scenarios
```

### Evaluation dashboard

```powershell
python -m evaluation.run_eval       # calculates results from the test sets, writes evaluation\results\latest.json
```

Then open **Evaluation** in the app. A result file from the build environment is included. It was made in fallback mode, so **re-run it on your machine**.

### Verify the knowledge library links (needs internet)

```powershell
python scripts/verify_sources.py    # HTTP-checks every URL
python scripts/ingest_sources.py nhs-sore-throat   # saves page text locally so a reviewer can compare it with the paraphrase
```

### Bring over users from the old Smart Health Checker (optional)

```powershell
python scripts/migrate_legacy_users.py ..\smart_health_checker_v2\instance\users.db
```
Old passwords were stored in plain text. They are hashed on import. Ask those users to change them.

---

## Privacy in one paragraph

Passwords are salted hashes. Conversations are **not stored unless the user turns on history** (Privacy & data page). A session keeps only structured notes (symptom labels, stated duration), removed after 24 h unless history is on (then 30 days). Logs contain step names and timings, never user text. Nothing the user types is sent to an external service. Models run locally; the only network use is the one-time model download. The UI loads no third-party assets (fonts are self-hosted).

## Troubleshooting

| Problem | Fix |
|---|---|
| `py` not found | Install Python from python.org and tick "Add to PATH", or use `python` instead of `py -3.12`. |
| Activate.ps1 "running scripts is disabled" | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |
| Header says **Fallback mode** | Expected without `requirements-ml.txt`. Hover the badge to see the exact reason. Run `python scripts/download_models.py` for details. |
| Model download fails / corporate proxy | Set `HTTPS_PROXY`, or download on another network and copy `%USERPROFILE%\.cache\huggingface`. You can also set `HF_HUB_OFFLINE=1` after caching. |
| `pip install faiss-cpu` fails | Skip it. Retrieval automatically uses NumPy (same results, slower on huge corpora). |
| `torch` install is huge | Use the CPU wheel: `pip install torch --index-url https://download.pytorch.org/whl/cpu` |
| Port 5000 busy | Set `PORT=5001` in `.env`. |
| "SECRET_KEY is not set" warning | Run `python scripts/init_db.py`. |
| Database locked / want a fresh start | Stop the app and delete `instance\nalam.db`, then `python scripts/init_db.py`. |
| Everything says "not covered" | Check that `data/knowledge/corpus.json` exists and `python scripts/build_index.py` prints a status. |

No API keys are required anywhere.

## Limitations (please read)

* The library is **small (20 pages)** and each entry is a **project-written paraphrase that has not been reviewed line-by-line against its page** (marked "unverified" in the UI). Links were not checked from the build environment. Run `verify_sources.py`.
* The warning-sign screen is a keyword/regex layer. It **misses paraphrases** (see the stress cases on the Evaluation page), over-flags on purpose, and is **not a validated triage tool**.
* Evaluation sets are small, written by the developers, and the rules were adjusted after seeing them. They show engineering behaviour, **not clinical accuracy**.
* English only. Not designed for children's dosing, pregnancy care, mental-health treatment, or chronic-disease management.
* Single-process prototype: in-memory rate limiting, SQLite, Flask dev server. Not hardened for public deployment.
* The transformer models were **not run in the build environment** (no access to Hugging Face). Their code paths are unit-tested with stand-ins, and the first real run on your machine is the true test.

## Licences / attribution

Fonts: Bricolage Grotesque and Figtree (SIL OFL 1.1, files in `app/static/fonts`). Library content: short paraphrases linking to MedlinePlus (US NLM) and the NHS website. Check each site's reuse terms. Models: check the licence on each Hugging Face model page before deploying (`all-MiniLM-L6-v2` is listed as Apache-2.0; confirm `d4data/biomedical-ner-all` yourself, since it could not be opened from the build environment).
