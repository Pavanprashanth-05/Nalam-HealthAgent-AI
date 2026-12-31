"""Database models.

Reused from the Smart Health Checker: the `User` table (email + password), now with a
salted password hash instead of plaintext. New tables hold agent sessions.

Privacy design:
  * `AgentSession.state_json` keeps STRUCTURED state only (symptom labels, stated duration, ...).
    It never contains the raw text a user typed.
  * `ChatMessage` rows (raw text + answers) are written ONLY when the user opted in to
    "Save my conversation history".
"""
import json
import uuid
from datetime import datetime, timedelta, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    consent_at = db.Column(db.DateTime, nullable=True)
    save_history = db.Column(db.Boolean, default=False, nullable=False)

    sessions = db.relationship(
        "AgentSession", backref="user", cascade="all, delete-orphan", lazy="dynamic"
    )

    def set_password(self, raw: str) -> None:
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw: str) -> bool:
        return check_password_hash(self.password_hash, raw)


class AgentSession(db.Model):
    __tablename__ = "agent_session"
    id = db.Column(db.String(32), primary_key=True, default=lambda: uuid.uuid4().hex)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    title = db.Column(db.String(120), default="New session", nullable=False)
    saved = db.Column(db.Boolean, default=False, nullable=False)
    state_json = db.Column(db.Text, default="{}", nullable=False)

    messages = db.relationship(
        "ChatMessage", backref="session", cascade="all, delete-orphan", order_by="ChatMessage.id"
    )

    @property
    def state(self) -> dict:
        try:
            return json.loads(self.state_json or "{}")
        except json.JSONDecodeError:
            return {}

    @state.setter
    def state(self, value: dict) -> None:
        self.state_json = json.dumps(value, ensure_ascii=False)


class ChatMessage(db.Model):
    __tablename__ = "chat_message"
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.String(32), db.ForeignKey("agent_session.id"), nullable=False, index=True)
    role = db.Column(db.String(10), nullable=False)  # "user" | "agent"
    text = db.Column(db.Text, nullable=True)
    payload_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


def purge_expired(now: datetime | None = None) -> int:
    """Delete sessions past their expiry. Returns the number removed."""
    now = now or utcnow()
    rows = AgentSession.query.filter(AgentSession.expires_at < now).all()
    for row in rows:
        db.session.delete(row)
    if rows:
        db.session.commit()
    return len(rows)


def expiry_for(saved: bool, config) -> datetime:
    if saved:
        return utcnow() + timedelta(days=config["SAVED_SESSION_RETENTION_DAYS"])
    return utcnow() + timedelta(hours=config["UNSAVED_SESSION_TTL_HOURS"])
