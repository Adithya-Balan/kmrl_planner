# planner/services/optimizer.py
from ortools.sat.python import cp_model

def select_trains_or_tools(candidate_list, k):
    """
    candidate_list: list of dicts, each with keys:
      'train_id', 'base_score', 'risk_prob', 'stabling_distance', 'mileage'
    k: number to select for revenue service
    Returns: list of selected train_ids in order of solver weight
    """
    model = cp_model.CpModel()
    n = len(candidate_list)
    x = [model.NewBoolVar(f"x_{i}") for i in range(n)]

    # Constraint: select at most k
    model.Add(sum(x) <= k)

    # Convert float scores to integer scaled weights
    # weight = round(base_score*100) - round(risk_prob*1000) - stabling*50 + branding*100 etc.
    weights = []
    for c in candidate_list:
        w = int(round(c.get('base_score', 0) * 100))
        w -= int(round(c.get('risk_prob', 0) * 1000))   # penalize risk heavily
        w -= int(round(c.get('stabling_distance', 0) * 50))
        # add branding need as bonus
        w += int(round(c.get('branding_need', 0) * 100))
        weights.append(w)

    model.Maximize(sum(weights[i] * x[i] for i in range(n)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5  # keep it fast for hackathon
    result = solver.Solve(model)
    selected = []
    if result in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for i in range(n):
            if solver.Value(x[i]) == 1:
                selected.append((i, weights[i]))
    # sort selected by descending weight
    selected.sort(key=lambda t: t[1], reverse=True)
    selected_ids = [candidate_list[i]['train_id'] for i,_ in selected]
    return selected_ids
