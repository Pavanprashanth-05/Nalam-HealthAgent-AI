import os, joblib, pandas as pd, numpy as np
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

try:
    from hospitals import hospitals_data
except ImportError:
    hospitals_data = {}

app = Flask(__name__)
app.config['SECRET_KEY'] = 'smart_health_ai_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

DISEASE_SPECIALIST_MAP = {
    'Fungal Infection': 'Dermatologist', 'Allergy': 'Allergist/Immunologist',
    'GERD': 'Gastroenterologist', 'Drug Reaction': 'Allergist/Immunologist',
    'Peptic Ulcer': 'Gastroenterologist', 'AIDS': 'Infectious Disease Specialist',
    'Diabetes': 'Endocrinologist', 'Gastroenteritis': 'Gastroenterologist',
    'Bronchial Asthma': 'Pulmonologist', 'Hypertension': 'Cardiologist',
    'Migraine': 'Neurologist', 'Cervical Spondylosis': 'Orthopedist/Neurologist',
    'Jaundice': 'Hepatologist', 'Malaria': 'Infectious Disease Specialist',
    'Chickenpox': 'Dermatologist', 'Dengue': 'Infectious Disease Specialist',
    'Typhoid': 'Infectious Disease Specialist', 'Hepatitis A': 'Hepatologist',
    'Hepatitis B': 'Hepatologist', 'Hepatitis C': 'Hepatologist',
    'Hepatitis D': 'Hepatologist', 'Hepatitis E': 'Hepatologist',
    'Tuberculosis': 'Pulmonologist', 'Common Cold': 'General Physician',
    'Pneumonia': 'Pulmonologist', 'Piles': 'General Surgeon',
    'Heart Attack': 'Cardiologist', 'Varicose Veins': 'Vascular Surgeon',
    'Hypothyroidism': 'Endocrinologist', 'Hyperthyroidism': 'Endocrinologist',
    'Hypoglycemia': 'Endocrinologist', 'Osteoarthritis': 'Orthopedist',
    'Arthritis': 'Rheumatologist', 'Vertigo': 'ENT Specialist',
    'Acne': 'Dermatologist', 'Urinary Tract Infection': 'Urologist',
    'Psoriasis': 'Dermatologist', 'Impetigo': 'Dermatologist',
    # EYE DISEASES → Ophthalmologist
    'Conjunctivitis': 'Ophthalmologist', 'Dry Eye Syndrome': 'Ophthalmologist',
    'Glaucoma': 'Ophthalmologist', 'Cataract': 'Ophthalmologist',
    'Uveitis': 'Ophthalmologist', 'Eye Stye': 'Ophthalmologist',
    'Diabetic Retinopathy': 'Ophthalmologist',
    # ENT
    'Sinusitis': 'ENT Specialist', 'Tonsillitis': 'ENT Specialist',
    'Otitis Media': 'ENT Specialist',
    # NEUROLOGICAL
    'Meningitis': 'Neurologist', 'Stroke': 'Neurologist',
    # OTHERS
    'Kidney Stones': 'Urologist', 'Appendicitis': 'General Surgeon',
    'Eczema': 'Dermatologist', 'Gout': 'Rheumatologist',
    'Panic Disorder': 'Psychiatrist', 'Anemia': 'Hematologist',
    'Celiac Disease': 'Gastroenterologist', 'Irritable Bowel Syndrome': 'Gastroenterologist',
    'Rosacea': 'Dermatologist', 'Carpal Tunnel Syndrome': 'Orthopedist',
    'Sciatica': 'Orthopedist/Neurologist', 'Chronic Fatigue Syndrome': 'General Physician',
    'Shingles': 'Dermatologist', 'Lyme Disease': 'Infectious Disease Specialist',
    'Measles': 'General Physician', 'Mumps': 'General Physician',
    'Whooping Cough': 'Pulmonologist',
}

EMERGENCY_DISEASES = {'Heart Attack', 'Stroke', 'Meningitis', 'Appendicitis'}

try:
    model_data = joblib.load('trained_model.joblib')
    metadata = joblib.load('metadata.joblib')
    clf = model_data['model']
    symptoms_list = model_data['symptoms']
    descriptions = metadata['descriptions']
    precautions_dict = metadata['precautions']
    severity_dict = metadata['severity']
    print(f"Model loaded: {len(symptoms_list)} symptoms, ready.")
except Exception as e:
    print(f"Model load error: {e}")
    clf, symptoms_list, descriptions, precautions_dict, severity_dict = None, [], {}, {}, {}

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    return render_template('login.html')

@app.route('/login_submit', methods=['POST'])
def login_submit():
    email = request.form.get('email')
    password = request.form.get('password')
    user = User.query.filter_by(email=email).first()
    if user and user.password == password:
        login_user(user)
        return redirect(url_for('index'))
    flash('Invalid credentials', 'danger')
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return redirect(url_for('register'))
        new_user = User(email=email, password=password)
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('index'))
    return render_template('login.html', register=True)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/index')
@login_required
def index():
    sorted_states = sorted(hospitals_data.keys()) if hospitals_data else []
    # Format symptoms for the search UI
    display_symptoms = [s.replace('_', ' ').title() for s in symptoms_list]
    symptom_pairs = list(zip(symptoms_list, display_symptoms))
    return render_template('index.html', symptom_pairs=symptom_pairs, states=sorted_states)

@app.route('/api/symptoms')
@login_required
def api_symptoms():
    query = request.args.get('q', '').lower()
    results = []
    for s in symptoms_list:
        display = s.replace('_', ' ').title()
        if query in s.lower() or query in display.lower():
            results.append({'value': s, 'label': display})
    return jsonify(results[:20])

@app.route('/predict', methods=['POST'])
@login_required
def predict():
    name = request.form.get('name', '')
    age = request.form.get('age', '')
    gender = request.form.get('gender', '')
    state = request.form.get('state', '')
    
    # Collect all selected symptoms
    active = []
    for key in request.form:
        if key.startswith('symptom_') and request.form[key]:
            val = request.form[key].strip().lower().replace(' ', '_')
            if val in symptoms_list and val not in active:
                active.append(val)
    
    if not active:
        flash("Please select at least one symptom!", "warning")
        return redirect(url_for('index'))

    # Build feature vector
    input_vector = pd.DataFrame(0, index=[0], columns=symptoms_list)
    for s in active:
        input_vector.loc[0, s] = 1

    # Get top-3 predictions with probabilities
    try:
        proba = clf.predict_proba(input_vector)[0]
        classes = clf.classes_
        top3_idx = np.argsort(proba)[::-1][:3]
        top3 = [(classes[i], round(proba[i] * 100, 1)) for i in top3_idx if proba[i] > 0.01]
        disease = top3[0][0]
        confidence = top3[0][1]
    except Exception as e:
        disease = clf.predict(input_vector)[0]
        confidence = 85
        top3 = [(disease, confidence)]

    # Severity score
    score = sum([severity_dict.get(s, 2) for s in active])
    
    # Emergency override
    is_emergency = disease in EMERGENCY_DISEASES
    if is_emergency:
        urgency, color = "EMERGENCY", "#7b0000"
    elif score > 13:
        urgency, color = "Critical", "#d90429"
    elif score > 6:
        urgency, color = "Moderate", "#f48c06"
    else:
        urgency, color = "Mild", "#2d6a4f"

    specialist = DISEASE_SPECIALIST_MAP.get(disease, "General Physician")
    state_info = hospitals_data.get(state, {})
    hospitals = state_info.get(specialist, state_info.get("General Physician", []))

    return render_template('result.html',
        name=name, age=age, gender=gender, state=state,
        disease=disease, confidence=confidence,
        description=descriptions.get(disease, "Consult a doctor for accurate diagnosis."),
        precautions=precautions_dict.get(disease, ["Consult a doctor immediately"]),
        urgency=urgency, risk_color=color, score=score,
        symptoms_list=active, top3=top3,
        hospitals=hospitals, specialist=specialist,
        is_emergency=is_emergency,
        date=datetime.now().strftime("%d %B %Y"),
        report_id=f"SHC{datetime.now().strftime('%d%m%H%M%S')}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
