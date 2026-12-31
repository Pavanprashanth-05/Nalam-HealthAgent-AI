# What the original project was, and what changed

## Inspected files (smart_health_checker_v2.zip)
`app.py` (Flask routes: `/`, `/login_submit`, `/register`, `/logout`, `/index`, `/api/symptoms`, `/predict`), `train_model.py` (RandomForest + GradientBoosting voting ensemble on `data/dataset.csv`, 107 rows), `trained_model.joblib`, `metadata.joblib`, `hospitals.py` (≈620 lines of state → specialty → hospital names), `data/` CSVs (symptom severity, descriptions, precautions), `templates/` (`index`, `login`, `result`), `static/style.css`, `instance/users.db`, `vercel.json`, `requirements.txt` (flask, flask-sqlalchemy, flask-login, pandas, numpy, scikit-learn).

## Problems found
| Finding | Why it matters |
|---|---|
| Disease name + confidence % shown to users | Presents predictions as diagnosis: violates the new rules |
| Passwords stored and compared in plain text | Credential exposure |
| `SECRET_KEY` hard-coded in source | Session forgery risk |
| No CSRF protection, no history/privacy controls | Data protection |
| Hospital lists: unverified, hand-compiled | Could mislead in urgent situations |
| Training data: 107 rows, one-hot symptoms | Not clinically meaningful; no evaluation |

## Decisions
Kept: Flask/SQLAlchemy/Login stack, user table concept, symptom vocabulary (now feeds the extractor).
Replaced: predictor → retrieval-backed general-information agent. UI → new Nalam design.
Removed from the product (kept under `data/legacy/` for reference): classifier, hospital directory, unattributed description/precaution text.
Not shipped: `users.db`, `*.joblib`. Use `scripts/migrate_legacy_users.py` to bring users across with hashed passwords.
