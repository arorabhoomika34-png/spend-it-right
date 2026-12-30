"""Grounded conversational copilot. Deterministic actions work without an LLM key."""
import re
from services.planner import build_plan

LAKH = 100000

def _money(text):
    t=text.lower().replace(",","")
    m=re.search(r'(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(lakh|lac|l)?', t)
    if not m: return None
    value=float(m.group(1)); unit=m.group(2)
    if unit in {"lakh","lac","l"}: value*=LAKH
    # Only treat bare numbers as budgets if reasonably large.
    if not unit and value < 10000: return None
    return int(value)

def _find_creator(plan, message):
    q=message.lower()
    allc=plan["creators"]+plan["excluded_creators"]
    matches=[c for c in allc if c["creator_name"].lower() in q or c["channel_id"].lower() in q]
    if matches: return matches[0], any(x["channel_id"]==matches[0]["channel_id"] for x in plan["creators"])
    # fuzzy token containment for names with punctuation
    for c in allc:
        tokens=[x for x in re.findall(r'[a-z0-9]+',c["creator_name"].lower()) if len(x)>2]
        if tokens and all(x in q for x in tokens):
            return c, any(x["channel_id"]==c["channel_id"] for x in plan["creators"])
    return None, False

def answer(store, message, goal, budget, max_creators, preference="balanced"):
    text=message.strip(); low=text.lower()
    current=build_plan(store, goal, budget, max_creators, preference)

    new_budget=_money(text)
    if new_budget and any(k in low for k in ["budget","cut","reduce","increase","make it","replan","spend"]):
        updated=build_plan(store, goal, new_budget, max_creators, preference)
        return {"reply":f"I rebuilt the plan at ₹{new_budget:,.0f}. It now allocates ₹{updated['total_spend']:,.0f} across {updated['creators_selected']} creators for about {updated['expected_total_views']:,} expected views.","action":"replan_budget","updated_plan":updated,"preference":preference,"budget":new_budget}

    if any(k in low for k in ["safer","safe plan","less risk","conservative"]):
        updated=build_plan(store, goal, budget, max_creators, "safer")
        return {"reply":f"I rebuilt the portfolio with a more conservative weighting: lower-bound performance and review risk matter more. The new plan selects {updated['creators_selected']} creators with {updated['expected_total_views']:,} expected views.","action":"replan_safer","updated_plan":updated,"preference":"safer","budget":round(budget)}
    if any(k in low for k in ["maximize reach","maximise reach","more reach","reach first","highest reach"]):
        updated=build_plan(store, goal, budget, max_creators, "reach")
        return {"reply":f"I shifted the decision engine toward reach. The updated plan targets about {updated['expected_total_views']:,} expected views while staying within budget.","action":"replan_reach","updated_plan":updated,"preference":"reach","budget":round(budget)}
    if any(k in low for k in ["strong fit","brand fit","prioritize fit","prioritise fit"]):
        updated=build_plan(store, goal, budget, max_creators, "fit")
        return {"reply":f"I increased the weight on campaign fit and rebuilt the plan. {sum(c['brand_fit']=='Strong' for c in updated['creators'])} of {updated['creators_selected']} selected creators are now strong-fit candidates.","action":"replan_fit","updated_plan":updated,"preference":"fit","budget":round(budget)}

    creator, selected=_find_creator(current,text)
    if creator:
        if selected:
            reply=(f"{creator['creator_name']} was selected because the creator combines {creator['brand_fit'].lower()} campaign fit, {creator['review_risk'].lower()} review risk, about {creator['expected_views']:,} expected views, and a simulated fee of ₹{creator['simulated_price']:,.0f}. ")
            if "views_low_80" in creator: reply+=f"The calibrated creator-level 80% range is {creator['views_low_80']:,}–{creator['views_high_80']:,} views."
        else:
            reply=f"{creator['creator_name']} was not selected in this portfolio. {creator['reason']} The creator has {creator['brand_fit'].lower()} fit, {creator['review_risk'].lower()} review risk, about {creator['expected_views']:,} expected views, and a simulated fee of ₹{creator['simulated_price']:,.0f}."
        return {"reply":reply,"action":"explain_creator","updated_plan":None,"preference":preference,"budget":round(budget)}

    if "trend" in low or "growing" in low or "declining" in low:
        signals=current["trend_scout"]["signals"]
        if signals:
            s=signals[0]; reply=f"Trend Scout's strongest campaign signal is {s['topic'].title()} ({s['direction']}). Current topic share is {s['current_share']}% and the short-term forecast is {s['forecast_share']}%, a {s['change_pp']:+.2f} percentage-point change."
        else: reply="Trend Scout does not have enough historical evidence for the campaign terms to make a reliable directional call."
        return {"reply":reply,"action":"explain_trend","updated_plan":None,"preference":preference,"budget":round(budget)}

    if "best value" in low or "value for money" in low or "best creator" in low:
        c=max(current["creators"],key=lambda x:x["value_per_rupee"])
        reply=f"On the current decision score, {c['creator_name']} offers the strongest campaign-adjusted value per rupee among selected creators. It has {c['brand_fit'].lower()} fit, {c['review_risk'].lower()} review risk, {c['expected_views']:,} expected views, and a simulated fee of ₹{c['simulated_price']:,.0f}."
        return {"reply":reply,"action":"answer","updated_plan":None,"preference":preference,"budget":round(budget)}

    if "prediction range" in low or "uncertainty" in low or "80%" in low:
        return {"reply":"The range shown on each creator card is a calibrated creator-level 80% prediction interval. It communicates uncertainty around that creator's expected next-post views. We intentionally do not add individual upper bounds together and call that a calibrated portfolio forecast.","action":"answer","updated_plan":None,"preference":preference,"budget":round(budget)}

    if "why" in low and "portfolio" in low:
        strong=sum(c["brand_fit"]=="Strong" for c in current["creators"]); lowrisk=sum(c["review_risk"]=="Low" for c in current["creators"])
        reply=f"This portfolio uses ₹{current['total_spend']:,.0f} of the ₹{current['budget']:,.0f} budget across {current['creators_selected']} creators, targeting about {current['expected_total_views']:,} expected views. {strong} creators are strong-fit and {lowrisk} have low review risk; high-risk creators are held out of automatic selection."
        return {"reply":reply,"action":"answer","updated_plan":None,"preference":preference,"budget":round(budget)}

    return {"reply":"I can answer questions grounded in this campaign, explain selected or excluded creators, summarize trends, identify value, explain uncertainty, or rebuild the plan for a different budget, safer risk profile, reach-first strategy, or stronger campaign fit. Try asking in your own words.","action":"help","updated_plan":None,"preference":preference,"budget":round(budget)}
