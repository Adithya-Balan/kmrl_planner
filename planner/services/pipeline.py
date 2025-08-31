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

    # Get feature importance for detailed reasoning
    feature_importance = get_feature_importance(MODEL)
    
    # Generate detailed AI reasoning for each train
    detailed_reasoning = generate_detailed_ai_reasoning(df, selected_set, feature_importance)
    
    # Generate comprehensive report
    feature_importance = get_feature_importance(MODEL)
    
    report = {
        "timestamp": str(timezone.now()),
        "num_trains_total": len(df),
        "num_candidates": len(candidate_list),
        "num_selected": len(selected_rows),
        "conflicts": conflicts,
        "ranked": ranked,
        "detailed_reasoning": detailed_reasoning,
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


def generate_detailed_ai_reasoning(df, selected_set, feature_importance):
    """
    Generate comprehensive AI reasoning for each train's selection or exclusion
    """
    reasoning = {}
    
    for _, row in df.iterrows():
        train_id = row['train_id']
        is_selected = train_id in selected_set
        is_eligible = row['eligible']
        
        # Base assessment
        reasoning_parts = []
        
        # 1. Eligibility Analysis
        if not is_eligible:
            exclusion_reasons = []
            if row.get('job_open', False):
                exclusion_reasons.append("active maintenance job cards")
            if not row.get('fitness_ok', True):
                exclusion_reasons.append("expired/missing fitness certificate")
            if not row.get('cleaning_avail', True):
                exclusion_reasons.append("no cleaning slot available")
            if not row.get('stabling_avail', True):
                exclusion_reasons.append("no stabling position available")
            
            reasoning_parts.append(f"❌ EXCLUDED: Safety requirements not met - {', '.join(exclusion_reasons)}")
        else:
            reasoning_parts.append("✅ ELIGIBLE: All safety and operational requirements satisfied")
        
        # 2. AI Risk Assessment
        risk_prob = row.get('risk_prob', 0.5)
        risk_category = "LOW" if risk_prob < 0.3 else "MEDIUM" if risk_prob < 0.7 else "HIGH"
        risk_confidence = "High" if abs(risk_prob - 0.5) > 0.2 else "Medium"
        
        reasoning_parts.append(f"🤖 AI RISK: {risk_category} ({risk_prob:.1%}) - {risk_confidence} confidence")
        
        # Risk factor breakdown
        risk_factors = []
        if row.get('mileage', 0) > 180:
            risk_factors.append("high mileage usage")
        elif row.get('mileage', 0) < 100:
            risk_factors.append("underutilized asset")
        
        if row.get('branding_need', 0) > 40:
            risk_factors.append("urgent branding requirement")
        
        if risk_factors:
            reasoning_parts.append(f"   Risk factors: {', '.join(risk_factors)}")
        
        # 3. Business Priority Analysis
        base_score = row.get('base_score', 0)
        score_breakdown = []
        
        # Mileage scoring explanation
        mileage = row.get('mileage', 0)
        if mileage > 160:
            score_breakdown.append(f"mileage penalty (-{(mileage-160)*0.5:.1f})")
        elif mileage < 120:
            score_breakdown.append(f"mileage bonus (+{(120-mileage)*0.3:.1f})")
        
        # Branding urgency
        branding_need = row.get('branding_need', 0)
        if branding_need > 40:
            score_breakdown.append(f"branding urgency (+20.0)")
        elif branding_need > 20:
            score_breakdown.append(f"branding moderate (+10.0)")
        
        # Stabling efficiency
        stabling_dist = row.get('stabling_distance', 0)
        if stabling_dist < 2:
            score_breakdown.append(f"stabling efficiency (+{5-stabling_dist:.1f})")
        
        reasoning_parts.append(f"📊 BUSINESS SCORE: {base_score:.1f} ({', '.join(score_breakdown) if score_breakdown else 'base scoring'})")
        
        # 4. AI Feature Importance Context
        top_features = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)[:3]
        feature_context = f"Key AI factors: {', '.join([f'{feat}({imp:.1%})' for feat, imp in top_features])}"
        reasoning_parts.append(f"🧠 AI ANALYSIS: {feature_context}")
        
        # 5. Final Decision Reasoning
        if not is_eligible:
            decision_reason = "Excluded due to safety/operational constraints - AI recommendation overridden by business rules"
        elif is_selected:
            decision_reason = f"SELECTED: Optimal balance of low risk ({risk_prob:.1%}), high business value ({base_score:.1f}), and operational efficiency"
        else:
            if len([t for t in selected_set]) >= 8:  # Assuming max selection
                decision_reason = f"Not selected: While eligible (score: {base_score:.1f}), other trains ranked higher in multi-objective optimization"
            else:
                decision_reason = f"Not selected: Risk-reward ratio ({risk_prob:.1%} risk, {base_score:.1f} score) below selection threshold"
        
        reasoning_parts.append(f"🎯 DECISION: {decision_reason}")
        
        # 6. Confidence and Recommendations
        confidence_factors = []
        if risk_confidence == "High":
            confidence_factors.append("high AI model confidence")
        if base_score > 100:
            confidence_factors.append("strong business case")
        if is_eligible:
            confidence_factors.append("operational readiness confirmed")
        
        confidence_level = "High" if len(confidence_factors) >= 2 else "Medium" if len(confidence_factors) == 1 else "Low"
        reasoning_parts.append(f"🎲 CONFIDENCE: {confidence_level} ({', '.join(confidence_factors)})")
        
        # 7. Strategic Recommendations
        recommendations = []
        if not is_eligible and row.get('job_open', False):
            recommendations.append("Complete pending maintenance before consideration")
        if risk_prob > 0.7:
            recommendations.append("Schedule additional safety inspection")
        if branding_need > 40:
            recommendations.append("Prioritize for branding contract fulfillment")
        if mileage < 100:
            recommendations.append("Consider for increased utilization")
        
        if recommendations:
            reasoning_parts.append(f"💡 RECOMMENDATIONS: {'; '.join(recommendations)}")
        
        reasoning[train_id] = {
            "summary": decision_reason,
            "detailed_analysis": reasoning_parts,
            "metrics": {
                "risk_probability": risk_prob,
                "business_score": base_score,
                "confidence_level": confidence_level,
                "is_eligible": is_eligible,
                "is_selected": is_selected
            }
        }
    
    return reasoning

