import pandas as pd
import numpy as np
import joblib
import os
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, VotingClassifier
from sklearn.svm import SVC
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import cross_val_score

def train_and_save():
    try:
        df = pd.read_csv('data/dataset.csv')
        desc = pd.read_csv('data/symptom_Description.csv')
        prec = pd.read_csv('data/symptom_precaution.csv')
        sev = pd.read_csv('data/Symptom-severity.csv')
        print(f"Loaded dataset: {len(df)} rows, {df['Disease'].nunique()} unique diseases")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        return

    # Clean and extract all unique symptoms
    all_symptoms_raw = df.iloc[:, 1:].values.flatten()
    cleaned_symptoms = set()
    for s in all_symptoms_raw:
        if pd.notna(s) and str(s).strip():
            cleaned = str(s).strip().replace(' ', '_').lower()
            cleaned_symptoms.add(cleaned)
    
    unique_symptoms = sorted(list(cleaned_symptoms))
    print(f"Total unique symptoms: {len(unique_symptoms)}")

    # Build feature matrix
    X = pd.DataFrame(0, index=np.arange(len(df)), columns=unique_symptoms)
    for i in range(len(df)):
        row_symptoms = df.iloc[i, 1:].dropna().values
        for s in row_symptoms:
            cleaned = str(s).strip().replace(' ', '_').lower()
            if cleaned in unique_symptoms:
                X.loc[i, cleaned] = 1
    
    y = df['Disease'].str.strip()
    print(f"Training matrix: {X.shape}")
    print(f"Diseases: {sorted(y.unique())}")

    # Ensemble model for higher accuracy
    rf = RandomForestClassifier(n_estimators=200, random_state=42, max_depth=None, min_samples_split=2)
    gb = GradientBoostingClassifier(n_estimators=100, random_state=42)
    
    # Use voting classifier for better accuracy
    ensemble = VotingClassifier(
        estimators=[('rf', rf), ('gb', gb)],
        voting='soft'
    )
    
    print("Training ensemble model...")
    ensemble.fit(X, y)
    
    # Cross-validation score
    try:
        scores = cross_val_score(ensemble, X, y, cv=3, scoring='accuracy')
        print(f"Cross-validation accuracy: {scores.mean():.3f} (+/- {scores.std():.3f})")
    except Exception as e:
        print(f"CV skipped: {e}")

    # Prepare metadata
    desc.columns = desc.columns.str.strip()
    desc['Disease'] = desc['Disease'].str.strip()
    desc_dict = desc.set_index('Disease')['Description'].to_dict()
    
    prec_dict = {}
    prec.columns = prec.columns.str.strip()
    for _, row in prec.iterrows():
        d_name = str(row['Disease']).strip()
        p_list = [str(row[c]).strip() for c in prec.columns[1:] if pd.notna(row[c]) and str(row[c]).strip()]
        prec_dict[d_name] = p_list

    sev['Symptom'] = sev['Symptom'].str.strip().str.replace(' ', '_').str.lower()
    # Remove duplicates - keep higher weight
    sev = sev.sort_values('weight', ascending=False).drop_duplicates(subset=['Symptom'])
    severity_dict = sev.set_index('Symptom')['weight'].to_dict()

    joblib.dump({'model': ensemble, 'symptoms': unique_symptoms}, 'trained_model.joblib')
    joblib.dump({
        'descriptions': desc_dict,
        'precautions': prec_dict,
        'severity': severity_dict
    }, 'metadata.joblib')
    
    print(f"\nSUCCESS! Model saved.")
    print(f"Diseases in model: {sorted(y.unique())}")

if __name__ == "__main__":
    train_and_save()
