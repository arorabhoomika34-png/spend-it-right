"""Decision engine: scores creators and allocates campaign budget."""
from services.auditor import auditor_decision, calculate_dynamic_brand_fit
from services.store import Store
from services.trends import run_trend_scout

BRAND_MULTIPLIER = {"Strong": 1.00, "Moderate": 0.70, "Weak": 0.35}
RISK_MULTIPLIER = {"Low": 1.00, "Medium": 0.80, "High": 0.40}

METHODOLOGY = {
    "performance_model": "Influencer Intel V2 - trained Random Forest",
    "prediction_target": "Future creator post views",
    "prediction_interval": "Calibrated 80% interval",
    "brand_fit": "Dynamic TF-IDF similarity to manager campaign goal",
    "review_risk": "Historical unusual-pattern detection",
    "allocation": "Campaign-adjusted value-per-rupee heuristic",
    "creator_prices": "Simulated for prototype",
}

def _weights(preference):
    if preference == "safer":
        return 0.45, 0.55, {"Low": 1.0, "Medium": 0.55, "High": 0.0}, BRAND_MULTIPLIER
    if preference == "reach":
        return 0.90, 0.10, RISK_MULTIPLIER, {"Strong": 1.0, "Moderate": 0.82, "Weak": 0.55}
    if preference == "fit":
        return 0.65, 0.35, RISK_MULTIPLIER, {"Strong": 1.15, "Moderate": 0.55, "Weak": 0.18}
    return 0.70, 0.30, RISK_MULTIPLIER, BRAND_MULTIPLIER

def score_creators(store: Store, goal: str, preference="balanced"):
    dynamic_fit = calculate_dynamic_brand_fit(store, goal)
    working = store.candidate_table.drop(columns=["fit_percentile", "brand_fit"], errors="ignore").copy()
    working = working.merge(dynamic_fit[["channel_id", "brand_similarity", "fit_percentile", "brand_fit"]], on="channel_id", how="left")
    working["auditor_decision"] = working.apply(auditor_decision, axis=1)

    # Each planning mode has a genuinely different candidate policy, not just cosmetic weights.
    if preference == "fit":
        eligible = working[(working["review_risk"] != "High") & (working["brand_fit"] == "Strong")].copy()
    elif preference == "safer":
        eligible = working[working["review_risk"] == "Low"].copy()
        # Prefer creators whose conservative lower bound is meaningful relative to the point forecast.
        eligible["downside_ratio"] = eligible["views_low_80"] / eligible["expected_views"].clip(lower=1)
        cutoff = eligible["downside_ratio"].quantile(0.70)
        eligible = eligible[eligible["downside_ratio"] >= cutoff].copy()
    elif preference == "reach":
        # Reach-first may consider medium review-risk creators, but never auto-select High risk.
        eligible = working[working["review_risk"] != "High"].copy()
    else:
        eligible = working[working["review_risk"] != "High"].copy()

    expected_w, low_w, risk_mult, brand_mult = _weights(preference)
    eligible["brand_multiplier"] = eligible["brand_fit"].map(brand_mult).fillna(0.35)
    eligible["risk_multiplier"] = eligible["review_risk"].map(risk_mult).fillna(0.40)
    eligible["risk_adjusted_views"] = expected_w * eligible["expected_views"] + low_w * eligible["views_low_80"]
    eligible["adjusted_value"] = eligible["risk_adjusted_views"] * eligible["brand_multiplier"] * eligible["risk_multiplier"]
    eligible["value_per_rupee"] = eligible["adjusted_value"] / eligible["simulated_price"]

    # Reach-first explicitly ranks on reach efficiency; safer explicitly rewards downside protection.
    if preference == "reach":
        eligible["decision_score"] = (eligible["expected_views"] / eligible["simulated_price"]) * eligible["brand_multiplier"]
        return eligible.sort_values(["decision_score", "expected_views"], ascending=False)
    if preference == "safer":
        eligible["decision_score"] = (eligible["views_low_80"] / eligible["simulated_price"]) * eligible["brand_multiplier"]
        return eligible.sort_values(["decision_score", "views_low_80"], ascending=False)
    if preference == "fit":
        eligible["decision_score"] = eligible["fit_percentile"] * 0.55 + eligible["value_per_rupee"].rank(pct=True) * 45
        return eligible.sort_values(["decision_score", "fit_percentile"], ascending=False)
    return eligible.sort_values("value_per_rupee", ascending=False)

def allocate(eligible, budget: float, max_creators: int):
    selected, total_spend = [], 0.0
    for idx, row in eligible.iterrows():
        price = float(row["simulated_price"])
        if total_spend + price <= budget and len(selected) < max_creators:
            selected.append(idx); total_spend += price
        if len(selected) >= max_creators: break
    return eligible.loc[selected].copy()

def _creator(row):
    return {"channel_id":str(row["channel_id"]),"creator_name":str(row["creator_name"]),"category":str(row["category"]),"simulated_price":round(float(row["simulated_price"])),"expected_views":round(float(row["expected_views"])),"views_low_80":round(float(row["views_low_80"])),"views_high_80":round(float(row["views_high_80"])),"brand_fit":str(row["brand_fit"]),"fit_percentile":round(float(row["fit_percentile"]),1),"review_risk":str(row["review_risk"]),"auditor_decision":str(row["auditor_decision"]),"value_per_rupee":round(float(row["value_per_rupee"]),3)}

def _excluded_creator(row):
    if row["brand_fit"] == "Weak": reason="This creator has relatively weak content fit for the current campaign."
    elif row["review_risk"] == "Medium": reason="This creator has good campaign potential, but Campaign Auditor found a historical pattern worth reviewing."
    else: reason="This creator was a viable candidate, but the selected portfolio offered better campaign-adjusted value within the budget."
    return {"channel_id":str(row["channel_id"]),"creator_name":str(row["creator_name"]),"category":str(row["category"]),"simulated_price":round(float(row["simulated_price"])),"expected_views":round(float(row["expected_views"])),"brand_fit":str(row["brand_fit"]),"review_risk":str(row["review_risk"]),"reason":reason}

def build_plan(store: Store, goal: str, budget: float, max_creators: int, preference="balanced"):
    trend_result = run_trend_scout(store, goal)
    eligible = score_creators(store, goal, preference)
    plan = allocate(eligible, budget, max_creators)
    selected_ids=set(plan["channel_id"].astype(str))
    excluded=eligible[~eligible["channel_id"].astype(str).isin(selected_ids)].sort_values("value_per_rupee",ascending=False)
    total_spend=float(plan["simulated_price"].sum()); expected_total_views=float(plan["expected_views"].sum())
    return {"campaign_goal":goal,"preference":preference,"budget":round(budget),"total_spend":round(total_spend),"budget_remaining":round(budget-total_spend),"creators_selected":len(plan),"expected_total_views":round(expected_total_views),"creators":[_creator(r) for _,r in plan.iterrows()],"excluded_creators":[_excluded_creator(r) for _,r in excluded.head(50).iterrows()],"trend_scout":trend_result,"methodology":dict(METHODOLOGY)}
