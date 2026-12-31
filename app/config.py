"""Application configuration. Every secret/tunable comes from environment variables (.env)."""
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


class Config:
    # --- Flask / security -------------------------------------------------
    # If SECRET_KEY is not set we generate a throw-away one (sessions reset on restart).
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    SECRET_KEY_IS_EPHEMERAL = not bool(os.getenv("SECRET_KEY"))
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("COOKIE_SECURE", False)  # set true behind HTTPS
    MAX_CONTENT_LENGTH = 64 * 1024

    # --- Database ---------------------------------------------------------
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'instance' / 'nalam.db').as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- Deep-learning components ----------------------------------------
    # USE_TRANSFORMERS: "auto" (try, fall back honestly), "true" (try, warn loudly), "false" (never load)
    USE_TRANSFORMERS = os.getenv("USE_TRANSFORMERS", "auto").strip().lower()
    NER_MODEL_ID = os.getenv("NER_MODEL_ID", "d4data/biomedical-ner-all")
    EMBEDDING_MODEL_ID = os.getenv("EMBEDDING_MODEL_ID", "sentence-transformers/all-MiniLM-L6-v2")
    NER_MIN_SCORE = _float("NER_MIN_SCORE", 0.60)

    # Retrieval thresholds are backend specific (cosine scales differ). Re-calibrate with
    # `python -m evaluation.run_eval` after you switch models.
    RETRIEVAL_MIN_SCORE_DENSE = _float("RETRIEVAL_MIN_SCORE_DENSE", 0.30)
    RETRIEVAL_MIN_SCORE_LEXICAL = _float("RETRIEVAL_MIN_SCORE_LEXICAL", 0.08)
    RETRIEVAL_STRONG_SCORE_DENSE = _float("RETRIEVAL_STRONG_SCORE_DENSE", 0.55)
    RETRIEVAL_TOP_K = _int("RETRIEVAL_TOP_K", 3)
    MAX_SOURCES = _int("MAX_SOURCES", 4)
    CORPUS_PATH = os.getenv("CORPUS_PATH", str(BASE_DIR / "data" / "knowledge" / "corpus.json"))
    INDEX_CACHE_DIR = os.getenv("INDEX_CACHE_DIR", str(BASE_DIR / "instance" / "index"))
    SOURCE_TRUSTED_HOSTS = tuple(
        h.strip().lower()
        for h in os.getenv(
            "SOURCE_TRUSTED_HOSTS",
            "medlineplus.gov,nhs.uk,cdc.gov,who.int,nih.gov,findahelpline.com",
        ).split(",")
        if h.strip()
    )

    # --- Agent behaviour ---------------------------------------------------
    MAX_FOLLOWUPS = _int("MAX_FOLLOWUPS", 2)
    MAX_INPUT_CHARS = _int("MAX_INPUT_CHARS", 1500)
    MAX_SYMPTOMS_RETRIEVED = 3
    EMERGENCY_NUMBER_HINT = os.getenv(
        "EMERGENCY_NUMBER_HINT",
        "your local emergency number (for example 112 in India and the EU, 911 in the US and Canada, 999 in the UK)",
    )

    # --- Privacy -----------------------------------------------------------
    UNSAVED_SESSION_TTL_HOURS = _int("UNSAVED_SESSION_TTL_HOURS", 24)
    SAVED_SESSION_RETENTION_DAYS = _int("SAVED_SESSION_RETENTION_DAYS", 30)
    ALLOW_REGISTRATION = _bool("ALLOW_REGISTRATION", True)
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    # --- Rate limits (per user / per IP, in-memory) -------------------------
    MESSAGES_PER_MINUTE = _int("MESSAGES_PER_MINUTE", 20)
    LOGIN_ATTEMPTS_PER_10_MIN = _int("LOGIN_ATTEMPTS_PER_10_MIN", 10)

    EVAL_RESULTS_PATH = str(BASE_DIR / "evaluation" / "results" / "latest.json")
    TESTING = False


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key-not-for-production"
    SECRET_KEY_IS_EPHEMERAL = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    USE_TRANSFORMERS = "false"
    WTF_CSRF_ENABLED = False
    MESSAGES_PER_MINUTE = 1000
    LOGIN_ATTEMPTS_PER_10_MIN = 1000
