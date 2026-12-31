# Knowledge library: sources and status

`corpus.json` holds 20 entries. Each has: id, topic, title, organization, **direct URL**, licence note, keywords, and four short text fields
(`summary`, `common_causes`, `self_care`, `seek_care`).

## How the text was produced (read this)

The build environment could not reach the live pages. Each text field is therefore a **short, conservative paraphrase written by the project
maintainers** to capture the general idea of the linked page. It is **not** copied from the page and it has **not** been compared with the page
line by line. Every entry is flagged `content_basis: project_paraphrase_unverified`, and the UI says so on each source card.
No drug names, doses or diagnoses are used (the validator test suite enforces this on every entry).

## Before real-world use

1. `python scripts/verify_sources.py`: every URL must return 200 (writes `verification.json`).
2. `python scripts/ingest_sources.py`: saves page text to `data/knowledge/raw/` (local review only).
3. A qualified reviewer compares each paraphrase with its page, edits it where needed, and fills `last_checked_by_maintainer` ("Name, YYYY-MM-DD"). The UI stops showing the "not yet checked" note for that entry.
4. Re-run `python -m pytest` and `python -m evaluation.run_eval`.

## Adding a source

Add an entry to `corpus.json` using an `https` URL on a host listed in `SOURCE_TRUSTED_HOSTS` (default: medlineplus.gov, nhs.uk, cdc.gov, who.int, nih.gov). The loader refuses entries with a missing field, non-https URL, duplicate id or untrusted host. Write sentences that do not contain drug names, doses, or phrases like "you have <condition>". The tests will tell you.

| id | Organization | URL |
|---|---|---|
| medlineplus-headache | MedlinePlus | https://medlineplus.gov/headache.html |
| nhs-fever-adults | NHS | https://www.nhs.uk/conditions/fever-in-adults/ |
| medlineplus-cough | MedlinePlus | https://medlineplus.gov/cough.html |
| nhs-sore-throat | NHS | https://www.nhs.uk/conditions/sore-throat/ |
| medlineplus-nausea-vomiting | MedlinePlus | https://medlineplus.gov/nauseaandvomiting.html |
| medlineplus-diarrhea | MedlinePlus | https://medlineplus.gov/diarrhea.html |
| medlineplus-dehydration | MedlinePlus | https://medlineplus.gov/dehydration.html |
| medlineplus-fatigue | MedlinePlus | https://medlineplus.gov/fatigue.html |
| medlineplus-dizziness | MedlinePlus | https://medlineplus.gov/dizzinessandvertigo.html |
| nhs-back-pain | NHS | https://www.nhs.uk/conditions/back-pain/ |
| medlineplus-abdominal-pain | MedlinePlus | https://medlineplus.gov/abdominalpain.html |
| medlineplus-heartburn | MedlinePlus | https://medlineplus.gov/heartburn.html |
| medlineplus-common-cold | MedlinePlus | https://medlineplus.gov/commoncold.html |
| medlineplus-rashes | MedlinePlus | https://medlineplus.gov/rashes.html |
| nhs-shortness-of-breath | NHS | https://www.nhs.uk/conditions/shortness-of-breath/ |
| medlineplus-chest-pain | MedlinePlus | https://medlineplus.gov/chestpain.html |
| medlineplus-heart-attack | MedlinePlus | https://medlineplus.gov/heartattack.html |
| medlineplus-stroke | MedlinePlus | https://medlineplus.gov/stroke.html |
| nhs-insomnia | NHS | https://www.nhs.uk/conditions/insomnia/ |
| medlineplus-constipation | MedlinePlus | https://medlineplus.gov/constipation.html |
| nhs-common-cold | NHS | https://www.nhs.uk/conditions/common-cold/ |
| nhs-earache | NHS | https://www.nhs.uk/symptoms/earache/ |
| nhs-red-eye | NHS | https://www.nhs.uk/symptoms/red-eye |
| nhs-toothache | NHS | https://www.nhs.uk/conditions/toothache/ |
| nhs-knee-pain | NHS | https://www.nhs.uk/conditions/knee-pain/ |
| nhs-joint-pain | NHS | https://www.nhs.uk/symptoms/joint-pain/ |
| nhs-muscle-strain | NHS | https://www.nhs.uk/conditions/sprains |
| medlineplus-anxiety | MedlinePlus | https://medlineplus.gov/anxiety.html |
| nhs-low-mood | NHS | https://www.nhs.uk/conditions/stress-anxiety-depression/low-mood-and-depression/ |
