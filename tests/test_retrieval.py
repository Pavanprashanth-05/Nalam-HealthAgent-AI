import json

import numpy as np
import pytest

from app.agent.retrieval import CorpusError, DenseBackend, Retriever, load_corpus
from tests.conftest import cfg_dict


def top(r, q):
    return [h.entry["id"] for h in r.search(q, 3) if r.relevant(h, q)]


def test_relevant_hits(retriever):
    assert top(retriever, "I have a pounding headache")[0] == "medlineplus-headache"
    assert top(retriever, "it hurts to swallow, my throat is scratchy")[0] == "nhs-sore-throat"
    assert top(retriever, "back pain")[0] == "nhs-back-pain"


@pytest.mark.parametrize("q", ["what is the capital of France", "my thyroid is enlarged", "hair loss", "how to lose weight quickly"])
def test_irrelevant_or_uncovered_queries_get_no_source(retriever, q):
    assert top(retriever, q) == []


def test_shared_generic_word_is_not_enough(retriever):
    # "neck pain" shares only the word "pain" with chest pain / back pain pages
    assert top(retriever, "neck pain") == []
    # "eye irritation" shares only "irritation" with a sore-throat keyword
    assert "nhs-sore-throat" not in top(retriever, "eye irritation")


def test_empty_query(retriever):
    assert retriever.search("   ") == []


def test_every_entry_is_attributed(retriever):
    for e in retriever.entries:
        assert e["title"] and e["organization"] and e["url"].startswith("https://")
        assert e["content_basis"] == "project_paraphrase_unverified"


def test_corpus_validation_rejects_bad_entries(tmp_path):
    good = json.loads(open(cfg_dict()["CORPUS_PATH"]).read())
    def write(mutate):
        d = json.loads(json.dumps(good)); mutate(d["entries"][0]); p = tmp_path / "c.json"; p.write_text(json.dumps(d)); return str(p)
    hosts = ("medlineplus.gov", "nhs.uk")
    with pytest.raises(CorpusError): load_corpus(write(lambda e: e.update(url="http://medlineplus.gov/x.html")), hosts)
    with pytest.raises(CorpusError): load_corpus(write(lambda e: e.update(url="https://evil.example/x")), hosts)
    with pytest.raises(CorpusError): load_corpus(write(lambda e: e.pop("organization")), hosts)
    with pytest.raises(CorpusError): load_corpus(str(tmp_path / "missing.json"), hosts)


def fake_embed(texts):
    """Deterministic bag-of-words hashing embedder (a stand-in for a transformer; tests index plumbing only)."""
    out = np.zeros((len(texts), 64), dtype="float32")
    for i, t in enumerate(texts):
        for w in t.lower().split():
            out[i, hash(w.strip(".,")) % 64] += 1
    return out


def test_dense_backend_with_faiss_and_cache(tmp_path):
    cfg = cfg_dict(USE_TRANSFORMERS="auto", INDEX_CACHE_DIR=str(tmp_path))
    r = Retriever(cfg, embed_fn=fake_embed)
    assert r.is_dense and r.status()["loaded"]
    hits = r.search("headache pounding head", 3)
    assert hits and hits[0].score > 0
    assert list(tmp_path.glob("emb_*.npy"))                   # index cache written
    r2 = Retriever(cfg, embed_fn=lambda t: (_ for _ in ()).throw(AssertionError("should use cache for documents")) if len(t) > 1 else fake_embed(t))
    assert r2.search("headache", 1)


def test_dense_backend_numpy_path_without_faiss(monkeypatch):
    import builtins
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError()) if n == "faiss" else real(n, *a, **k))
    b = DenseBackend(Retriever(cfg_dict()).entries, fake_embed, "fake", None)
    assert "NumPy" in b.name and b.search("cough", 2)


def test_failed_embedding_model_falls_back_to_lexical():
    def bad(_): raise OSError("download failed")
    r = Retriever(cfg_dict(USE_TRANSFORMERS="auto"), embed_fn=bad)
    st = r.status()
    assert st["backend"].startswith("lexical") and st["loaded"] is False and "download failed" in st["error"]
    assert r.search("headache", 1)
