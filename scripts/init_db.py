"""Create .env (with a fresh random SECRET_KEY) if missing, then create the database tables.

    python scripts/init_db.py
"""
import secrets
import shutil

import _bootstrap  # noqa: F401
from _bootstrap import ROOT

env, example = ROOT / ".env", ROOT / ".env.example"
if not env.exists():
    text = example.read_text(encoding="utf-8").replace("SECRET_KEY=change-me", f"SECRET_KEY={secrets.token_hex(32)}")
    env.write_text(text, encoding="utf-8")
    print("Created .env with a new random SECRET_KEY.")
else:
    print(".env already exists (left unchanged).")

(ROOT / "instance").mkdir(exist_ok=True)
from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402

app = create_app()
with app.app_context():
    db.create_all()
    print("Database ready:", app.config["SQLALCHEMY_DATABASE_URI"])
