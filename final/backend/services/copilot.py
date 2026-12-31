"""Campaign Copilot: turns a message into a deterministic action on the plan.

Every number in a reply is read from a freshly built plan."""
import re

from services import llm
from services.nlu import find_creator_limit, find_money, find_preference
from services.planner import build_plan, card, score, select, why_not

HELP = ("I can change the budget, make the plan safer, maximise reach or content match, replace or remove "
        "a creator, exclude a category, explain any pick, compare two, and show what changed.")


def rupees(n):
    return f"₹{n:,.0f}"


def mentioned(text, table):
    """Creator numbers in the message, as table positions."""
    numbers = []
    for group in re.findall(r"creators?\s*#?\s*(\d{1,3}(?:\s*(?:,|and|vs\.?|or|with)\s*(?:creator\s*)?#?\d{1,3})*)",
                            text, re.I):
        numbers += [int(n) for n in re.findall(r"\d+", group)]
    positions = {a: i for i, a in enumerate(table.alias)}
    return [positions[a] for a in (f"Creator {n:03d}" for n in numbers) if a in positions], numbers


def diff(before, after):
    old, new = {c["alias"] for c in before["creators"]}, {c["alias"] for c in after["creators"]}
    return {"added": sorted(new - old), "removed": sorted(old - new), "kept": sorted(old & new),
            "spend_delta": after["total_spend"] - before["total_spend"],
            "views_delta": after["expected_total_views"] - before["expected_total_views"]}


def describe(change):
    parts = []
    if change["added"]:
        parts.append("added " + ", ".join(change["added"]))
    if change["removed"]:
        parts.append("removed " + ", ".join(change["removed"]))
    if not parts:
        parts.append("the same creators")
    summary = "; ".join(parts)
    return (f"{summary[0].upper()}{summary[1:]}. Expected views {change['views_delta']:+,}, "
            f"spend {'+' if change['spend_delta'] >= 0 else '-'}{rupees(abs(change['spend_delta']))}.")


def reply(text, action="answer", **extra):
    return {"reply": text, "action": action, "plan": None, "changes": None, **extra}


def replan(store, before, state, lead):
    after = build_plan(store, state)
    change = diff(before, after)
    body = (f"{lead} {describe(change)}" if after["creators"] else f"{lead} {after['warnings'][0]}")
    return reply(body, "replan", plan=after, changes=change)


def new_budget(low, current):
    percent = re.search(r"by\s*(\d+(?:\.\d+)?)\s*(%|percent)", low)
    down = bool(re.search(r"\b(cut|reduce|lower|decrease|less|drop|slash)", low))
    up = bool(re.search(r"\b(increase|raise|add|more|extra|boost|up)\b", low))
    if re.search(r"\bhalve|\bby half|\bin half", low):
        return current / 2
    if re.search(r"\bdouble\b", low):
        return current * 2
    if percent and (up or down):
        return current * (1 + (-1 if down else 1) * float(percent[1]) / 100)
    money = find_money(low)
    if not money:
        return None
    amount = money[0]
    relative = re.search(r"\bby\b|\bmore\b|\bextra\b|^\s*add\b", low) and not re.search(r"\bto\b", low)
    if relative and (up or down):
        return current - amount if down else current + amount
    return amount if re.search(r"budget|cut|reduce|increase|spend|make it|replan|have|had|₹|lakh|crore", low) else None


def answer(store, message, state, previous=None, _rewritten=False):
    low = message.lower().strip()
    before = build_plan(store, state)
    table, _, trend = score(store, state)
    ids, numbers = mentioned(low, table)
    selected = {c["alias"]: c for c in before["creators"]}
    hypothetical = bool(re.match(r"\s*what if\b", low))
    question = not hypothetical and bool(re.match(r"\s*(why|what|which|how|is|are|does|explain|compare|who)\b", low))

    if re.search(r"what('s| has)? changed|difference|previous plan", low):
        if not previous:
            return reply("Nothing has changed yet. This is your first plan.")
        change = diff(build_plan(store, previous, with_stability=False), before)
        return reply(f"Since the previous plan: {describe(change)}", changes=change)
    if re.match(r"\s*(approve|looks good|go ahead|lock)", low):
        return reply("Ready to approve. Review the summary, then confirm.", "approve")
    if numbers and not ids:
        return reply(f"There's no creator with that number. Try one in the plan, such as "
                     f"{next(iter(selected), 'Creator 001')}.")

    if ids and re.search(r"\b(replace|swap|remove|drop|exclude|without)\b", low) and not question:
        out = [table.alias.iat[i] for i in ids]
        updated = {**state, "excluded": sorted(set(state["excluded"]) | set(out))}
        updated["pinned"] = [a for a in selected if a not in out]
        if re.search(r"safer|low[- ]risk", low):
            updated["preference"] = "safer"
        return replan(store, before, updated, f"Replaced {', '.join(out)} and kept the other picks.")

    if len(ids) >= 2:
        a, b = (card(store, table, i, state) for i in ids[:2])
        lines = [f"{c['alias']}: {c['expected_views']:,} expected views, {rupees(c['simulated_price'])} simulated fee, "
                 f"{c['content_match'].lower()} content match, {c['review_risk'].lower()} review risk" for c in (a, b)]
        return reply(". ".join(lines) + ".", compare=[a["alias"], b["alias"]])

    if ids:
        i = ids[0]
        c = selected.get(table.alias.iat[i]) or card(store, table, i, state)
        evidence = ", ".join(c["evidence_terms"]) or "none"
        facts = (f"Expected {c['expected_views']:,} views (80% range {c['views_low_80']:,} to {c['views_high_80']:,}) "
                 f"for a simulated {rupees(c['simulated_price'])}. Content evidence: {evidence}. "
                 f"Review risk: {c['review_risk'].lower()}.")
        if c["alias"] in selected:
            extra = f" Main doubt: {c['doubts'][-1]}"
            return reply(f"{c['alias']} is in the plan. {facts}{extra}", focus=c["alias"])
        return reply(f"{c['alias']} is not in the plan. {why_not(table, state, i)} {facts}", focus=c["alias"])

    budget = new_budget(low, state["budget"])
    if budget is not None and not question:
        if budget < 1 or budget > 1e10:
            return reply("That would leave no usable budget. Give me an amount such as ₹6 lakh.")
        return replan(store, before, {**state, "budget": round(budget), "pinned": []},
                      f"Budget is now {rupees(budget)}.")

    limit = find_creator_limit(low)
    if limit and not question:
        return replan(store, before, {**state, "max_creators": limit, "pinned": []}, f"Limited to {limit} creators.")

    categories = [c for c in table.category.unique()
                  if re.search(rf"\b{re.escape(c.split(' ')[0].lower())}\b", low)]
    if categories and re.search(r"\b(no|not|without|exclude|remove|drop|avoid)\b", low):
        updated = {**state, "excluded_categories": sorted(set(state["excluded_categories"]) | set(categories)),
                   "pinned": []}
        if not any(c["category"] in categories for c in before["creators"]):
            lead = f"The plan had no {', '.join(categories)} creators. I'll keep them out from now on."
            return reply(lead, "replan", plan=build_plan(store, updated), changes=diff(before, before))
        return replan(store, before, updated, f"Excluded {', '.join(categories)}.")

    creators = before["creators"]
    if re.search(r"downside|riskiest|most risk|biggest risk", low) and creators:
        c = max(creators, key=lambda x: x["expected_views"] - x["views_low_80"])
        return reply(f"{c['alias']} puts the most views at stake: expected {c['expected_views']:,}, but the low end "
                     f"is {c['views_low_80']:,}. Ask me to replace it if that is too much.", focus=c["alias"])
    if re.search(r"best value|value for money|best creator|most efficient", low) and creators:
        c = max(creators, key=lambda x: x["expected_views"] / x["simulated_price"])
        return reply(f"{c['alias']} gives the most expected views per rupee: {c['expected_views']:,} for a simulated "
                     f"{rupees(c['simulated_price'])}. Content match: {c['content_match'].lower()}.", focus=c["alias"])
    if re.search(r"trend|growing|declining|momentum", low):
        if not trend["signals"]:
            return reply("Trend Scout has too little history for these topics, so trends did not affect the plan.")
        s = trend["signals"][0]
        return reply(f"'{s['topic']}' is {s['direction'].lower()}: {s['current_share']}% of posts now, "
                     f"{s['forecast_share']}% forecast ({s['change_pp']:+.2f} points). This is a "
                     f"{s['confidence'].lower()} signal, so it can move a creator's value by at most 10%.")
    if re.search(r"range|uncertain|80 ?%|confidence|interval", low):
        return reply("For one creator, about 80% of real results fell inside this kind of range on later posts. "
                     "The range is wide. Adding up creators' highs or lows does not give an 80% range for the campaign.")
    if re.search(r"wrong|fail|doubt|risks? (of|to|in) (this|the) plan", low):
        return reply(" ".join(before["warnings"]))
    if re.search(r"give(n)? up|trade[- ]?off|left out|alternatives", low):
        if not before["given_up"]:
            return reply("No other relevant creators were left out.")
        g = before["given_up"][0]
        return reply(f"The largest one left out is {g['alias']} with {g['expected_views']:,} expected views. {g['reason']}")
    if re.search(r"why.*(plan|portfolio|these|safe|this mix)|explain (the|this) (plan|portfolio)", low):
        low_risk = sum(c["review_risk"] == "Low" for c in creators)
        return reply(f"These {len(creators)} creators give the highest adjusted views the optimiser found within "
                     f"{rupees(state['budget'])}. They use {rupees(before['total_spend'])} for "
                     f"{before['expected_total_views']:,} expected views; {low_risk} of {len(creators)} are low review risk.")

    preference = find_preference(low)
    negated = bool(re.search(r"\b(don't|dont|do not|not|no need to|stop)\b", low))
    if preference and negated and not question:
        return reply("Understood, I've left the plan as it is.")
    if preference == "safer" and re.match(r"\s*(is|are)\b", low):
        unsure = [c["alias"] for c in creators if c["review_risk"] != "Low"]
        flags = f"{', '.join(unsure)} needs a review check." if unsure else "All picks are low review risk."
        return reply(f"{flags} The ranges are still wide, so no pick is guaranteed. Ask for a safer plan to "
                     "cap each creator at 25% of budget.")
    if preference and not question:
        names = {"safer": "Safer plan: low review risk only, no creator above 25% of budget.",
                 "reach": "Reach first: views now count for more than content match.",
                 "fit": "Content match first: only creators with clear content evidence.",
                 "balanced": "Back to the balanced plan."}
        return replan(store, before, {**state, "preference": preference, "pinned": []}, names[preference])

    if not _rewritten:
        command = llm.rewrite_command(message)
        if command:
            return answer(store, command, state, previous, _rewritten=True)
    return reply(HELP, "help")
