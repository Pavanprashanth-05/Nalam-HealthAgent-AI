import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def test_legacy_user_migration_hashes_plaintext(tmp_path, app):
    from migrate_legacy_users import migrate
    from app.models import User

    old = tmp_path / "users.db"
    con = sqlite3.connect(old)
    con.execute("CREATE TABLE user (id INTEGER PRIMARY KEY, email TEXT, password TEXT)")
    con.executemany("INSERT INTO user (email, password) VALUES (?, ?)", [("Old@Example.com", "plainpass1"), ("", "x"), ("old@example.com", "dup")])
    con.commit(); con.close()
    added, skipped = migrate(str(old), app)
    assert (added, skipped) == (1, 2)
    with app.app_context():
        u = User.query.filter_by(email="old@example.com").first()
        assert u.password_hash != "plainpass1" and u.check_password("plainpass1")
