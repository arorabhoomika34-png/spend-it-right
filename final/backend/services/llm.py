"""Optional language model. It only interprets wording; it never writes numbers
or answers. Without the three LLM_* variables, or on any error, rules are used."""
import json

import httpx

import config


def enabled() -> bool:
    return bool(config.LLM_BASE_URL and config.LLM_API_KEY and config.LLM_MODEL)


def _ask_json(system: str, user: str):
    if not enabled():
        return None
    try:
        r = httpx.post(f"{config.LLM_BASE_URL}/chat/completions", timeout=8,
                       headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
                       json={"model": config.LLM_MODEL, "temperature": 0,
                             "messages": [{"role": "system", "content": system},
                                          {"role": "user", "content": user}]})
        r.raise_for_status()
        text = r.json()["choices"][0]["message"]["content"]
        return json.loads(text[text.index("{"):text.rindex("}") + 1])
    except Exception:  # the demo must never depend on an external service
        return None


def product_terms(goal: str, vocabulary) -> list:
    data = _ask_json(
        "Pick up to 6 words from the allowed list that describe content relevant to the product in the "
        'brief. Reply only as JSON {"terms": []}. Allowed: ' + " ".join(sorted(vocabulary)), goal)
    terms = data.get("terms") if isinstance(data, dict) else None
    return [t for t in terms if isinstance(t, str) and t in vocabulary][:6] if isinstance(terms, list) else []


COMMANDS = ["give me a safer plan", "maximize reach", "prioritize content match", "balanced plan",
            "explain the trend", "which creator has the most downside risk", "which creator is the best value",
            "explain the prediction range", "why this portfolio", "what could go wrong", "what changed"]


def rewrite_command(message: str):
    data = _ask_json(
        "Map the user's message to exactly one command from this list, or null if none fits. "
        'Reply only as JSON {"command": ...}. Commands: ' + json.dumps(COMMANDS), message)
    command = data.get("command") if isinstance(data, dict) else None
    return command if command in COMMANDS else None
