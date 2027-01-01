import json
from pathlib import Path
import unittest
from evaluation.quality import grade, PINS, CASES
from repograph.chat import references


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.case = ("generated", "Explain f", [(r"returns 1", "app.py", 2)], "raises")
        self.files = {"app.py": ["def f():", "    return 1"]}
        self.hit = next(
            references("org/demo", "a" * 40, [("app.py", "f", 2, "    return 1")])
        )
        self.response = dict(
            strategy="local AI",
            answer="Returns 1 [1]",
            results=[self.hit],
            citations=[self.hit["url"]],
        )

    def score(self, **changes):
        return grade(
            self.case, {**self.response, **changes}, "org/demo", "a" * 40, self.files
        )

    def test_grounded(self):
        self.assertTrue(self.score()["passed"])
        for body in [
            "Returns 1",
            "Returns 1 [0]",
            "Returns 1 [2]",
            "Returns 1\nSomething else [1]",
            "Returns 1 and raises [1]",
            "Returns 2 [1]",
        ]:
            self.assertFalse(self.score(answer=body)["passed"], body)
        self.assertFalse(self.score(strategy="symbol")["passed"])
        self.assertFalse(
            self.score(
                answer="No evidence\nResolved calls in the code graph\nReturns 1 [1]"
            )["passed"]
        )

    def test_invalid_evidence(self):
        self.assertEqual(self.score(citations=["wrong"])["invalid"], 1)
        self.hit["snippet"] = "return 2"
        self.assertFalse(self.score()["passed"])
        other = next(references("org/demo", "a" * 40, [("app.py", "f", 1, "def f():")]))
        self.assertFalse(
            self.score(results=[other], citations=[other["url"]])["passed"]
        )

    def test_no_missing_or_duplicate_attempts(self):
        from evaluation import unseen, verification

        root = Path(__file__).resolve().parents[1] / "evaluation"
        self.assertTrue(set(PINS).isdisjoint(unseen.PINS))
        self.assertFalse((set(PINS) | set(unseen.PINS)) & set(verification.PINS))
        for filename, pins, cases in [
            ("quality-results.json", PINS, CASES),
            ("quality-baseline.json", PINS, CASES),
            ("unseen-results.json", unseen.PINS, unseen.CASES),
            ("unseen-first.json", unseen.PINS, unseen.CASES),
            ("verification-results.json", verification.PINS, verification.CASES),
        ]:
            report = json.loads((root / filename).read_text())
            self.assertEqual(report["repeats"], 2)
            self.check_attempts(report, pins, cases)

    def check_attempts(self, report, pins, cases_by_repo):
        self.assertEqual(
            [
                (
                    x["repository"],
                    x["commit"],
                    x["group"],
                    x["query"],
                    x["attempt"],
                    [(f["pattern"], f["file"], f["line"]) for f in x["checks"]],
                )
                for x in report["runs"]
            ],
            [
                (repo, pins[repo], group, q, i + 1, facts)
                for repo, cases in cases_by_repo.items()
                for group, q, facts, _ in cases
                for i in range(report["repeats"] if group == "generated" else 1)
            ],
        )

    def test_regression_comparison(self):
        from evaluation.compare_quality import compare
        from copy import deepcopy

        base = json.loads(
            (
                Path(__file__).resolve().parents[1] / "evaluation/quality-results.json"
            ).read_text()
        )
        candidate = deepcopy(base)
        passing = next(r for r in candidate["runs"] if r["passed"])
        passing["passed"] = False
        self.assertEqual(compare(base, candidate)[0][0], passing["query"])
        candidate["runs"].pop()
        with self.assertRaises(ValueError):
            compare(base, candidate)
