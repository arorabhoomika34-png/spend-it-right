"""Decision engine: an exact budget optimiser over transparent, capped adjustments.

value = expected views x content-match weight x review-risk weight x trend weight
Choose the set with the highest total value within the budget, the creator limit
and a per-creator spending cap.
"""
import numpy as np

from services.auditor import assess, understand
from services.store import alias
from services.trends import run_trend_scout

MATCH_WEIGHT = {"High": 1.0, "Medium": 0.7, "Low": 0.4, "No evidence": 0.2}
RISK_WEIGHT = {"Low": 1.0, "Medium": 0.7, "High": 0.0}   # High is never auto-selected
SPEND_CAP = {"balanced": 0.35, "safer": 0.25, "reach": 0.50, "fit": 0.35}
TREND_MAX = 0.10          # a trend can move a creator's value by at most 10%
FEE_SCENARIOS = 20
STEPS = 500               # budget resolution of the optimiser


def optimise(prices, values, budget, max_items):
    """0/1 knapsack with an item limit. Returns chosen positions."""
    if budget <= 0 or max_items <= 0 or not len(prices):
        return []
    unit = max(budget / STEPS, 1)
    weights = np.ceil(np.asarray(prices) / unit - 1e-9).astype(int)
    capacity = int(budget / unit + 1e-9)
    best = np.zeros((max_items + 1, capacity + 1))
    taken = np.zeros((len(prices), max_items + 1, capacity + 1), dtype=bool)
    for i, (w, v) in enumerate(zip(weights, values)):
        if w > capacity or v <= 0:
            continue
        candidate = best[:-1, :capacity + 1 - w] + v
        better = candidate > best[1:, w:]
        taken[i, 1:, w:] = better
        best[1:, w:] = np.where(better, candidate, best[1:, w:])
    chosen, k, c = [], max_items, capacity
    for i in range(len(prices) - 1, -1, -1):
        if k and taken[i, k, c]:
            chosen.append(i)
            k, c = k - 1, c - weights[i]
    return chosen[::-1]


def score(store, state: dict):
    intent = understand(state["goal"], store.vocabulary, state.get("extra_terms", ()))
    trend = run_trend_scout(store, intent)
    table = store.candidates.copy()
    found = [assess(store.topics.get(k, {}), c, intent)
             for k, c in zip(table.candidate_key, table.category)]
    for field in found[0]:
        table[field] = [f[field] for f in found]

    product_signals = [s for s in trend["signals"] if s["role"] == "product" and s["direction"] != "Stable"]

    def trend_effect(key):
        profile, effect = store.topics.get(key, {}), 0.0
        for s in product_signals:
            sign = 1 if s["direction"] == "Growing" else -1
            effect += sign * s["strength"] * min(profile.get(s["topic"], 0) / 0.3, 1)
        return TREND_MAX * max(-1.0, min(1.0, effect))

    table["trend_effect"] = [trend_effect(k) for k in table.candidate_key]
    table["alias"] = [alias(k) for k in table.candidate_key]
    preference = state["preference"]
    match = table.content_match.map(MATCH_WEIGHT) * np.where(table.category_fit, 1.15, 1.0)
    if preference == "reach":
        match = match ** 0.5
    elif preference == "fit":
        match = match ** 3
    table["value"] = (table.expected_views * match * table.review_risk.map(RISK_WEIGHT).fillna(0)
                      * (1 + table.trend_effect))

    has_evidence = table.content_match.isin(["High", "Medium"])
    relevant = has_evidence | (table.category_fit & (table.content_match == "Low"))
    if preference == "fit":
        relevant = has_evidence
    table["relevant"] = relevant
    table["allowed"] = (relevant & (table.review_risk != "High")
                        & ~table.alias.isin(state["excluded"])
                        & ~table.category.isin(state["excluded_categories"]))
    if preference == "safer":
        table["allowed"] &= table.review_risk == "Low"
    return table, intent, trend


def select(table, state, prices=None):
    prices = table.simulated_price.to_numpy() if prices is None else prices
    budget, preference = state["budget"], state["preference"]
    pinned = [i for i in np.flatnonzero(table.alias.isin(state["pinned"]))
              if table.review_risk.iat[i] != "High"]
    spent = prices[pinned].sum() if pinned else 0
    if spent > budget:            # a smaller budget overrides earlier pins
        pinned, spent = [], 0
    pool = np.flatnonzero(table.allowed.to_numpy() & (prices <= budget * SPEND_CAP[preference]))
    pool = np.setdiff1d(pool, pinned)
    extra = optimise(prices[pool], table.value.to_numpy()[pool], budget - spent,
                     state["max_creators"] - len(pinned))
    return list(pinned) + [int(pool[i]) for i in extra]


def fee_stability(table, state, chosen):
    """Share of redrawn simulated-fee scenarios in which each pick is still chosen."""
    basis = table.simulated_price / table.simulated_cpm
    floor = table.simulated_price.min()
    low, high = table.simulated_cpm.min(), table.simulated_cpm.max()
    rng = np.random.default_rng(0)
    kept = np.zeros(len(table))
    for _ in range(FEE_SCENARIOS):
        prices = np.maximum(floor, np.round(basis * rng.uniform(low, high, len(table)), -3))
        prices = np.where(table.simulated_price <= floor, floor, prices)
        kept[select(table, {**state, "pinned": []}, np.asarray(prices))] += 1
    return {i: int(round(kept[i] / FEE_SCENARIOS * 100)) for i in chosen}


def why_not(table, state, i) -> str:
    row = table.iloc[i]
    cap = SPEND_CAP[state["preference"]] * state["budget"]
    if row.alias in state["excluded"] or row.category in state["excluded_categories"]:
        return "You asked to leave it out."
    if row.review_risk == "High":
        return "Its history shows an unusual pattern, so it needs manual review before any spend."
    if not row.relevant:
        return ("Its past content shows too little link to this campaign."
                if state["preference"] != "fit" else "Content-match first needs stronger content evidence.")
    if state["preference"] == "safer" and row.review_risk != "Low":
        return "The safer plan only uses low review-risk creators."
    if row.simulated_price > cap:
        return (f"Its simulated fee is above the {SPEND_CAP[state['preference']]:.0%} per-creator cap "
                f"(₹{cap:,.0f}) that avoids relying on one person.")
    return "Including it instead of the current picks would lower total adjusted views within this budget."


def card(store, table, i, state, stability=None) -> dict:
    row = table.iloc[i]
    doubts = [f"The 80% range is wide: {row.views_low_80:,.0f} to {row.views_high_80:,.0f} views."]
    if row.content_match in ("Low", "No evidence"):
        doubts.append("Little content evidence; the match rests mostly on its category.")
    if row.review_risk == "Medium":
        doubts.append("Unusual historical pattern. Manual review recommended.")
    if stability is not None and stability < 50:
        doubts.append(f"Chosen in only {stability}% of alternative simulated-fee scenarios.")
    out = {
        "alias": row.alias, "category": row.category,
        "simulated_price": int(row.simulated_price),
        "budget_share": round(float(row.simulated_price / state["budget"]) * 100, 1),
        "expected_views": int(round(row.expected_views)),
        "views_low_80": int(round(row.views_low_80)), "views_high_80": int(round(row.views_high_80)),
        "content_match": row.content_match, "evidence_terms": row.evidence_terms,
        "audience_terms": row.audience_terms, "category_fit": bool(row.category_fit),
        "review_risk": row.review_risk, "trend_effect_pct": round(float(row.trend_effect) * 100, 1),
        "fee_stability_pct": stability, "doubts": doubts,
    }
    if "usual_views" in table.columns:
        out["usual_views"] = int(round(row.usual_views))
    return out


def disagreements(table, chosen) -> list:
    notes = []
    for i in np.argsort(-table.value.to_numpy()):
        row = table.iloc[i]
        if len(notes) == 3 or not row.relevant:
            continue
        if row.review_risk == "High" and row.content_match in ("High", "Medium"):
            notes.append(f"{row.alias} matches the content, but Campaign Auditor flags its history. "
                         "Audit wins: held out for manual review.")
        elif row.review_risk == "Medium" and row.trend_effect > 0:
            verdict = "kept, at a 30% discount" if i in chosen else "discounted 30% and not selected"
            notes.append(f"{row.alias} rides a rising topic, but has a Medium review risk: {verdict}.")
    return notes


def build_plan(store, state: dict, with_stability=True) -> dict:
    table, intent, trend = score(store, state)
    chosen = select(table, state)
    stability = fee_stability(table, state, chosen) if with_stability and chosen else {}
    chosen.sort(key=lambda i: -table.value.iat[i])
    creators = [card(store, table, i, state, stability.get(i)) for i in chosen]
    spend = sum(c["simulated_price"] for c in creators)
    views = sum(c["expected_views"] for c in creators)
    rest = [i for i in np.argsort(-table.expected_views.to_numpy())
            if i not in chosen and table.relevant.iat[i]][:4]
    given_up = [{**card(store, table, int(i), state), "reason": why_not(table, state, int(i))} for i in rest]

    warnings = []
    if creators:
        top = max(creators, key=lambda c: c["expected_views"])
        warnings.append(f"{top['alias']} carries {top['expected_views'] / max(views, 1):.0%} of expected views. "
                        "If it underperforms, the whole campaign does.")
        warnings.append("Creator fees are simulated. Real quotes could change who is picked.")
        if not any(s["role"] == "product" and s["confidence"] == "Clear" for s in trend["signals"]):
            warnings.append("No product trend moves by more than the forecaster's usual error, "
                            "so treat trend direction as a weak hint.")
        left = state["budget"] - spend
        if left > 0.1 * state["budget"]:
            warnings.insert(0, f"₹{left:,.0f} is unallocated: not enough relevant creators fit the creator limit "
                               "and per-creator cap. Ask for more creators or hold the money back.")
        if not intent["concepts"]:
            warnings.insert(0, "I have no topic profile for this product, so matching uses only the words "
                               f"'{', '.join(intent['product'])}'. Check every pick by hand.")
        warnings.append(f"Data is historical: the plan treats {store.trend_config['simulated_today']} as today.")
    else:
        cheapest = table.loc[table.allowed, "simulated_price"]
        warnings.append("No creator fits these limits."
                        + (f" The cheapest relevant simulated fee is ₹{int(cheapest.min()):,}." if len(cheapest) else ""))
    return {
        "state": state, "budget": int(round(state["budget"])), "total_spend": spend,
        "budget_remaining": int(round(state["budget"])) - spend, "creators_selected": len(creators),
        "expected_total_views": views, "creators": creators, "given_up": given_up,
        "disagreements": disagreements(table, set(chosen)), "warnings": warnings,
        "trend_scout": trend,
        "understood": {"products": intent["concepts"] or list(intent["product"])[:4],
                       "audience": intent["audience"]},
        "data_as_of": store.trend_config["simulated_today"],
        "prediction_source": store.prediction_source,
    }
