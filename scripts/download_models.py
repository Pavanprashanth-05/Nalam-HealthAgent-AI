"""Download/load the Hugging Face models once, so the first request is fast. Needs internet and `pip install -r requirements-ml.txt`.

    python scripts/download_models.py
"""
import _bootstrap  # noqa: F401
from app.config import Config

cfg = {k: getattr(Config, k) for k in dir(Config) if k.isupper()}
cfg["USE_TRANSFORMERS"] = "true"
from app.agent.nlp import SymptomExtractor  # noqa: E402
from app.agent.retrieval import Retriever  # noqa: E402

x = SymptomExtractor(cfg)
x.warm_up()
print("NER      :", x.status())
r = Retriever(cfg)
r.warm_up()
print("Retrieval:", r.status())
if not (x.status()["loaded"] and r.status()["loaded"]):
    print("\nOne or more models did not load. The app still runs in fallback mode. See README > Troubleshooting.")
