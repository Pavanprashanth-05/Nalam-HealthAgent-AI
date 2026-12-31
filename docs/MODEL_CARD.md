# Model card (components used, honestly described)

## 1. `d4data/biomedical-ner-all` (symptom understanding)
* **Type:** DistilBERT-based token-classification (NER) model for biomedical entities, loaded with `transformers.pipeline("token-classification", aggregation_strategy="simple")`.
* **Input:** one user message (≤ 1500 characters). **Output:** labelled spans (e.g. sign/symptom, duration, severity) with scores. Spans below `NER_MIN_SCORE` (0.60) are ignored.
* **How it is used:** extra symptom/duration/severity candidates alongside the lexicon and regex layer. Rule-extracted values win when both exist.
* **Limitations:** trained on clinical-style case reports, not everyday language; may split or mislabel words; English only; not validated for this application; never used to decide urgency or to produce answer text.
* **Licence / provenance:** read the model card on Hugging Face before deploying. I could not open it from the build environment, so I am not asserting the licence.
* **If unavailable:** rules-only extraction is used and the UI says so.

## 2. `sentence-transformers/all-MiniLM-L6-v2` (retrieval)
* **Type:** sentence embedding model (general-domain, 384 dimensions). Listed on its model card as Apache-2.0.
* **Use:** embeds library entries (cached in `instance/index`) and the query; cosine similarity via FAISS `IndexFlatIP` (or NumPy).
* **Limitations:** not biomedical; similarity scores are **not** medical confidence. The default thresholds (0.30 / strong 0.55) are **uncalibrated**; a topic-anchor guard additionally requires a shared topic word. Calibrate with `python -m evaluation.run_eval` after enabling the models.
* **If unavailable:** TF-IDF retrieval is used and the UI says so.

## What has and has not been verified
* Verified in the build environment: all code paths with stand-in models (`tests/test_nlp.py`, `tests/test_retrieval.py`), FAISS index plumbing, fallbacks and error handling.
* **Not** verified: actual predictions of either transformer model, their licences, or their latency on your hardware.
* Nothing here has clinical validation.
