"""Import users from the old Smart Health Checker database (plaintext passwords) into the new schema,
storing salted hashes. Existing emails are skipped. Old history/prediction data is NOT imported.

    python scripts/migrate_legacy_users.py path\\to\\old\\instance\\users.db
"""
import sqlite3
import sys

import _bootstrap  # noqa: F401


def migrate(old_db: str, app=None) -> tuple[int, int]:
    from app import create_app
    from app.extensions import db
    from app.models import User

    app = app or create_app()
    con = sqlite3.connect(old_db)
    rows = con.execute("SELECT email, password FROM user").fetchall()
    con.close()
    added = skipped = 0
    with app.app_context():
        for email, pw in rows:
            email = (email or "").strip().lower()
            if not email or not pw or User.query.filter_by(email=email).first():
                skipped += 1
                continue
            u = User(email=email)
            u.set_password(pw)  # hashes the legacy plaintext value
            db.session.add(u)
            added += 1
        db.session.commit()
    return added, skipped


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    a, s = migrate(sys.argv[1])
    print(f"Imported {a} user(s), skipped {s}. Ask users to change their passwords: the old ones were stored in plain text.")
