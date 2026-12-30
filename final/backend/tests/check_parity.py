"""Compare the old single-file backend with the new one on your real data.

Setup: copy your ORIGINAL main.py to backend/main_original.py
Run from the backend folder:  python tests/check_parity.py
"""

import importlib.util
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))


def load(name: str, filename: str):
    path = BACKEND / filename
    if not path.exists():
        sys.exit(f"Missing {path}. See the instructions at the top of this file.")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return TestClient(module.app, raise_server_exceptions=False)


old = load("old_app", "main_original.py")
new = load("new_app", "main.py")

GOALS = [
    "Launch sunscreen for college students",
    "Gaming headphones for PUBG mobile gaming esports players",
    "Promote a science education app",
    "Launch a new car for young people in the city",
    "zzz qqq",
]
BUDGETS = [50000, 600000, 1000000, 5000000]
CREATOR_LIMITS = [3, 8, 12]

failures = []
total = 0


def compare(label, method, url, **kwargs):
    global total
    total += 1
    a = old.request(method, url, **kwargs)
    b = new.request(method, url, **kwargs)
    same = a.status_code == b.status_code and (
        a.status_code >= 500 or a.json() == b.json()
    )
    if not same:
        failures.append(f"{label}: old {a.status_code}, new {b.status_code}")


for url in ("/", "/health", "/model-info"):
    compare(url, "GET", url)

for goal in GOALS:
    for budget in BUDGETS:
        for limit in CREATOR_LIMITS:
            compare(
                f"{goal!r} budget={budget} max={limit}",
                "POST",
                "/campaign/plan",
                json={"goal": goal, "budget": budget, "max_creators": limit},
            )

for body in (
    {"goal": "  ", "budget": 1000},
    {"goal": "x", "budget": 0},
    {"goal": "x", "budget": 1000, "max_creators": 0},
):
    compare(f"invalid {body}", "POST", "/campaign/plan", json=body)

if failures:
    print(f"{len(failures)} of {total} checks differ:")
    print("\n".join(failures))
    sys.exit(1)

print(f"All {total} checks match.")
