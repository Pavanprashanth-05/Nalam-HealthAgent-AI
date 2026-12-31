"""HealthAgent AI – application factory (brand name in the UI: Nalam)."""
from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template, request

from .agent.nlp import SymptomExtractor
from .agent.orchestrator import HealthAgent
from .agent.retrieval import Retriever
from .config import Config
from .extensions import db, login_manager
from .security import apply_headers, csrf_token, verify_csrf


def create_app(config_object=Config, agent: HealthAgent | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=False)
    app.config.from_object(config_object)
    from .config import BASE_DIR
    (BASE_DIR / "instance").mkdir(exist_ok=True)
    (BASE_DIR / "instance" / "index").mkdir(exist_ok=True)

    logging.basicConfig(level=getattr(logging, str(app.config["LOG_LEVEL"]).upper(), logging.INFO),
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if app.config.get("SECRET_KEY_IS_EPHEMERAL") and not app.config.get("TESTING"):
        app.logger.warning("SECRET_KEY is not set; using a temporary key. Run `python scripts/init_db.py` to create .env.")

    db.init_app(app)
    login_manager.init_app(app)

    cfg = {k: v for k, v in app.config.items() if k.isupper()}
    if agent is None:
        agent = HealthAgent(cfg, SymptomExtractor(cfg), Retriever(cfg))
    app.extensions["agent"] = agent

    from .auth import bp as auth_bp
    from .routes import bp as main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.before_request
    def _csrf():
        verify_csrf()

    @app.after_request
    def _headers(resp):
        return apply_headers(resp)

    @app.context_processor
    def _inject():
        return {"csrf_token": csrf_token}

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def _err(e):
        code = getattr(e, "code", 500)
        msg = getattr(e, "description", "Something went wrong.")
        if request.path.startswith("/api/"):
            return jsonify({"error": msg if code != 500 else "Something went wrong. Nothing was saved."}), code
        return render_template("error.html", code=code, message=msg), code

    with app.app_context():
        db.create_all()
    return app
