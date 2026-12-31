import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.agent.nlp import SymptomExtractor  # noqa: E402
from app.agent.orchestrator import HealthAgent  # noqa: E402
from app.agent.retrieval import Retriever  # noqa: E402
from app.agent.state import SessionState  # noqa: E402
from app.config import TestConfig  # noqa: E402
from app.extensions import db  # noqa: E402
from app.security import limiter  # noqa: E402


def cfg_dict(**over):
    d = {k: getattr(TestConfig, k) for k in dir(TestConfig) if k.isupper()}
    d["INDEX_CACHE_DIR"] = None
    d.update(over)
    return d


@pytest.fixture(scope="session")
def cfg():
    return cfg_dict()


@pytest.fixture(scope="session")
def retriever(cfg):
    return Retriever(cfg)


@pytest.fixture(scope="session")
def extractor(cfg):
    return SymptomExtractor(cfg)


@pytest.fixture()
def agent(cfg, extractor, retriever):
    return HealthAgent(cfg, extractor, retriever)


@pytest.fixture()
def state():
    return SessionState()


@pytest.fixture()
def app(agent):
    a = create_app(TestConfig, agent=agent)
    limiter.reset()
    with a.app_context():
        db.drop_all()
        db.create_all()
    yield a


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, email="a@example.com", pw="longenough1"):
    return client.post("/register", data={"email": email, "password": pw, "consent": "1"}, follow_redirects=True)


def say(agent, state, *texts):
    p = None
    for t in texts:
        p = agent.handle_message(state, t).payload
    return p
