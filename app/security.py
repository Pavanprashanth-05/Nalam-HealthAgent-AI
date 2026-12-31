"""Small, dependency-free security helpers: CSRF, rate limiting, input validation, headers."""
from __future__ import annotations

import hmac
import re
import secrets
import time
from collections import defaultdict, deque
from functools import wraps

from flask import abort, current_app, jsonify, request, session

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,189}\.[^@\s]{2,}$")


def csrf_token() -> str:
    tok = session.get("_csrf")
    if not tok:
        tok = secrets.token_urlsafe(32)
        session["_csrf"] = tok
    return tok


def verify_csrf() -> None:
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    expected = session.get("_csrf", "")
    if current_app.config.get("TESTING") and not current_app.config.get("ENFORCE_CSRF_IN_TESTS"):
        return
    if not expected or not hmac.compare_digest(str(sent), str(expected)):
        abort(400, description="Invalid or missing CSRF token")


class RateLimiter:
    """Sliding-window limiter kept in memory (fine for a single-process prototype)."""

    def __init__(self) -> None:
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_s: int) -> bool:
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self.hits.clear()


limiter = RateLimiter()


def rate_limited(key_fn, limit_cfg: str, window_s: int):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if not limiter.allow(f"{fn.__name__}:{key_fn()}", int(current_app.config[limit_cfg]), window_s):
                return jsonify({"error": "Too many requests. Please wait a moment and try again."}), 429
            return fn(*a, **kw)
        return wrapper
    return deco


def valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email or ""))


def valid_password(pw: str) -> bool:
    return isinstance(pw, str) and 8 <= len(pw) <= 128


CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def apply_headers(resp):
    resp.headers.setdefault("Content-Security-Policy", CSP)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
    if request.path.startswith("/api/") or request.path in ("/app", "/login", "/register"):
        resp.headers["Cache-Control"] = "no-store"
    return resp
