"""Rule-based understanding of briefs and money. Deterministic and testable."""
import re

UNITS = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5,
         "lacs": 1e5, "l": 1e5, "k": 1e3, "thousand": 1e3}
MONEY = re.compile(
    r"(?P<cur>₹|\brs\.?|\binr\b)?\s*(?<![\w.])(?P<num>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?:(?P<unit>crores?|cr|lakhs?|lacs?|l|k|thousand)(?![a-z]))?", re.I)


def find_money(text: str):
    """Return (amount, start, end) for the most likely rupee amount, or None."""
    best = None
    for m in MONEY.finditer(text):
        number = float(m["num"].replace(",", ""))
        unit = (m["unit"] or "").lower()
        before = text[max(0, m.start() - 20):m.start()].lower()
        after = text[m.end():m.end() + 14].lower()
        if re.match(r"\s*(views|followers|subscribers|year|yr|%|-\s*\d|creators)", after):
            continue
        budget_word = bool(re.search(r"budget\s*(of|is|:|=|to)?\s*$", before))
        score = 3 if m["cur"] else 2 if unit or budget_word else 1 if number >= 10000 else 0
        amount = number * UNITS.get(unit, 1)
        if score and amount > 0 and (best is None or score > best[0]):
            best = (score, int(round(amount)), m.start(), m.end())
    return None if best is None else best[1:]


def find_preference(text: str):
    low = text.lower()
    if re.search(r"\b(safe|safer|conservative|cautious|low[- ]risk|less risk)", low):
        return "safer"
    if re.search(r"(maximi[sz]e (reach|views)|more (reach|views)|highest reach|reach[- ]first)", low):
        return "reach"
    if re.search(r"(content[- ]match|campaign relevance|brand fit|fit[- ]first|most relevant|"
                 r"prioriti[sz]e (match|relevance|fit))", low):
        return "fit"
    if re.search(r"\bbalanced?\b", low):
        return "balanced"
    return None


def find_creator_limit(text: str):
    m = re.search(r"\b(?:top|only|max(?:imum)?(?: of)?|up to)?\s*(\d{1,2})\s+creators?\b", text, re.I)
    return int(m[1]) if m and 0 < int(m[1]) <= 20 else None


def parse_brief(brief: str) -> dict:
    money = find_money(brief)
    goal, budget = brief, None
    if money:
        budget, start, end = money
        goal = brief[:start] + " " + brief[end:]
        goal = re.sub(r"\b(with|and we have|we have|for|at)?\s*(a|an)?\s+budget( of)?\b", " ", goal, flags=re.I)
        goal = re.sub(r"\b(with|and we have|we have)\s*(a|an)?\s*(?=[.,]|$)", " ", goal, flags=re.I)
    goal = re.sub(r"\s+([.,])", r"\1", re.sub(r"\s+", " ", goal)).strip(" ,.-")
    return {"goal": goal or brief.strip(), "budget": budget,
            "preference": find_preference(brief) or "balanced",
            "max_creators": find_creator_limit(brief)}
