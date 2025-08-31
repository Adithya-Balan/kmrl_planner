# planner/services/pipeline.py
from planner.models import Trainset, PipelineRun
from planner.ml.model import load_model, predict_risk_proba, get_feature_importance
from planner.services.optimizer import select_trains_or_tools
from django.utils import timezone
import pandas as pd
import numpy as np

# Global model cache
MODEL = None
SCALER = None

def run_full_pipeline(num_to_select=8, use_shap=False):
    """
    Enhanced AI-driven train induction planning pipeline
    """
    global MODEL, SCALER
    if MODEL is None or SCALER is None:
        MODEL, SCALER = load_model()

    now = timezone.now()
    trains = Trainset.objects.all()
    
    if not trains.exists():
        return {"error": "No trains found in database. Please add train data first."}
    
    # Collect data from all 6 sources
    rows = []
    for t in trains:
        # 1. Job Cards (Maximo data)
        job_open = t.jobcards.filter(open=True).exists()
        
        # 2. Fitness Certificates 
        fitness_ok = t.fitness.filter(
            valid_from__lte=now, 
            valid_until__gte=now
        ).exists()
        
        # 3. Branding Contracts
        br = t.branding.first()
        required_h = br.required_hours if br else 0
        achieved_h = br.achieved_hours if br else 0
        branding_need = max(0, required_h - achieved_h)
        
        # 4. Mileage Records
        latest_mileage_entry = t.mileages.order_by('-date').first()
        mileage = latest_mileage_entry.km if latest_mileage_entry else 145.0  # Default average
        
        # 5. Cleaning Slots
        cleaning_avail = t.cleaning.filter(available=True).exists()
        
        # 6. Stabling Positions
        stabling = t.stabling.first()
        stabling_distance = stabling.distance_m if stabling else 100.0  # Default distance
        
        rows.append({
            "train_id": t.train_id,
            "job_open": int(job_open),
            "fitness_ok": int(fitness_ok),
            "branding_need": branding_need,
            "mileage": mileage,
            "cleaning_avail": int(cleaning_avail),
            "stabling_distance": float(stabling_distance),
            "train_obj": t
        })

    df = pd.DataFrame(rows)
    if df.empty:
        return {"error": "No train data collected"}

    # Apply business rules for eligibility
    df['eligible'] = ((df['job_open'] == 0) & (df['fitness_ok'] == 1))
    
    # Collect conflicts
    conflicts = []
    for _, r in df.iterrows():
        if r['job_open'] == 1:
            conflicts.append({
                "train_id": r['train_id'], 
                "type": "open_jobcard", 
                "msg": "Open job-card in Maximo - requires maintenance"
            })
        if r['fitness_ok'] == 0:
            conflicts.append({
                "train_id": r['train_id'], 
                "type": "missing_fitness", 
                "msg": "Missing or expired fitness certificate"
            })

    # AI Risk Assessment
    features = df[["job_open","fitness_ok","mileage","branding_need","cleaning_avail","stabling_distance"]]
    risk_probs = predict_risk_proba(MODEL, SCALER, features)
    df['risk_prob'] = risk_probs

    # Enhanced scoring algorithm
    avg_mileage = df.loc[df['eligible'], 'mileage'].mean() if not df.loc[df['eligible'], :].empty else df['mileage'].mean()
    avg_mileage = max(avg_mileage, 1.0)
    
    base_scores = []
    explanations = []
    
    for idx, r in df.iterrows():
        if not r['eligible']:
            base_scores.append(-9999.0)
            explanations.append("❌ Excluded by safety rules")
            continue
            
        # Start with base score
        score = 100.0
        explanation_parts = []
        
        # 1. Branding Priority (contract fulfillment)
        branding_bonus = min(r['branding_need'], 50) * 1.5  
        score += branding_bonus
        if branding_bonus > 0:
            explanation_parts.append(f"Branding +{branding_bonus:.1f}")
        
        # 2. Mileage Balancing (wear equalization)
        mileage_dev = abs(r['mileage'] - avg_mileage)
        mileage_penalty = (mileage_dev / avg_mileage) * 25.0
        score -= mileage_penalty
        explanation_parts.append(f"Mileage Bal -{mileage_penalty:.1f}")
        
        # 3. Cleaning Availability
        cleaning_bonus = 15.0 if r['cleaning_avail'] == 1 else 0.0
        score += cleaning_bonus
        if cleaning_bonus > 0:
            explanation_parts.append(f"Cleaning +{cleaning_bonus:.1f}")
        
        # 4. Stabling Geometry (minimize shunting)
        stabling_penalty = (r['stabling_distance'] / 100.0) * 12.0
        score -= stabling_penalty
        explanation_parts.append(f"Position -{stabling_penalty:.1f}")
        
        # 5. AI Risk Assessment (ML prediction)
        risk_penalty = r['risk_prob'] * 75.0  # Heavy penalty for high risk
        score -= risk_penalty
        explanation_parts.append(f"AI Risk -{risk_penalty:.1f}")
        
        # 6. Priority bonuses for high-demand scenarios
        if r['branding_need'] > 40:
            priority_bonus = 20.0
            score += priority_bonus
            explanation_parts.append(f"Priority +{priority_bonus:.1f}")
        
        base_scores.append(score)
        explanations.append(" | ".join(explanation_parts))

    df['base_score'] = base_scores
    df['explanation'] = explanations

    # Prepare candidates for optimization
    candidates = df[df['eligible']].to_dict(orient='records')
    candidate_list = []
    for c in candidates:
        candidate_list.append({
            'train_id': c['train_id'],
            'base_score': float(c['base_score']),
            'risk_prob': float(c['risk_prob']),
            'stabling_distance': float(c['stabling_distance']),
            'branding_need': int(c['branding_need']),
            'mileage': float(c['mileage']),
            'explanation': c['explanation']
        })

    # Multi-objective optimization
    selected_ids = select_trains_or_tools(candidate_list, num_to_select)

    # Create ranked results
    selected_set = set(selected_ids)
    selected_rows = [ {**c, "selected": True} for c in candidate_list if c['train_id'] in selected_set ]
    selected_rows = sorted(selected_rows, key=lambda x: x['base_score'], reverse=True)
    
    remaining = [ {**c, "selected": False} for c in candidate_list if c['train_id'] not in selected_set ]
    remaining = sorted(remaining, key=lambda x: x['base_score'], reverse=True)

    excluded = []
    for _, r in df[~df['eligible']].iterrows():
        excluded.append({
            "train_id": r['train_id'], 
            "selected": False, 
            "base_score": r['base_score'], 
            "risk_prob": r['risk_prob'],
            "explanation": r['explanation']
        })

    ranked = selected_rows + remaining + excluded

    # Generate comprehensive report
    feature_importance = get_feature_importance(MODEL)
    
    report = {
        "timestamp": str(timezone.now()),
        "num_trains_total": len(df),
        "num_candidates": len(candidate_list),
        "num_selected": len(selected_rows),
        "conflicts": conflicts,
        "ranked": ranked,
        "ai_insights": {
            "avg_risk_score": float(np.mean(risk_probs)),
            "high_risk_trains": int(np.sum(risk_probs > 0.7)),
            "feature_importance": feature_importance,
            "model_confidence": "High" if len(candidate_list) > 0 else "Low"
        },
        "optimization_summary": {
            "algorithm": "Multi-objective Integer Programming + AI Risk Assessment",
            "factors_considered": [
                "Business Rules (Safety First)",
                "AI Risk Prediction", 
                "Branding Contract Fulfillment",
                "Mileage Balancing",
                "Cleaning Availability", 
                "Stabling Optimization"
            ]
        }
    }
    
    # Persist pipeline run
    pr = PipelineRun.objects.create(
        parameters={"num_to_select": num_to_select, "use_ai": True}, 
        result=report,
        notes=f"AI-driven analysis completed. Selected {len(selected_rows)} trains for revenue service."
    )
    
    return report
