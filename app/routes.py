"""Pages and JSON API."""
from __future__ import annotations

import json
import logging
import os

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, logout_user

from .agent import messages, urgent
from .agent.state import SessionState
from .extensions import db
from .models import AgentSession, ChatMessage, User, expiry_for, purge_expired, utcnow
from .security import rate_limited

bp = Blueprint("main", __name__)
log = logging.getLogger("nalam.api")


def _agent():
    return current_app.extensions["agent"]


def _own_session(sid: str) -> AgentSession:
    s = db.session.get(AgentSession, sid)
    if s is None or s.user_id != current_user.id:
        abort(404, description="Session not found.")
    return s


def _persist(sess: AgentSession, state: SessionState, user_text: str | None, payload: dict) -> None:
    sess.state = state.to_dict()
    cfg = current_app.config
    if current_user.save_history:
        sess.saved = True
        sess.title = state.title()
        sess.expires_at = expiry_for(True, cfg)
        if user_text:
            db.session.add(ChatMessage(session_id=sess.id, role="user", text=user_text))
        db.session.add(ChatMessage(session_id=sess.id, role="agent", payload_json=json.dumps(payload, ensure_ascii=False)))
    else:
        sess.expires_at = expiry_for(False, cfg)
    sess.updated_at = utcnow()
    db.session.commit()


# ------------------------------------------------------------------ pages
@bp.route("/")
def home():
    return redirect(url_for("main.assistant" if current_user.is_authenticated else "auth.login"))


@bp.route("/app")
@login_required
def assistant():
    return render_template("app.html", page="assistant", save_history=current_user.save_history,
                           max_chars=current_app.config["MAX_INPUT_CHARS"])


@bp.route("/evaluation")
@login_required
def evaluation_page():
    return render_template("evaluation.html", page="evaluation")


@bp.route("/about")
@login_required
def about():
    return render_template("about.html", page="about", rules=urgent.describe_rules(),
                           status=_agent().status(), cfg=current_app.config)


@bp.route("/privacy")
@login_required
def privacy():
    n = current_user.sessions.filter_by(saved=True).count()
    return render_template("privacy.html", page="privacy", saved_count=n, cfg=current_app.config)


# ------------------------------------------------------------------ API
@bp.route("/api/status")
@login_required
def api_status():
    return jsonify(_agent().status())


@bp.route("/api/sessions", methods=["POST"])
@login_required
def api_new_session():
    purge_expired()
    s = AgentSession(user_id=current_user.id, expires_at=expiry_for(current_user.save_history, current_app.config),
                     saved=False)
    s.state = SessionState().to_dict()
    db.session.add(s)
    db.session.commit()
    return jsonify({"id": s.id, "save_history": current_user.save_history})


@bp.route("/api/sessions", methods=["GET"])
@login_required
def api_list_sessions():
    rows = (current_user.sessions.filter_by(saved=True).order_by(AgentSession.updated_at.desc()).limit(50).all())
    return jsonify([{"id": r.id, "title": r.title, "updated_at": r.updated_at.isoformat() + "Z"} for r in rows])


@bp.route("/api/sessions/<sid>", methods=["GET"])
@login_required
def api_get_session(sid):
    s = _own_session(sid)
    msgs = []
    for m in s.messages:
        msgs.append({"role": m.role, "text": m.text, "payload": json.loads(m.payload_json) if m.payload_json else None})
    return jsonify({"id": s.id, "state": SessionState.from_dict(s.state).view(), "messages": msgs})


@bp.route("/api/sessions/<sid>", methods=["DELETE"])
@login_required
def api_delete_session(sid):
    s = _own_session(sid)
    db.session.delete(s)
    db.session.commit()
    return jsonify({"deleted": True})


@bp.route("/api/sessions/<sid>/messages", methods=["POST"])
@login_required
@rate_limited(lambda: str(current_user.id), "MESSAGES_PER_MINUTE", 60)
def api_message(sid):
    s = _own_session(sid)
    data = request.get_json(silent=True) or {}
    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Type a few words about how you feel or what you want to know."}), 400
    if len(text) > current_app.config["MAX_INPUT_CHARS"]:
        return jsonify({"error": f"Please keep messages under {current_app.config['MAX_INPUT_CHARS']} characters."}), 400
    try:
        state = SessionState.from_dict(s.state)
        state.apply_profile(data.get("profile"))   # age/sex/conditions from the intake form (validated)
        result = _agent().handle_message(state, text)
    except Exception as exc:  # never leak internals or raw input
        log.error("agent failure: %s", type(exc).__name__, exc_info=log.isEnabledFor(logging.DEBUG))
        return jsonify({"error": messages.ERROR}), 500
    _persist(s, result.state, text.strip(), result.payload)
    return jsonify(result.payload)


@bp.route("/api/sessions/<sid>/state", methods=["PATCH"])
@login_required
@rate_limited(lambda: str(current_user.id), "MESSAGES_PER_MINUTE", 60)
def api_correct_state(sid):
    s = _own_session(sid)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request."}), 400
    try:
        state = SessionState.from_dict(s.state)
        state.apply_correction(data)
        result = _agent().reprocess(state)
    except Exception as exc:
        log.error("agent failure on correction: %s", type(exc).__name__)
        return jsonify({"error": messages.ERROR}), 500
    _persist(s, result.state, None, result.payload)
    return jsonify(result.payload)


@bp.route("/api/settings", methods=["POST"])
@login_required
def api_settings():
    data = request.get_json(silent=True) or {}
    if "save_history" in data:
        current_user.save_history = bool(data["save_history"])
        db.session.commit()
    return jsonify({"save_history": current_user.save_history})


@bp.route("/api/history", methods=["DELETE"])
@login_required
def api_clear_history():
    n = 0
    for s in current_user.sessions.all():
        db.session.delete(s)
        n += 1
    db.session.commit()
    return jsonify({"deleted_sessions": n})


@bp.route("/api/account/delete", methods=["POST"])
@login_required
def api_delete_account():
    data = request.get_json(silent=True) or {}
    if not current_user.check_password(str(data.get("password", ""))):
        return jsonify({"error": "Password is not correct."}), 403
    user = db.session.get(User, current_user.id)
    logout_user()
    db.session.delete(user)
    db.session.commit()
    return jsonify({"deleted": True})


@bp.route("/api/evaluation")
@login_required
def api_evaluation():
    path = current_app.config["EVAL_RESULTS_PATH"]
    if not os.path.exists(path):
        return jsonify({"available": False})
    with open(path, encoding="utf-8") as fh:
        return jsonify({"available": True, "results": json.load(fh)})
