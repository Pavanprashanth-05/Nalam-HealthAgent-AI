from app.agent.nlp import SymptomExtractor, extract_duration, extract_severity


def keys(ext):
    return [s.key for s in ext.present]


def test_normal_description(extractor):
    e = extractor.extract("I have had a headache and nausea for 3 days, about 6/10")
    assert keys(e) == ["headache", "nausea"]
    assert e.duration_text == "3 days" and e.severity_text == "6/10" and e.severity_level == "moderate"


def test_nothing_is_invented(extractor):
    e = extractor.extract("my stomach hurts")
    assert e.duration_text is None and e.severity_text is None and e.age_text is None and e.context == []


def test_negation_is_respected(extractor):
    e = extractor.extract("no fever but a bad cough since yesterday")
    assert keys(e) == ["cough"] and [s.key for s in e.denied] == ["fever"]


def test_no_relief_is_not_negation(extractor):
    assert keys(extractor.extract("I get no relief from my cough")) == ["cough"]


def test_age_is_not_a_duration(extractor):
    e = extractor.extract("my 4 month old baby has a fever")
    assert e.duration_text is None and "infant" in e.context


def test_explicit_severity_only(extractor):
    assert extract_severity("it is not severe")[0] is None
    assert extract_severity("severe pain")[1] == "severe"
    assert extract_severity("11/10 pain")[0] is None  # out-of-range score ignored


def test_duration_variants():
    assert extract_duration("since yesterday")[0] == "since yesterday"
    assert extract_duration("started 2 days ago")[0] == "started 2 days ago"
    assert extract_duration("more than a week")[0].startswith("more than")
    assert extract_duration("less than a day")[0] == "less than a day"
    assert extract_duration("nothing here") == (None, None)


def test_irrelevant_text_has_no_symptoms(extractor):
    e = extractor.extract("what is the capital of France")
    assert e.symptoms == [] and not e.has_health_terms


def test_legacy_vocabulary_is_reused(extractor):
    assert "joint_pain" in keys(extractor.extract("joint pain in my hands")) or "joint_pain" in keys(extractor.extract("my joint pain is back"))


class FakePipe:
    def __init__(self, out): self.out = out
    def __call__(self, text): return self.out


def test_transformer_adapter_maps_entities():
    out = [
        {"entity_group": "Sign_symptom", "word": "eyelid twitching spells", "score": 0.93, "start": 10, "end": 30},
        {"entity_group": "Duration", "word": "two weeks", "score": 0.9, "start": 30, "end": 39},
        {"entity_group": "Sign_symptom", "word": "maybe", "score": 0.2, "start": 0, "end": 5},
    ]
    x = SymptomExtractor({"USE_TRANSFORMERS": "true", "NER_MODEL_ID": "fake", "NER_MIN_SCORE": 0.6}, ner_pipeline=FakePipe(out))
    e = x.extract("I have eyelid twitching spells two weeks")
    assert any(s.label == "eyelid twitching spells" and s.source == "transformer" for s in e.present)
    assert not any(s.label == "maybe" for s in e.symptoms)
    assert x.status()["loaded"] is True and "transformer" in e.backend


def test_transformer_failure_falls_back_honestly():
    def boom(_): raise RuntimeError("model crashed")
    x = SymptomExtractor({"USE_TRANSFORMERS": "true", "NER_MODEL_ID": "fake"}, ner_pipeline=boom)
    e = x.extract("I have a cough")
    assert [s.key for s in e.present] == ["cough"]       # rules still work


def test_missing_model_reports_unavailable():
    x = SymptomExtractor({"USE_TRANSFORMERS": "auto", "NER_MODEL_ID": "no/such-model-xyz"})
    e = x.extract("I have a cough")                     # transformers/torch absent or download impossible
    s = x.status()
    assert [m.key for m in e.present] == ["cough"]
    if not s["loaded"]:
        assert s["backend"] == "rules only" and s["error"]
