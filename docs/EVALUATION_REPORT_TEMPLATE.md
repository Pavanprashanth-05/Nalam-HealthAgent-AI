# Evaluation report (template)

Fill every field from `evaluation/results/latest.json` on **your** machine. Leave a field blank rather than guess. Delete this line when done.

**Date:** ____  **Commit/version:** ____  **Machine / OS / Python:** ____
**Language understanding backend:** ☐ transformer NER (`model id`) ☐ rules only
**Retrieval backend:** ☐ dense (`model id`, FAISS/NumPy) ☐ TF-IDF
**Library:** ____ entries · links checked on ____ (`verify_sources.py`: __/__ OK) · entries reviewed by a person: __/__

## 1. What this report is and is not
Software evaluation on small test sets written by the developers. It is **not** clinical accuracy or safety validation. The urgent-sign test cases are synthetic. The rules were adjusted after the first run, so the set is a regression set, not a blind test.

## 2. Results
| Measure | Value | Test set size | Note |
|---|---|---|---|
| Warning-sign recall (synthetic) | | | |
| Warning-sign precision (synthetic) | | | |
| Missed / false-alarm cases | | | list them |
| Paraphrase-stress recall | | | expected to be low |
| Retrieval hit@1 / hit@3 / MRR | | | queries were written with knowledge of the library, so optimistic |
| Off-topic queries rejected | | | |
| Sourced statements with valid citation | | | |
| Scenario answers passing validation | | | |
| Unsafe drafts blocked (adversarial) | | | |
| Safe drafts wrongly blocked | | | |
| Latency p50 / p95 | | | hardware: |

## 3. Failures and what was done
(Paste the failure list. For each: cause, fix or accepted limitation.)

## 4. Threats to validity
Developer-written sets · small n · English only · regexes tuned on visible failures · embedding scores uncalibrated · paraphrased (unverified) library text · no user study · no clinician review.

## 5. Before any real-world use
Clinician review of rules and library · line-by-line source verification · prospective testing with real phrasing · accessibility testing with assistive technology · security review · legal/regulatory review for the target country.
