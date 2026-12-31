import json

import pytest

from app.extensions import db
from app.models import AgentSession, ChatMessage, User
from tests.conftest import register


def new_session(c):
    return c.post("/api/sessions").json["id"]


def test_pages_require_login(client):
    for u in ["/app", "/evaluation", "/about", "/privacy"]:
        assert client.get(u).status_code == 302
    assert client.post("/api/sessions").status_code in (302, 401)


def test_registration_hashes_password(client, app):
    register(client)
    with app.app_context():
        u = User.query.filter_by(email="a@example.com").first()
        assert u.password_hash != "longenough1" and u.password_hash.startswith(("scrypt:", "pbkdf2:")) and u.check_password("longenough1")
        assert u.consent_at is not None and u.save_history is False


def test_registration_validation(client):
    assert b"valid email" in client.post("/register", data={"email": "nope", "password": "longenough1", "consent": "1"}).data
    assert b"at least 8" in client.post("/register", data={"email": "a@b.co", "password": "short", "consent": "1"}).data
    assert b"confirm that you understand" in client.post("/register", data={"email": "a@b.co", "password": "longenough1"}).data


def test_login_logout(client):
    register(client)
    client.post("/logout")
    assert client.get("/app").status_code == 302
    r = client.post("/login", data={"email": "a@example.com", "password": "wrong"})
    assert b"not correct" in r.data
    r = client.post("/login", data={"email": "a@example.com", "password": "longenough1"}, follow_redirects=True)
    assert r.status_code == 200 and b"Nalo" in r.data


def test_message_roundtrip_and_validation(client):
    register(client)
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/messages", json={"text": "headache for 3 days, mild"})
    assert r.status_code == 200 and r.json["type"] == "answer" and r.json["validation"]["passed"]
    assert client.post(f"/api/sessions/{sid}/messages", json={"text": "   "}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/messages", json={"text": "x" * 5000}).status_code == 400
    assert client.post(f"/api/sessions/{sid}/messages", json={"nope": 1}).status_code == 400


def test_users_cannot_see_each_others_sessions(app):
    a, b = app.test_client(), app.test_client()
    register(a, "a@example.com"); register(b, "b@example.com")
    sid = new_session(a)
    a.post(f"/api/sessions/{sid}/messages", json={"text": "headache for 3 days, mild"})
    assert b.get(f"/api/sessions/{sid}").status_code == 404
    assert b.post(f"/api/sessions/{sid}/messages", json={"text": "hi"}).status_code == 404
    assert b.patch(f"/api/sessions/{sid}/state", json={"severity": "mild"}).status_code == 404
    assert b.delete(f"/api/sessions/{sid}").status_code == 404
    assert b.get("/api/sessions").json == []


def test_history_off_stores_no_raw_text(client, app):
    register(client)
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/messages", json={"text": "unique-phrase-QWERTY headache for 3 days, mild"})
    with app.app_context():
        assert ChatMessage.query.count() == 0
        s = db.session.get(AgentSession, sid)
        assert "QWERTY" not in s.state_json and s.saved is False
    assert client.get("/api/sessions").json == []


def test_history_on_saves_and_clear_deletes(client, app):
    register(client)
    assert client.post("/api/settings", json={"save_history": True}).json["save_history"] is True
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/messages", json={"text": "headache for 3 days, mild"})
    listing = client.get("/api/sessions").json
    assert len(listing) == 1 and "headache" in listing[0]["title"]
    d = client.get(f"/api/sessions/{sid}").json
    assert [m["role"] for m in d["messages"]] == ["user", "agent"]
    assert client.delete("/api/history").json["deleted_sessions"] == 1
    with app.app_context():
        assert ChatMessage.query.count() == 0 and AgentSession.query.count() == 0


def test_expired_sessions_are_purged(client, app):
    from datetime import timedelta
    from app.models import purge_expired, utcnow
    register(client); sid = new_session(client)
    with app.app_context():
        s = db.session.get(AgentSession, sid); s.expires_at = utcnow() - timedelta(hours=1); db.session.commit()
        assert purge_expired() == 1 and db.session.get(AgentSession, sid) is None


def test_state_correction_endpoint(client):
    register(client); sid = new_session(client)
    client.post(f"/api/sessions/{sid}/messages", json={"text": "headache and nausea for 3 days, mild"})
    r = client.patch(f"/api/sessions/{sid}/state", json={"remove_symptoms": ["nausea"], "duration": "1 week"})
    assert r.status_code == 200 and [s["key"] for s in r.json["state"]["symptoms"]] == ["headache"] and r.json["state"]["duration"]["origin"] == "edited"


def test_account_deletion_removes_everything(client, app):
    register(client); client.post("/api/settings", json={"save_history": True})
    sid = new_session(client); client.post(f"/api/sessions/{sid}/messages", json={"text": "headache, mild, 3 days"})
    assert client.post("/api/account/delete", json={"password": "bad"}).status_code == 403
    assert client.post("/api/account/delete", json={"password": "longenough1"}).status_code == 200
    with app.app_context():
        assert User.query.count() == 0 and AgentSession.query.count() == 0 and ChatMessage.query.count() == 0


def test_csrf_enforced_when_enabled(app):
    app.config["ENFORCE_CSRF_IN_TESTS"] = True
    c = app.test_client()
    assert c.post("/register", data={"email": "a@b.co", "password": "longenough1", "consent": "1"}).status_code == 400
    page = c.get("/register").data.decode()
    token = page.split('name="csrf_token" value="')[1].split('"')[0]
    r = c.post("/register", data={"email": "a@b.co", "password": "longenough1", "consent": "1", "csrf_token": token})
    assert r.status_code == 302


def test_security_headers(client):
    r = client.get("/login")
    assert "default-src 'self'" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"
    assert "unsafe-inline" not in r.headers["Content-Security-Policy"]


def test_no_inline_scripts_or_styles_in_pages(client):
    register(client)
    for u in ["/app", "/about", "/privacy", "/evaluation", "/login"]:
        html = client.get(u, follow_redirects=True).data.decode()
        assert "<script>" not in html and ' style="' not in html, u


def test_rate_limit(app):
    app.config["MESSAGES_PER_MINUTE"] = 3
    c = app.test_client(); register(c); sid = new_session(c)
    codes = [c.post(f"/api/sessions/{sid}/messages", json={"text": "hello"}).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3] == 429


def test_agent_exception_does_not_leak(client, agent, monkeypatch):
    register(client); sid = new_session(client)
    monkeypatch.setattr(agent, "handle_message", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("secret internal detail")))
    r = client.post(f"/api/sessions/{sid}/messages", json={"text": "headache"})
    assert r.status_code == 500 and "secret internal detail" not in r.get_data(as_text=True)


def test_evaluation_empty_state_and_results(client, app, tmp_path):
    register(client)
    app.config["EVAL_RESULTS_PATH"] = str(tmp_path / "none.json")
    assert client.get("/api/evaluation").json == {"available": False}
    p = tmp_path / "r.json"; p.write_text(json.dumps({"x": 1})); app.config["EVAL_RESULTS_PATH"] = str(p)
    assert client.get("/api/evaluation").json["available"] is True


def test_about_page_lists_rules_and_status(client):
    register(client)
    html = client.get("/about").data.decode()
    assert "E-CHEST" in html and "rules only" in html and "unverified" in html
