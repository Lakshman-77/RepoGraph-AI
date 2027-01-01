import json
from pathlib import Path
import unittest

from evaluation.benchmark import METHODS, metrics, summary, verify
from evaluation.prepare import PROJECTS


class BenchmarkTests(unittest.TestCase):
    def test_deduplication_and_cutoff(self):
        self.assertEqual(metrics(["a", "b"], ["x", "a", "a", "y", "z", "b"]),
                         dict(hit1=0, recall=.5, rr=.5))
        self.assertEqual(metrics(["a"], []), dict(hit1=0, recall=0, rr=0))

    def test_wrong_citation_is_rejected(self):
        hit = dict(file="code.py", first_line=2, last_line=2, snippet="return 2",
                   url="base/code.py#L2-L2")
        verify(hit, {"code.py": ["def f():", "    return 2"]}, "base/")
        with self.assertRaises(ValueError):
            verify(hit, {"code.py": ["def f():", "    return 1"]}, "base/")

    def test_results_match_labeled_set(self):
        report = json.loads((Path(__file__).resolve().parents[1] /
                             "evaluation/benchmark-results.json").read_text())
        rows = report["cases"]
        labels = {(p["repository"], q["question"]): q["labels"]
                  for p in PROJECTS for q in p["questions"]}
        self.assertEqual(len(rows), len(labels))
        for row in rows:
            self.assertEqual(labels.pop((row["repository"], row["question"])), row["labels"])
            for method in METHODS:
                result = row[method]
                self.assertEqual(len(result["ms"]), report["repeats"])
                for key, score in metrics(row["labels"], result["names"]).items():
                    self.assertEqual(result[key], score)
        self.assertEqual(report["summary"], summary(rows))
        self.assertEqual(report["verified"], sum(len(r[m]["names"]) for r in rows for m in METHODS))
