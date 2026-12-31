"""One-off helper that added the plain-language fields (short / home_tips / emergency_signs / see_doctor_if)
to data/knowledge/corpus.json. Kept so maintainers can see exactly what was added and re-run it.
Every bullet is ONE short sentence so the validator can check it sentence-by-sentence."""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "corpus.json"

SIMPLE = {
 "medlineplus-headache": dict(
  short="Headache is pain in the head or face, and it is very common.",
  home_tips=["Rest in a quiet, dim room.", "Drink enough water.", "Eat regular meals and keep a regular sleep routine.", "Find ways to manage stress."],
  emergency_signs=["A sudden, very severe headache.", "Headache with fever and a stiff neck.", "Headache with confusion, weakness or trouble speaking.", "Headache after a head injury."],
  see_doctor_if=["Headaches keep returning or keep getting worse.", "Headaches get in the way of daily life.", "Headaches are new after age 50."]),
 "nhs-fever-adults": dict(
  short="A fever is a body temperature of about 38°C or higher, often a sign the body is dealing with an illness.",
  home_tips=["Rest and drink plenty of fluids.", "Wear light clothing.", "Check the temperature with a thermometer.", "Ask a pharmacist about ways to ease discomfort."],
  emergency_signs=["Stiff neck or a severe headache.", "A rash that does not fade when pressed.", "Confusion, trouble breathing or chest pain.", "Repeated vomiting."],
  see_doctor_if=["The fever lasts more than a few days or keeps coming back.", "The person is very young, pregnant or older.", "There is a long-term condition or a weakened immune system."]),
 "medlineplus-cough": dict(
  short="A cough is the body's way of clearing the airways.",
  home_tips=["Drink plenty of fluids.", "Warm drinks can soothe the throat.", "Keep the air moist.", "Avoid smoke and other irritants.", "Rest."],
  emergency_signs=["Trouble breathing or chest pain.", "Coughing up blood.", "Blue lips."],
  see_doctor_if=["The cough lasts more than three weeks.", "There is discoloured mucus along with fever.", "There is weight loss or night sweats.", "The cough is getting worse."]),
 "nhs-sore-throat": dict(
  short="A sore throat is pain or scratchiness in the throat, often worse when swallowing.",
  home_tips=["Drink cool or warm fluids.", "Gargle with warm salty water (older children and adults only).", "Rest.", "Avoid smoking.", "Ask a pharmacist about lozenges, especially for young children."],
  emergency_signs=["Trouble breathing.", "Trouble swallowing saliva or drooling.", "A very muffled voice."],
  see_doctor_if=["The sore throat lasts longer than a week.", "It keeps coming back.", "There is a high fever or a weakened immune system."]),
 "medlineplus-nausea-vomiting": dict(
  short="Nausea is the feeling of needing to vomit.",
  home_tips=["Take small sips of fluid often.", "Rest.", "Eat small amounts of bland food when ready.", "Avoid strong smells and greasy or very sweet food.", "Ask a pharmacy about oral rehydration drinks."],
  emergency_signs=["Vomiting blood.", "Severe belly pain.", "A stiff neck with fever, or confusion.", "Very little urine, or no fluids can be kept down."],
  see_doctor_if=["Vomiting lasts more than a day or two.", "Babies, young children, older people and pregnant women need advice sooner."]),
 "medlineplus-diarrhea": dict(
  short="Diarrhea means loose, watery stools passed more often than usual.",
  home_tips=["Drink plenty of fluids, in small frequent sips if feeling sick.", "Eat bland food as appetite returns.", "Ask a pharmacy about oral rehydration drinks.", "Wash hands carefully to stop it spreading."],
  emergency_signs=["Blood in the stool or black stools.", "Severe belly pain or a high fever.", "Dizziness, a very dry mouth or very little urine."],
  see_doctor_if=["Diarrhea lasts more than a few days.", "Babies, young children, older adults and pregnant women need advice sooner."]),
 "medlineplus-dehydration": dict(
  short="Dehydration means the body has lost more fluid than it has taken in.",
  home_tips=["Sip fluids regularly.", "Rest in a cool place.", "Ask a pharmacy about oral rehydration drinks."],
  emergency_signs=["Confusion or fainting.", "A very fast heartbeat.", "Very little or no urine.", "No fluids can be kept down."],
  see_doctor_if=["Babies, young children and older adults can become dehydrated quickly, so get advice early."]),
 "medlineplus-fatigue": dict(
  short="Fatigue is tiredness or weakness that does not go away with rest.",
  home_tips=["Keep regular sleep and wake times.", "Eat balanced meals.", "Do regular gentle activity.", "Limit alcohol and late caffeine.", "Find ways to manage stress."],
  emergency_signs=["Tiredness with chest pain.", "Fainting or severe breathlessness."],
  see_doctor_if=["Tiredness lasts more than a couple of weeks or is getting worse.", "There is weight loss without trying, or fever.", "There is shortness of breath or low mood."]),
 "medlineplus-dizziness": dict(
  short="Dizziness is feeling lightheaded, unsteady or faint.",
  home_tips=["Sit or lie down when dizzy.", "Get up slowly.", "Drink enough fluids.", "Avoid driving or climbing while it lasts."],
  emergency_signs=["Dizziness with chest pain or a severe headache.", "Fainting, trouble speaking, weakness or numbness.", "Vision changes, or dizziness after a head injury."],
  see_doctor_if=["Dizziness keeps returning or lasts a long time.", "It affects daily activities."]),
 "nhs-back-pain": dict(
  short="Back pain is very common and often improves within a few weeks.",
  home_tips=["Stay gently active and avoid long bed rest.", "Gentle stretching and heat may ease it.", "Change position often.", "Ask a pharmacist about pain relief options."],
  emergency_signs=["Numbness around the genitals or buttocks.", "Loss of bladder or bowel control.", "Weakness in the legs or a high fever.", "Back pain after a serious fall or injury."],
  see_doctor_if=["The pain is severe or getting worse.", "It lasts more than a few weeks.", "It spreads down the leg."]),
 "medlineplus-abdominal-pain": dict(
  short="Belly pain can be sharp, dull, crampy or constant.",
  home_tips=["Rest and sip fluids.", "Eat small bland meals if hungry.", "Avoid foods that seem to trigger the pain.", "Note where and when the pain happens."],
  emergency_signs=["Severe or sudden belly pain, or a hard belly.", "Pain with fever or repeated vomiting.", "Blood in vomit or stool.", "Belly pain during pregnancy."],
  see_doctor_if=["The pain keeps returning.", "It lasts more than a few days."]),
 "medlineplus-heartburn": dict(
  short="Heartburn is a burning feeling in the chest or throat, often after eating.",
  home_tips=["Eat smaller meals.", "Avoid foods that trigger it.", "Do not lie down for a few hours after eating.", "Raise the head of the bed.", "Stop smoking and limit alcohol."],
  emergency_signs=["Burning in the chest with sweating or breathlessness.", "Pain spreading to the arm or jaw.", "Feeling faint."],
  see_doctor_if=["Heartburn happens often.", "There is trouble swallowing, vomiting or weight loss.", "Stools are black."]),
 "medlineplus-common-cold": dict(
  short="The common cold is a mild viral infection of the nose and throat.",
  home_tips=["Rest.", "Drink plenty of fluids.", "Use steam or a humidifier if it helps.", "Wash hands often and cover coughs.", "Antibiotics do not work on colds."],
  emergency_signs=["Trouble breathing."],
  see_doctor_if=["Symptoms last more than about ten days.", "Symptoms get worse after improving.", "There is a high fever or severe ear or face pain.", "Babies, older adults and people with long-term conditions need advice sooner."]),
 "medlineplus-rashes": dict(
  short="A rash is a change in the color, feel or texture of the skin.",
  home_tips=["Avoid scratching.", "Keep the area clean and dry.", "Avoid known irritants.", "Wear loose clothing.", "Ask a pharmacist about suitable skin products."],
  emergency_signs=["A rash with trouble breathing.", "Swelling of the face or tongue.", "Fever with a rash that does not fade when pressed.", "A rapidly spreading rash."],
  see_doctor_if=["The rash is painful, blistering or spreading.", "It lasts more than a few days.", "It appears after starting a new medicine."]),
 "nhs-shortness-of-breath": dict(
  short="Breathlessness is feeling short of breath or unable to get enough air.",
  home_tips=["Sit upright and stay as calm as possible while getting advice.", "Slow breathing through pursed lips helps some people."],
  emergency_signs=["Severe breathlessness or breathlessness at rest.", "Blue lips or chest pain.", "Confusion or fainting."],
  see_doctor_if=["Any new, unexplained or worsening breathlessness."]),
 "medlineplus-chest-pain": dict(
  short="Chest pain has many causes, and some of them are serious.",
  home_tips=[],
  emergency_signs=["Chest pressure or squeezing.", "Pain spreading to the arm, jaw or back.", "Sweating, breathlessness, nausea or faintness.", "Call emergency services rather than driving yourself."],
  see_doctor_if=["Any new or unexplained chest pain."]),
 "medlineplus-heart-attack": dict(
  short="Heart attack warning signs include chest pressure, pain spreading to the arm or jaw, breathlessness and cold sweat.",
  home_tips=[],
  emergency_signs=["Call emergency services immediately if these signs appear.", "Do not wait to see if they pass and do not drive yourself."],
  see_doctor_if=[]),
 "medlineplus-stroke": dict(
  short="Stroke warning signs include sudden weakness or numbness on one side, confusion and trouble speaking.",
  home_tips=[],
  emergency_signs=["Call emergency services immediately if these signs appear.", "Note the time the symptoms started."],
  see_doctor_if=[]),
 "nhs-insomnia": dict(
  short="Insomnia means trouble falling asleep, staying asleep or waking too early.",
  home_tips=["Keep regular sleep and wake times.", "Keep the bedroom dark, quiet and cool.", "Avoid caffeine and large meals late in the day.", "Limit screens before bed.", "Get daylight and physical activity."],
  emergency_signs=[],
  see_doctor_if=["Sleep problems last more than a few weeks.", "They affect daytime functioning or mood.", "There is loud snoring with pauses in breathing."]),
 "medlineplus-constipation": dict(
  short="Constipation means passing stools less often than usual, or stools that are hard and difficult to pass.",
  home_tips=["Eat more fiber-rich foods such as fruit, vegetables and whole grains.", "Drink enough fluids.", "Stay physically active.", "Go promptly when the urge comes."],
  emergency_signs=["Severe belly pain or vomiting.", "A swollen belly or blood in the stool."],
  see_doctor_if=["It lasts more than a few weeks.", "It alternates with diarrhea.", "There is unexplained weight loss."]),
}

NHS_COLD = {
 "id": "nhs-common-cold", "topic": "common cold", "title": "Common cold", "organization": "NHS (National Health Service, England)",
 "url": "https://www.nhs.uk/conditions/common-cold/",
 "license_note": "NHS website content is published under the Open Government Licence; check the page's reuse notice. This entry is a short paraphrase with a link, not a copy.",
 "content_basis": "project_paraphrase_unverified",
 "keywords": ["cold", "common cold", "colds", "have a cold", "caught a cold", "honey and lemon"],
 "summary": "A cold is a mild infection of the nose and throat that is usually treated at home. The main symptoms are a blocked or runny nose, a sore throat and a cough.",
 "common_causes": "Colds are spread by germs from coughs and sneezes, which can live on hands and surfaces.",
 "self_care": "Rest, drink plenty of fluids to avoid dehydration, and have a hot lemon and honey drink to soothe a sore throat. Gargling with warm salty water can also soothe a sore throat, but this is not suitable for children. Wash hands often and use tissues when coughing or sneezing.",
 "seek_care": "See a pharmacist or doctor if symptoms last more than three weeks, if you have a high temperature that does not come down, or if you feel very unwell. Get urgent help for trouble breathing or chest pain.",
 "short": "A cold is a mild infection of the nose and throat that is usually treated at home.",
 "home_tips": ["Get plenty of rest.", "Drink lots of fluids to avoid dehydration.", "Have a hot lemon and honey drink to soothe a sore throat or cough.", "Never give honey to babies under 12 months old.", "Gargle with warm salty water for a sore throat (not for children).", "Wash hands often and use tissues when coughing or sneezing."],
 "emergency_signs": ["Trouble breathing or chest pain."],
 "see_doctor_if": ["Symptoms last more than three weeks.", "A high temperature does not come down.", "Feeling very unwell or much worse."],
 "last_checked_by_maintainer": None,
}

d = json.loads(P.read_text(encoding="utf-8"))
ids = {e["id"] for e in d["entries"]}
for e in d["entries"]:
    e.update(SIMPLE[e["id"]])
if "nhs-common-cold" not in ids:
    d["entries"].append(NHS_COLD)
d["meta"]["count"] = len(d["entries"])
d["meta"]["version"] = "1.1"
d["meta"]["simple_fields"] = ("short, home_tips, emergency_signs and see_doctor_if are plain-language, one-sentence-per-item "
                               "paraphrases used by the simple note. They are as unverified as the rest of each entry until a "
                               "reviewer compares them with the linked page.")
P.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("entries:", len(d["entries"]))
