from app.agent.state import SessionState
from tests.conftest import register, say


def test_infant_profile_plus_fever_triggers_urgent_notice(agent):
    st = SessionState()
    st.apply_profile({"age_value": 2, "age_unit": "months"})
    p = say(agent, st, "fever since yesterday")
    assert p["urgent"] and p["urgent"]["tier"] == "urgent" and "infant" in st.context


def test_pregnancy_profile_plus_bleeding_triggers_urgent(agent):
    st = SessionState()
    st.apply_profile({"age_value": 28, "age_unit": "years", "sex": "female", "conditions": ["pregnant"]})
    p = say(agent, st, "I have some bleeding")
    assert p["urgent"] and p["urgent"]["tier"] == "urgent"


def test_profile_without_symptoms_does_not_flag(agent):
    st = SessionState()
    st.apply_profile({"age_value": 30, "age_unit": "years", "sex": "female", "conditions": ["pregnant"]})
    p = say(agent, st, "headache for 2 days, mild")
    assert p["urgent"] is None and any("pregnant" in i["text"] for s in p["sections"] for i in s["items"])


def test_invalid_profile_values_are_ignored():
    st = SessionState()
    st.apply_profile({"age_value": 500, "age_unit": "years", "sex": "<b>x</b>", "conditions": ["<script>", "diabetes", 5]})
    assert st.age is None and st.sex is None and st.context == ["diabetes"]
    st.apply_profile("not a dict")          # must not raise
    st.apply_profile({"age_value": 40, "age_unit": "months"})
    assert st.age is None


def test_age_context_buckets():
    for yrs, ctx in [(5, "child"), (30, None), (70, "older adult")]:
        st = SessionState(); st.apply_profile({"age_value": yrs, "age_unit": "years"})
        assert (ctx in st.context) if ctx else not st.context


def test_male_cannot_be_pregnant():
    st = SessionState(); st.apply_profile({"sex": "male", "conditions": ["pregnant"]})
    assert "pregnant" not in st.context


def test_name_is_never_stored_server_side(client, app):
    register(client)
    sid = client.post("/api/sessions").json["id"]
    r = client.post(f"/api/sessions/{sid}/messages", json={
        "text": "headache for 3 days, mild", "profile": {"name": "UNIQUE-NAME-ZED", "age_value": 30, "age_unit": "years", "sex": "female"}})
    assert r.status_code == 200 and r.json["state"]["age"] == "30 years" and r.json["state"]["sex"] == "female"
    from app.extensions import db
    from app.models import AgentSession
    with app.app_context():
        assert "UNIQUE-NAME-ZED" not in db.session.get(AgentSession, sid).state_json
    assert "UNIQUE-NAME-ZED" not in r.get_data(as_text=True)
