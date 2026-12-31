"""Pre-build the retrieval index (embeddings are cached in instance/index).

    python scripts/build_index.py
"""
import _bootstrap  # noqa: F401
from app.config import Config
from app.agent.retrieval import Retriever

r = Retriever({k: getattr(Config, k) for k in dir(Config) if k.isupper()})
print(r.status())
