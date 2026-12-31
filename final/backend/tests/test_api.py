"""Run from backend/: python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402
from services.nlu import find_money, parse_brief  # noqa: E402

client = TestClient(app)
BRIEF = "Launch a sunscreen for college students with a ₹10 lakh budget."


def plan_for(brief=BRIEF):
    return client.post("/campaign/from-brief", json={"brief": brief}).json()["plan"]


def ask(message, plan, previous=None):
    body = {"message": message, "state": plan["state"], "previous": previous}
    return client.post("/copilot", json=body).json()


class Money(unittest.TestCase):
    def test_amounts(self):
        cases = {"18-25 year olds, budget 500000": 500000, "Rs. 8,00,000": 800000, "budget of 6L": 600000,
                 "₹10 lakh": 1000000, "we have 1.5 crore": 15000000}
        for text, expected in cases.items():
            self.assertEqual(find_money(text)[0], expected, text)

    def test_not_money(self):
        for text in ["top 10 creators", "10 laptops", "aim for 200000 views", "18-25 year olds"]:
            self.assertIsNone(find_money(text), text)

    def test_creator_limit(self):
        self.assertEqual(parse_brief("Gaming, top 5 creators, ₹5 lakh")["max_creators"], 5)


class Planning(unittest.TestCase):
    def test_asks_only_when_needed(self):
        r = client.post("/campaign/from-brief", json={"brief": "We are launching a sunscreen for students"}).json()
        self.assertEqual(r["status"], "needs_info")
        self.assertIn("budget", r["question"].lower())

    def test_limits_hold(self):
        for preference, cap in [("balanced", .35), ("safer", .25), ("reach", .5), ("fit", .35)]:
            p = client.post("/campaign/plan", json={"goal": "sunscreen", "budget": 1000000,
                                                    "preference": preference}).json()
            self.assertLessEqual(p["total_spend"], 1000000)
            self.assertTrue(p["creators"])
            self.assertLessEqual(max(c["budget_share"] for c in p["creators"]), cap * 100 + .01)
            self.assertNotIn("High", [c["review_risk"] for c in p["creators"]])

    def test_gaming_brief_picks_gaming_evidence(self):
        p = plan_for("Promote a mobile gaming product with ₹8 lakh. Maximize reach.")
        for c in p["creators"]:
            self.assertTrue(c["category"] == "Gaming" or c["evidence_terms"], c)

    def test_tiny_budget_does_not_crash(self):
        p = client.post("/campaign/plan", json={"goal": "sunscreen", "budget": 5000}).json()
        self.assertEqual(p["creators"], [])
        self.assertTrue(ask("which creator is best value?", p)["reply"])


class Copilot(unittest.TestCase):
    def test_relative_budget(self):
        r = ask("Increase budget by 2 lakh", plan_for())
        self.assertEqual(r["plan"]["budget"], 1200000)
        self.assertEqual(ask("cut budget by half", plan_for())["plan"]["budget"], 500000)
        self.assertEqual(ask("Reduce my budget to ₹6 lakh", plan_for())["plan"]["budget"], 600000)

    def test_replace_keeps_others_and_ids_are_stable(self):
        p = plan_for()
        first, rest = p["creators"][0]["alias"], {c["alias"] for c in p["creators"][1:]}
        new = ask(f"Replace {first} with a safer alternative", p)["plan"]
        names = {c["alias"] for c in new["creators"]}
        self.assertNotIn(first, names)
        self.assertTrue(rest <= names)

    def test_questions_do_not_replan(self):
        p = plan_for()
        for q in ["Why is this plan safe?", "Which recommendation has the most downside risk?",
                  "Explain this prediction range", "What trend matters most?", "What could go wrong?"]:
            r = ask(q, p)
            self.assertIsNone(r["plan"], q)
            self.assertNotEqual(r["action"], "help", q)

    def test_negation_and_hypothetical(self):
        p = plan_for()
        self.assertIsNone(ask("don't make it safer", p)["plan"])
        self.assertIsNone(ask("is this safe?", p)["plan"])
        self.assertEqual(ask("what if I had 20 lakh?", p)["plan"]["budget"], 2000000)

    def test_change_summary(self):
        p = plan_for()
        new = ask("Give me a safer plan", p)["plan"]
        self.assertEqual(ask("What changed from the previous plan?", new, p["state"])["action"], "answer")

    def test_unknown_creator(self):
        self.assertIn("no creator", ask("Why not creator 999?", plan_for())["reply"])


class Privacy(unittest.TestCase):
    def test_only_generic_words_ship(self):
        root = Path(__file__).resolve().parents[2]
        allowed = set(" ".join(line for line in (root / "tools/topic_words.txt").read_text().splitlines()
                               if not line.startswith("#")).split())
        from services.store import get_store
        self.assertTrue(get_store().vocabulary <= allowed)
        self.assertTrue(set(get_store().trend.token) <= allowed)


if __name__ == "__main__":
    unittest.main()
