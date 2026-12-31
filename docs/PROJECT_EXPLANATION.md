# Project explanation (internship review, ~2 minutes)

**Problem.** People search their symptoms online and get either frightening or falsely reassuring answers. My earlier project, *Smart Health Checker*, predicted a disease with a probability, which looks like a diagnosis. A student prototype should not do that.

**What I built.** *Nalam (HealthAgent AI)* is an agent that gives **general health information with sources**. It follows eight explicit steps: understand the message, check for warning signs, find what is missing, ask a follow-up, retrieve trusted sources, draft, validate, present.

**Deep learning, used where it fits.** A pretrained transformer NER model (DistilBERT-based, from Hugging Face) tags symptoms, durations and severity in free text. A sentence-transformer model plus FAISS finds relevant pages in a small library of MedlinePlus and NHS summaries. I did not train any model.

**Safety by design, not by disclaimer.**
* Warning-sign rules run first and cannot be overridden. They are listed in the app and unit-tested.
* The answer is assembled only from retrieved sentences, each cited. A separate validator checks 12 things (diagnosis wording, prescriptions and named medicines, certainty, false reassurance, citation validity, grounding in the source text…) and blocks the answer if any fails.
* If no relevant source exists, the agent says so instead of guessing.

**Engineering.** Flask + SQLite, hashed passwords, CSRF, CSP, opt-in history, no raw text in logs, user isolation, 177 automated tests, and an evaluation page computed from real test runs.

**What I learned / found.** Smoke-testing exposed real bugs: an irrelevant source being cited because two symptoms shared the word "pain", a race condition when models load lazily, and an urgent notice scrolling out of view. I fixed each and added tests.

**Honest limits.** The library is small and its text is my own paraphrase awaiting verification; the warning-sign screen is a keyword system that misses paraphrases; the test sets are mine; the transformer models were not run in my build environment; nothing is clinically validated. Next steps: clinician review, verified source ingestion, a larger blind test set, multilingual support (Tamil), and a labelled "find care" feature.
