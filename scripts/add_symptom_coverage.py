"""Adds (a) `symptom_keys` to every corpus entry so each recognised symptom maps straight to the right entry, and
(b) new entries for symptoms the app recognises but the library did not cover. All text is short paraphrase of the
linked page, marked unverified until a reviewer checks it. Safe to re-run."""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "data" / "knowledge" / "corpus.json"
NHS = "NHS (National Health Service, England)"
MLP = "MedlinePlus (U.S. National Library of Medicine)"
NHS_LIC = "NHS website content is published under the Open Government Licence; check the page's reuse notice. This entry is a short paraphrase with a link, not a copy."
MLP_LIC = "MedlinePlus text is public domain unless marked otherwise; check the page. This entry is a short paraphrase with a link, not a copy."

KEYS = {
 "medlineplus-headache": ["headache"], "nhs-fever-adults": ["fever"], "medlineplus-cough": ["cough"],
 "nhs-sore-throat": ["sore_throat"], "medlineplus-nausea-vomiting": ["nausea", "vomiting"],
 "medlineplus-diarrhea": ["diarrhea"], "medlineplus-dehydration": ["dehydration"], "medlineplus-fatigue": ["fatigue"],
 "medlineplus-dizziness": ["dizziness"], "nhs-back-pain": ["back_pain"], "medlineplus-abdominal-pain": ["abdominal_pain"],
 "medlineplus-heartburn": ["heartburn"], "medlineplus-common-cold": [], "nhs-common-cold": ["common_cold", "runny_nose"],
 "medlineplus-rashes": ["rash"], "nhs-shortness-of-breath": ["shortness_of_breath"], "medlineplus-chest-pain": ["chest_pain"],
 "medlineplus-heart-attack": [], "medlineplus-stroke": [], "nhs-insomnia": ["insomnia"], "medlineplus-constipation": ["constipation"],
}

# Legacy-CSV symptom names that clearly mean the same thing as an existing entry's topic.
ALIASES = {
 "nhs-fever-adults": "high_fever mild_fever low_fever chills shivering",
 "medlineplus-rashes": "itching skin_rash nodal_skin_eruptions red_spots_over_body dischromic_patches skin_peeling blister red_patches skin_inflammation dry_skin pus_filled_pimples blackheads bumps_on_face yellow_crust_ooze red_sore_around_nose facial_redness bull_eye_rash",
 "nhs-common-cold": "continuous_sneezing congestion nasal_congestion post_nasal_drip thick_nasal_discharge sinus_pressure loss_of_smell",
 "medlineplus-cough": "phlegm mucoid_sputum rusty_sputum blood_in_sputum cough_with_blood severe_cough persistent_cough whooping_sound",
 "nhs-sore-throat": "throat_irritation throat_pain patches_in_throat swollen_tonsils difficulty_swallowing",
 "medlineplus-abdominal-pain": "stomach_pain belly_pain cramping distention_of_abdomen swelling_of_stomach bloating passage_of_gases stomach_bleeding",
 "medlineplus-heartburn": "acidity",
 "medlineplus-diarrhea": "diarrhoea discharge_of_stools",
 "medlineplus-dehydration": "dark_urine sunken_eyes polydipsia",
 "medlineplus-fatigue": "lethargy malaise weakness",
 "medlineplus-dizziness": "spinning_movements spinning_sensation loss_of_balance unsteadiness imbalance",
 "nhs-back-pain": "severe_back_pain lower_back_pain",
 "nhs-shortness-of-breath": "breathlessness wheezing",
 "medlineplus-chest-pain": "chest_tightness",
 "medlineplus-heart-attack": "heart_attack_pain left_arm_pain",
 "medlineplus-stroke": "slurred_speech facial_drooping sudden_weakness weakness_of_one_body_side",
 "medlineplus-headache": "severe_headache throbbing_headache",
 "nhs-joint-pain": "hip_joint_pain swelling_joints severe_joint_pain redness_joint warmth_in_joint movement_stiffness stiffness restriction_of_movement big_toe_pain wrist_pain",
 "nhs-muscle-strain": "leg_pain",
 "nhs-red-eye": "redness_of_eyes eye_redness eye_discharge itchy_eyes pink_eye burning_eyes sandy_feeling_in_eyes watering_from_eyes eye_pain eyelid_swelling tender_eyelid_lump",
 "nhs-earache": "hearing_loss ear_discharge",
 "nhs-insomnia": "sleep_problems",
 "nhs-low-mood": "depression",
}

def new(id_, topic, title, org, url, lic, kw, keys, summary, causes, self_care, seek, short, tips, emerg, see):
    return {"id": id_, "topic": topic, "title": title, "organization": org, "url": url, "license_note": lic,
            "content_basis": "project_paraphrase_unverified", "keywords": kw, "symptom_keys": keys,
            "summary": summary, "common_causes": causes, "self_care": self_care, "seek_care": seek,
            "short": short, "home_tips": tips, "emergency_signs": emerg, "see_doctor_if": see,
            "last_checked_by_maintainer": None}

NEW = [
 new("nhs-earache", "ear pain", "Earache", NHS, "https://www.nhs.uk/symptoms/earache/", NHS_LIC,
     ["ear pain", "earache", "ear ache", "ear", "ears", "pain in ear"], ["ear_pain"],
     "Earache is pain in or around the ear. It is common and is often caused by an infection, earwax or a sore throat.",
     "Earache can come from an ear infection, earwax, a sore throat or a problem with the jaw or teeth.",
     "Place a warm or cold flannel on the ear. Do not put cotton buds or other objects in the ear and do not let water get inside it. A pharmacist can say what can help.",
     "See a doctor if earache lasts more than three days or keeps coming back. Get an urgent appointment if you feel generally unwell, have a very high temperature, or notice swelling around the ear.",
     "Earache is pain in or around the ear, and it is common in both children and adults.",
     ["Place a warm or cold flannel on the ear.", "Do not put cotton buds or other objects in the ear.", "Do not let water get inside the ear.", "Ask a pharmacist what can help, such as ear drops."],
     ["Swelling around the ear.", "A very high temperature, or feeling hot and shivery.", "Feeling generally unwell with the earache."],
     ["Earache lasts more than three days.", "Earache keeps coming back.", "There is hearing loss or fluid coming from the ear.", "A baby or young child has earache."]),
 new("nhs-red-eye", "red or irritated eye", "Red eye", NHS, "https://www.nhs.uk/symptoms/red-eye", NHS_LIC,
     ["eye", "eyes", "eye irritation", "irritated eyes", "red eye", "sore eyes", "itchy eyes", "watery eyes", "gritty eyes", "pink eye", "conjunctivitis", "red eyes"], ["eye_irritation"],
     "A red or irritated eye is often caused by an infection, an allergy or dry eyes, although there are many possible causes.",
     "Common causes include conjunctivitis, dry eyes, an eyelid problem or something in the eye.",
     "Wash hands often and do not rub the eyes. Do not share towels or pillows. A pharmacist can say what can help.",
     "See a doctor or optician if a red eye lasts more than a few days or has sticky discharge. Get urgent help if the eye is painful, if sight changes, or if you wear contact lenses.",
     "A red or irritated eye is often caused by an infection, an allergy or dry eyes.",
     ["Wash hands often, especially after touching the eyes.", "Do not rub the eyes.", "Do not share towels, face cloths or pillows.", "Do not wear contact lenses until the eyes feel better.", "Ask a pharmacist what can help, such as eye drops."],
     ["Any change in sight, such as wavy lines, flashing lights or loss of vision.", "A very painful red eye."],
     ["The eye is painful as well as red, so get checked today.", "A red eye while wearing contact lenses, so get checked today.", "A red eye lasts more than a few days or has sticky discharge.", "A baby or a child under 2 has a red eye."]),
 new("nhs-toothache", "toothache", "Toothache", NHS, "https://www.nhs.uk/conditions/toothache/", NHS_LIC,
     ["toothache", "tooth pain", "tooth ache", "teeth", "tooth", "dental pain", "gum pain"], ["toothache"],
     "Toothache is pain in or around a tooth. A dentist can find the cause and treat it.",
     "Toothache can come from tooth decay, a cracked tooth, gum problems or an infection.",
     "Avoid very hot or cold food and drink, and avoid sugary food. A pharmacist can advise on pain relief while you wait for a dentist.",
     "See a dentist if toothache lasts more than two days or comes with a high temperature, pain when biting, red gums or a bad taste. Get urgent help for swelling of the face or mouth, or trouble breathing or swallowing.",
     "Toothache is pain in or around a tooth, and a dentist can find the cause.",
     ["Avoid very hot or very cold food and drink.", "Avoid sugary food and drink.", "Try not to chew on the sore side.", "Ask a pharmacist about pain relief while waiting for a dentist."],
     ["Swelling of the face or mouth.", "Trouble breathing or swallowing.", "Bleeding that cannot be controlled."],
     ["Toothache lasts more than two days.", "The pain does not ease with pain relief from a pharmacy.", "There is a high temperature, pain when biting, red gums or a bad taste in the mouth."]),
 new("nhs-knee-pain", "knee pain", "Knee pain", NHS, "https://www.nhs.uk/conditions/knee-pain/", NHS_LIC,
     ["knee pain", "knee", "knees", "sore knee", "pain in knee", "knee swelling"], ["knee_pain"],
     "Knee pain is common and often comes from a sprain, strain or overuse. It often improves with simple care at home.",
     "Knee pain can come from an injury, overuse or long-term joint wear.",
     "Rest the knee and keep weight off it. Hold an ice pack wrapped in a towel on the knee for up to 20 minutes at a time. A pharmacist can advise on pain relief.",
     "See a doctor if knee pain does not improve within a few weeks or if the knee locks, painfully clicks or gives way. Get urgent advice if the knee is very painful, cannot take weight, or is hot, red and swollen.",
     "Knee pain is common and often comes from a sprain, strain or overuse.",
     ["Rest and put as little weight on the knee as possible.", "Hold an ice pack wrapped in a towel on the knee for up to 20 minutes at a time.", "Raise the knee on a pillow when resting.", "Ask a pharmacist about pain relief options."],
     ["The knee is very painful or cannot take any weight.", "A hot, red, swollen knee with a high temperature or shivering."],
     ["Knee pain does not improve within a few weeks.", "The knee locks, painfully clicks or gives way."]),
 new("nhs-joint-pain", "joint pain", "Joint pain", NHS, "https://www.nhs.uk/symptoms/joint-pain/", NHS_LIC,
     ["joint pain", "joints", "joint", "sore joints", "stiff joints", "arthritis pain", "pain in joints"], ["joint_pain"],
     "Joint pain can come from an injury or from a longer-lasting problem such as arthritis. Sometimes it goes away without treatment.",
     "Common causes include sprains, strains, overuse and arthritis.",
     "Rest the joint but do not stop moving it completely. Hold an ice pack wrapped in a towel on it for up to 20 minutes at a time. Do not carry anything heavy.",
     "See a doctor if joint pain stops normal activities, affects sleep, keeps coming back, or has not improved after two weeks of home care. Get urgent advice if the joint is swollen and the skin around it feels hot.",
     "Joint pain can come from an injury or from a longer-lasting problem such as arthritis.",
     ["Rest the joint, but do not stop moving it completely.", "Hold an ice pack wrapped in a towel on the joint for up to 20 minutes at a time.", "Do not carry anything heavy.", "Ask a pharmacist or doctor which pain relief is suitable."],
     ["The joint is swollen and the skin around it feels hot.", "A hot, swollen joint with a high temperature or shivering.", "Tingling or numbness around the joint after an injury."],
     ["Joint pain stops normal activities or affects sleep.", "The pain is getting worse or keeps coming back.", "The pain has not improved after two weeks of home care.", "Joints are stiff for more than 30 minutes after waking."]),
 new("nhs-muscle-strain", "muscle pain or strain", "Sprains and strains", NHS, "https://www.nhs.uk/conditions/sprains", NHS_LIC,
     ["muscle pain", "muscle ache", "muscle aches", "body ache", "body pain", "sore muscles", "muscle strain", "pulled muscle", "myalgia", "sprain", "strain"], ["muscle_pain"],
     "Muscle pain often comes from overuse or a strain, and it usually settles with rest and simple care at home.",
     "Muscle pain can come from exercise, a pulled muscle, tension or feeling unwell.",
     "For the first couple of days, rest the area, hold an ice pack wrapped in a towel on it, and raise it if swollen. A pharmacist can advise on pain relief.",
     "Get urgent help if the pain is severe, if the area cannot be moved or take weight, or if there is numbness. See a doctor if the pain does not improve after a few days of home care.",
     "Muscle pain often comes from overuse or a strain and usually settles with simple care.",
     ["Rest the muscle and avoid hard activity for a couple of days.", "Hold an ice pack wrapped in a towel on the sore area for up to 20 minutes at a time.", "Raise the area if it is swollen.", "Return to gentle movement once the worst pain settles.", "Ask a pharmacist about pain relief options."],
     ["Severe pain, or being unable to move the area or put weight on it.", "Numbness or tingling.", "A limb that looks misshapen."],
     ["Pain does not improve after a few days of home care.", "Pain keeps coming back.", "The area becomes red, hot or more swollen."]),
 new("medlineplus-anxiety", "anxiety", "Anxiety", MLP, "https://medlineplus.gov/anxiety.html", MLP_LIC,
     ["anxiety", "anxious", "worry", "worried", "panic", "panic attack", "nervous", "stress", "stressed"], ["anxiety"],
     "Anxiety is a feeling of worry, fear or unease. It is a normal part of life at times, but it can become a problem when it is strong or lasts a long time.",
     "Anxiety can be linked to stress, life events, health worries, caffeine or other conditions.",
     "Slow breathing, regular activity, regular sleep and talking to someone you trust can help. Limit caffeine and alcohol.",
     "See a doctor or mental health professional if worry is hard to control, lasts for weeks, or affects sleep, work or relationships. Seek urgent help for thoughts of harming yourself.",
     "Anxiety is a feeling of worry, fear or unease, and it is a normal part of life at times.",
     ["Breathe slowly and deeply for a few minutes.", "Be active regularly, such as with a walk.", "Limit caffeine and alcohol.", "Keep regular sleep times.", "Talk to someone you trust about the worry."],
     ["Thoughts of harming yourself or ending your life.", "Chest pain or trouble breathing that does not settle."],
     ["Worry is hard to control or lasts for weeks.", "It affects sleep, work or relationships.", "Panic attacks keep happening."]),
 new("nhs-low-mood", "low mood", "Low mood and depression", NHS, "https://www.nhs.uk/conditions/stress-anxiety-depression/low-mood-and-depression/", NHS_LIC,
     ["low mood", "feeling low", "feeling down", "sad", "sadness", "depressed", "down", "unhappy", "no motivation"], ["low_mood"],
     "A low mood can make a person feel sad, anxious, tired or unable to sleep. It often gets better after a few days or weeks.",
     "Low mood can follow stress, loss, poor sleep, illness or life changes.",
     "Talk to someone you trust, keep a regular routine, get outside and be active. Try not to use alcohol, cigarettes or drugs to relieve a low mood.",
     "See a doctor if low mood has lasted more than two weeks, if you are struggling to cope, or if things you try yourself are not helping. Get urgent help for thoughts of harming yourself.",
     "A low mood can bring sadness, tiredness or trouble sleeping, and it often gets better after a few days or weeks.",
     ["Talk to someone you trust about how you feel.", "Keep a regular routine for sleep and meals.", "Get outside and be active, even with a short walk.", "Do small things you used to enjoy.", "Try not to use alcohol, cigarettes or drugs to relieve a low mood."],
     ["Thoughts of harming yourself or ending your life.", "Feeling unable to keep yourself safe.", "Call your local emergency number or a crisis helpline right away."],
     ["Low mood has lasted more than two weeks.", "It is hard to cope day to day.", "Things you try yourself are not helping."]),
]

d = json.loads(P.read_text(encoding="utf-8"))
have = {e["id"] for e in d["entries"]}
for e in NEW:
    if e["id"] not in have:
        d["entries"].append(e)
for e in d["entries"]:
    keys = list(dict.fromkeys(KEYS.get(e["id"], []) + e.get("symptom_keys", []) + ALIASES.get(e["id"], "").split()))
    e["symptom_keys"] = keys
d["meta"]["count"] = len(d["entries"])
d["meta"]["version"] = "1.2"
P.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print("entries:", len(d["entries"]))
