"""Medical knowledge retrieval over the small attributed corpus.

Backends (chosen automatically, reported honestly via `status()`):
  1. dense   : sentence-transformers embeddings (+ FAISS inner-product index if `faiss` is installed,
               otherwise a NumPy dot-product). Default model: all-MiniLM-L6-v2 (general-domain, not biomedical).
  2. lexical : TF-IDF over the same corpus (scikit-learn). Used when the embedding model cannot be loaded.

The corpus is tiny on purpose (see data/knowledge/SOURCES.md). Retrieval returns ENTRIES with their
attribution (title, organisation, URL); nothing is generated or invented here.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urlparse

import numpy as np

log = logging.getLogger("nalam.retrieval")

REQUIRED_FIELDS = ("id", "topic", "title", "organization", "url", "summary", "seek_care")


class CorpusError(RuntimeError):
    pass


def load_corpus(path: str, trusted_hosts: tuple[str, ...] = ()) -> tuple[dict, list[dict]]:
    p = Path(path)
    if not p.exists():
        raise CorpusError(f"Knowledge corpus not found at {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    entries = data.get("entries", [])
    ids = set()
    for e in entries:
        missing = [f for f in REQUIRED_FIELDS if not e.get(f)]
        if missing:
            raise CorpusError(f"Corpus entry {e.get('id')} is missing fields: {missing}")
        if e["id"] in ids:
            raise CorpusError(f"Duplicate corpus id {e['id']}")
        ids.add(e["id"])
        u = urlparse(e["url"])
        if u.scheme != "https" or not u.netloc:
            raise CorpusError(f"Entry {e['id']} must have an https URL")
        host = u.netloc.lower()
        if trusted_hosts and not any(host == h or host.endswith("." + h) for h in trusted_hosts):
            raise CorpusError(f"Entry {e['id']} host '{host}' is not in SOURCE_TRUSTED_HOSTS")
    return data.get("meta", {}), entries


def entry_text(e: dict) -> str:
    kws = ", ".join(e.get("keywords", []))
    parts = [e["title"], e["topic"], kws, kws, e["summary"], e.get("common_causes", ""),
             e.get("self_care", ""), e["seek_care"]]
    return ". ".join(p for p in parts if p)


def corpus_hash(entries: list[dict]) -> str:
    return hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()[:16]


@dataclass
class Hit:
    entry: dict
    score: float
    backend: str


# ----------------------------------------------------------------- lexical backend
_SUFFIXES = ("ing", "ed", "es", "s")


def _stem(tok: str) -> str:
    for suf in _SUFFIXES:
        if tok.endswith(suf) and len(tok) - len(suf) >= 4:
            return tok[: -len(suf)]
    return tok


# Words too generic to identify a topic ("knee PAIN" must not match "chest PAIN").
GENERIC = {"pain", "problem", "issue", "feel", "feeling", "symptom", "have", "having", "hurt", "hurts", "ache",
           "sore", "bad", "severe", "mild", "unwell", "sick", "trouble", "difficulty", "tight", "swelling",
           "irritation", "irritated", "discomfort", "tender", "tenderness", "burning", "problem", "problems"}


def _tokens(text: str) -> list[str]:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    stop = ENGLISH_STOP_WORDS - {"back", "side", "bottom", "front"}  # body-part words matter here
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in stop and len(t) > 1]


def content_stems(text: str) -> set[str]:
    return {_stem(t) for t in _tokens(text) if t not in GENERIC and _stem(t) not in GENERIC}


def _analyzer(text: str) -> list[str]:
    toks = _tokens(text)
    stems = [_stem(t) for t in toks]
    unigrams = [_stem(t) for t in toks if t not in GENERIC and _stem(t) not in GENERIC]
    bigrams = [f"{a}_{b}" for a, b in zip(stems, stems[1:])]
    return unigrams + bigrams


class LexicalBackend:
    name = "lexical (TF-IDF)"

    def __init__(self, entries: list[dict]):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.entries = entries
        self.vec = TfidfVectorizer(analyzer=_analyzer, sublinear_tf=True)
        self.matrix = self.vec.fit_transform([entry_text(e) for e in entries])

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        q = self.vec.transform([query])
        if q.nnz == 0:
            return []
        scores = (self.matrix @ q.T).toarray().ravel()
        order = np.argsort(-scores)[:k]
        return [(int(i), float(scores[i])) for i in order if scores[i] > 0]


# ----------------------------------------------------------------- dense backend
class DenseBackend:
    def __init__(self, entries: list[dict], embed: Callable[[list[str]], np.ndarray], model_id: str,
                 cache_dir: Optional[str] = None, use_faiss: bool = True):
        self.entries = entries
        self.embed = embed
        self.model_id = model_id
        vectors = self._load_or_build(cache_dir)
        self.dim = vectors.shape[1]
        self.index: Any = None
        self.name = "dense (sentence-transformers + NumPy)"
        if use_faiss:
            try:
                import faiss  # type: ignore

                self.index = faiss.IndexFlatIP(self.dim)
                self.index.add(np.ascontiguousarray(vectors, dtype="float32"))
                self.name = "dense (sentence-transformers + FAISS)"
            except Exception as exc:
                log.info("FAISS unavailable (%s); using NumPy dot product", type(exc).__name__)
        self.vectors = vectors.astype("float32")

    def _load_or_build(self, cache_dir: Optional[str]) -> np.ndarray:
        texts = [entry_text(e) for e in self.entries]
        if cache_dir:
            key = hashlib.sha256((corpus_hash(self.entries) + self.model_id).encode()).hexdigest()[:16]
            path = Path(cache_dir) / f"emb_{key}.npy"
            if path.exists():
                try:
                    return np.load(path)
                except Exception:
                    log.warning("Ignoring unreadable embedding cache")
        vecs = self._normalize(np.asarray(self.embed(texts), dtype="float32"))
        if cache_dir:
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            np.save(path, vecs)
        return vecs

    @staticmethod
    def _normalize(v: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(v, axis=1, keepdims=True)
        n[n == 0] = 1
        return v / n

    def search(self, query: str, k: int) -> list[tuple[int, float]]:
        q = self._normalize(np.asarray(self.embed([query]), dtype="float32"))
        k = min(k, len(self.entries))
        if self.index is not None:
            scores, idx = self.index.search(np.ascontiguousarray(q, dtype="float32"), k)
            return [(int(i), float(s)) for i, s in zip(idx[0], scores[0]) if i >= 0]
        scores = (self.vectors @ q.T).ravel()
        order = np.argsort(-scores)[:k]
        return [(int(i), float(scores[i])) for i in order]


# ----------------------------------------------------------------- facade
class Retriever:
    def __init__(self, config: dict, embed_fn: Optional[Callable[[list[str]], np.ndarray]] = None):
        self.config = config
        self.meta, self.entries = load_corpus(config["CORPUS_PATH"], tuple(config.get("SOURCE_TRUSTED_HOSTS", ())))
        self.by_id = {e["id"]: e for e in self.entries}
        self.mode = str(config.get("USE_TRANSFORMERS", "auto")).lower()
        self.model_id = config.get("EMBEDDING_MODEL_ID", "")
        self._embed_fn = embed_fn
        self._backend: Any = None
        self._error: Optional[str] = None
        self._built = False
        self._lock = threading.Lock()

    # lazily built so the web app can start instantly
    def _build(self) -> None:
        if self._built:
            return
        with self._lock:  # the web server is multi-threaded; build exactly once
            if not self._built:
                self._build_locked()
                self._built = True

    def _build_locked(self) -> None:
        if self.mode != "false":
            try:
                embed = self._embed_fn or self._load_st_model()
                self._backend = DenseBackend(self.entries, embed, self.model_id, self.config.get("INDEX_CACHE_DIR"))
                log.info("Dense retrieval ready (%s)", self._backend.name)
                return
            except Exception as exc:
                self._error = f"{type(exc).__name__}: {str(exc)[:160]}"
                level = logging.WARNING if self.mode == "true" else logging.INFO
                log.log(level, "Embedding model unavailable, using lexical retrieval (%s)", self._error)
        else:
            self._error = "Embedding model disabled by configuration (USE_TRANSFORMERS=false)."
        self._backend = LexicalBackend(self.entries)

    def _load_st_model(self):
        from sentence_transformers import SentenceTransformer  # heavy import

        model = SentenceTransformer(self.model_id, device="cpu")
        return lambda texts: model.encode(texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)

    def warm_up(self) -> None:
        self._build()

    @property
    def is_dense(self) -> bool:
        self._build()
        return isinstance(self._backend, DenseBackend)

    @property
    def min_score(self) -> float:
        return float(self.config["RETRIEVAL_MIN_SCORE_DENSE"] if self.is_dense else self.config["RETRIEVAL_MIN_SCORE_LEXICAL"])

    def search(self, query: str, k: Optional[int] = None) -> list[Hit]:
        self._build()
        k = k or int(self.config.get("RETRIEVAL_TOP_K", 3))
        query = (query or "").strip()
        if not query:
            return []
        return [Hit(self.entries[i], s, self._backend.name) for i, s in self._backend.search(query, k)]

    def relevant(self, hit: Hit, query: str) -> bool:
        """Relevance guard used by the agent before a source may be cited.

        A hit must (a) reach the backend's minimum score AND (b) share at least one topic word with the
        entry's title/topic/keywords ("anchor"). A dense hit with a very high score may skip (b).
        This prevents citing a source that only shares generic words such as "pain".
        """
        if hit.score is None or hit.score < self.min_score:
            return False
        e = hit.entry
        anchors = content_stems(" ".join([e["title"], e["topic"], *e.get("keywords", [])]))
        if content_stems(query) & anchors:
            return True
        return self.is_dense and hit.score >= float(self.config.get("RETRIEVAL_STRONG_SCORE_DENSE", 0.55))

    def get(self, entry_id: str) -> Optional[dict]:
        return self.by_id.get(entry_id)

    def for_symptom(self, key: str) -> Optional[dict]:
        """The corpus entry written for this recognised symptom (entry["symptom_keys"]), if any.
        Direct and exact, so a symptom never lands on a look-alike topic."""
        self._build()
        for e in self.entries:
            if key in (e.get("symptom_keys") or []):
                return e
        return None

    def status(self) -> dict:
        self._build()
        dense = isinstance(self._backend, DenseBackend)
        return {
            "component": "knowledge retrieval",
            "backend": self._backend.name,
            "model_id": self.model_id if dense else None,
            "configured_model_id": self.model_id,
            "loaded": dense,
            "error": self._error,
            "documents": len(self.entries),
            "corpus_version": self.meta.get("version"),
            "corpus_hash": corpus_hash(self.entries),
            "min_score": self.min_score,
        }
