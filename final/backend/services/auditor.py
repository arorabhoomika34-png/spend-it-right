"""Campaign Auditor: how much evidence links a creator to this campaign, kept
separate from category priors and from review risk."""
import math
import re

# product word -> (related topic words, categories that are a sensible prior)
BEAUTY = {"Howto & Style", "People & Blogs"}
TECH = {"Science & Technology"}
CONCEPTS = {
    "sunscreen": ("sunscreen skincare skin beauty makeup summer", BEAUTY),
    "skincare": ("skincare skin beauty makeup", BEAUTY),
    "beauty": ("beauty makeup skincare cosmetics skin", BEAUTY),
    "makeup": ("makeup beauty cosmetics eyeshadow lipstick", BEAUTY),
    "cosmetic": ("cosmetics makeup beauty", BEAUTY),
    "haircare": ("hair hairstyle haircut shampoo beauty", BEAUTY),
    "shampoo": ("shampoo hair hairstyle beauty", BEAUTY),
    "fashion": ("fashion style outfit clothing haul lookbook", BEAUTY),
    "clothing": ("clothing fashion outfit style haul", BEAUTY),
    "gaming": ("gaming game games gameplay gamer esports", {"Gaming"}),
    "game": ("gaming game games gameplay gamer esports", {"Gaming"}),
    "esports": ("esports gaming gameplay gamer", {"Gaming"}),
    "phone": ("phone mobile smartphone tech unboxing review", TECH),
    "smartphone": ("smartphone phone mobile tech unboxing", TECH),
    "laptop": ("laptop computer tech technology unboxing review", TECH),
    "gadget": ("tech technology unboxing review", TECH),
    "tech": ("tech technology unboxing review", TECH),
    "headphones": ("headphones audio music tech", TECH | {"Music"}),
    "earbuds": ("headphones audio music tech", TECH | {"Music"}),
    "app": ("app apps mobile tech", TECH | {"Education"}),
    "shoes": ("shoes running run sport sports fitness", {"Sports", "Howto & Style"}),
    "sneakers": ("shoes running sport sports fashion", {"Sports", "Howto & Style"}),
    "fitness": ("fitness workout gym health yoga", {"Sports", "Howto & Style"}),
    "protein": ("fitness workout gym health diet nutrition", {"Sports", "Howto & Style"}),
    "food": ("food cooking recipe recipes eating", BEAUTY),
    "snack": ("snack snacks food eating", BEAUTY | {"Entertainment"}),
    "drink": ("drink food energy", BEAUTY | {"Entertainment"}),
    "travel": ("travel trip vacation hotel adventure", {"Travel & Events"}),
    "education": ("education learning study school tutorial exam", {"Education"}),
    "course": ("course learning study education tutorial", {"Education"}),
    "car": ("car cars auto drive", {"Autos & Vehicles"}),
    "bike": ("bike bikes motorcycle riding", {"Autos & Vehicles"}),
    "music": ("music song songs album singer", {"Music"}),
    "pet": ("pet pets dog dogs cat cats animals", {"Pets & Animals"}),
    "furniture": ("furniture home decor room house", {"Howto & Style"}),
    "finance": ("finance money business", {"Education", "News & Politics"}),
}
ALIASES = {"games": "game", "phones": "phone", "laptops": "laptop", "shoe": "shoes",
           "snacks": "snack", "drinks": "drink", "cosmetics": "cosmetic", "courses": "course",
           "cars": "car", "pets": "pet", "footwear": "shoes", "gadgets": "gadget", "apps": "app"}
AUDIENCE = {"college", "student", "students", "university", "teen", "teenager", "kids", "women", "men"}
FILLER = set("""launch launching sell selling promote promoting campaign product brand target audience
people new best plan keep budget balanced conservative maximize maximise reach prioritize prioritise
historical content match safer safe relevance mobile year olds money spend""".split())


def understand(goal: str, vocabulary, extra_terms=()) -> dict:
    words = [ALIASES.get(w, w) for w in re.findall(r"[a-z]+", goal.lower())]
    found = [w for w in words if w in CONCEPTS]
    if "gaming" in found or "game" in found:      # "mobile gaming" is about games, not handsets
        found = [w for w in found if w not in ("phone", "smartphone", "app")]
    product, categories = {}, set()
    for word in found:
        related, cats = CONCEPTS[word]
        categories |= cats
        for term in related.split():
            product[term] = max(product.get(term, 0), 1.0 if term == word else 0.7)
    if not found:                                  # unknown product: use its own words
        for word in list(words) + list(extra_terms):
            if word in vocabulary and word not in FILLER | AUDIENCE:
                product[word] = 1.0
    audience = [w for w in dict.fromkeys(words) if w in AUDIENCE]
    return {"product": {t: w for t, w in product.items() if t in vocabulary},
            "audience": audience, "categories": categories, "concepts": list(dict.fromkeys(found))}


def assess(profile: dict, category: str, intent: dict) -> dict:
    query = intent["product"]
    norm = math.sqrt(sum(w * w for w in query.values())) or 1.0
    similarity = sum(w * profile.get(t, 0) for t, w in query.items()) / norm
    level = ("High" if similarity >= 0.22 else "Medium" if similarity >= 0.10
             else "Low" if similarity > 0 else "No evidence")
    evidence = sorted((t for t in query if t in profile), key=lambda t: -profile[t])[:4]
    audience = [w for w in intent["audience"] if w in profile]
    category_fit = category in intent["categories"]
    score = (0.65 * min(similarity / 0.4, 1) + 0.3 * category_fit + 0.05 * bool(audience))
    return {"similarity": similarity, "content_match": level, "evidence_terms": evidence,
            "audience_terms": audience, "category_fit": category_fit, "match_score": score}
