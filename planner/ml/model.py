# planner/ml/model.py
import os, joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report
import warnings
warnings.filterwarnings('ignore')

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "risk_model.joblib")
SCALER_PATH = os.path.join(os.path.dirname(__file__), "..", "models", "scaler.joblib")

def make_synthetic_history(n=2000, seed=42):
    """Generate synthetic training data based on KMRL operational patterns"""
    rng = np.random.RandomState(seed)
    
    # Base features from 6 data sources
    job_open = rng.binomial(1, 0.12, size=n)  # 12% trains have open job cards
    fitness_ok = rng.binomial(1, 0.94, size=n)  # 94% have valid fitness
    mileage = rng.normal(145, 25, size=n).clip(80, 250)  # Daily mileage
    branding_need = rng.poisson(35, size=n).clip(0, 200)  # Hours needed
    cleaning_avail = rng.binomial(1, 0.75, size=n)  # 75% cleaning available
    stabling_distance = rng.uniform(40, 230, size=n)  # Distance from exit
    
    # Additional derived features for better prediction
    high_mileage = (mileage > 160).astype(int)
    critical_branding = (branding_need > 50).astype(int)
    poor_position = (stabling_distance > 180).astype(int)
    
    # Risk factors based on KMRL operational experience
    # Higher risk with: open jobs, missing fitness, extreme conditions, poor positioning
    logits = (
        -2.5 +  # Base low risk
        3.8 * job_open +  # Open job cards = high risk
        -3.2 * fitness_ok +  # Missing fitness = high risk
        0.015 * (mileage - 145) +  # Deviation from average mileage
        0.008 * branding_need +  # High branding demand
        -0.6 * cleaning_avail +  # No cleaning = slight risk
        0.012 * stabling_distance +  # Far position = slight risk
        1.2 * high_mileage +  # Very high mileage = risk
        0.8 * critical_branding +  # Critical branding needs
        0.5 * poor_position  # Poor stabling position
    )
    
    # Convert to probability
    prob = 1 / (1 + np.exp(-logits))
    
    # Generate labels: 1 = failure/withdrawal risk within 24h
    label = (rng.rand(n) < prob).astype(int)
    
    df = pd.DataFrame({
        "job_open": job_open,
        "fitness_ok": fitness_ok, 
        "mileage": mileage,
        "branding_need": branding_need,
        "cleaning_avail": cleaning_avail,
        "stabling_distance": stabling_distance,
        "high_mileage": high_mileage,
        "critical_branding": critical_branding,
        "poor_position": poor_position,
        "label": label
    })
    
    return df

def train_enhanced_model():
    """Train an enhanced ML model with feature engineering"""
    print("Training enhanced AI model for KMRL risk prediction...")
    
    # Generate synthetic data
    df = make_synthetic_history(3000)
    
    # Feature columns
    feature_cols = [
        "job_open", "fitness_ok", "mileage", "branding_need", 
        "cleaning_avail", "stabling_distance", "high_mileage",
        "critical_branding", "poor_position"
    ]
    
    X = df[feature_cols]
    y = df["label"]
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train enhanced Random Forest
    clf = RandomForestClassifier(
        n_estimators=200,
        max_depth=10,
        min_samples_split=10,
        min_samples_leaf=5,
        random_state=42,
        class_weight='balanced'
    )
    
    clf.fit(X_train_scaled, y_train)
    
    # Evaluate model
    train_score = clf.score(X_train_scaled, y_train)
    test_score = clf.score(X_test_scaled, y_test)
    
    print(f"Model Training Accuracy: {train_score:.3f}")
    print(f"Model Test Accuracy: {test_score:.3f}")
    
    # Feature importance
    importance = clf.feature_importances_
    for i, col in enumerate(feature_cols):
        print(f"Feature '{col}': {importance[i]:.3f}")
    
    # Save model and scaler
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump(clf, MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)
    
    print(f"Enhanced model saved to {MODEL_PATH}")
    print(f"Scaler saved to {SCALER_PATH}")
    
    return clf, scaler

def load_model():
    """Load trained model and scaler"""
    if not os.path.exists(MODEL_PATH) or not os.path.exists(SCALER_PATH):
        print("Model not found. Training new enhanced model...")
        return train_enhanced_model()
    
    model = joblib.load(MODEL_PATH)
    scaler = joblib.load(SCALER_PATH)
    return model, scaler

def predict_risk_proba(model, scaler, df_features):
    """
    Predict risk probabilities with enhanced features
    df_features: DataFrame with columns: job_open, fitness_ok, mileage, 
                branding_need, cleaning_avail, stabling_distance
    """
    # Create enhanced features
    df_enhanced = df_features.copy()
    df_enhanced['high_mileage'] = (df_enhanced['mileage'] > 160).astype(int)
    df_enhanced['critical_branding'] = (df_enhanced['branding_need'] > 50).astype(int)
    df_enhanced['poor_position'] = (df_enhanced['stabling_distance'] > 180).astype(int)
    
    # Ensure correct column order
    feature_cols = [
        "job_open", "fitness_ok", "mileage", "branding_need", 
        "cleaning_avail", "stabling_distance", "high_mileage",
        "critical_branding", "poor_position"
    ]
    
    X = df_enhanced[feature_cols]
    X_scaled = scaler.transform(X)
    
    # Get risk probabilities
    probs = model.predict_proba(X_scaled)[:, 1]
    return probs

def get_feature_importance(model):
    """Get feature importance for explainability"""
    feature_cols = [
        "job_open", "fitness_ok", "mileage", "branding_need", 
        "cleaning_avail", "stabling_distance", "high_mileage",
        "critical_branding", "poor_position"
    ]
    
    importance = model.feature_importances_
    return dict(zip(feature_cols, importance))

# Train model on first import
if __name__ == "__main__":
    train_enhanced_model()
