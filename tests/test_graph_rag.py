import unittest
from repograph.graph import anchor, evidence, paths


class GraphRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.edges = [("a", "b", 12), ("a", "c", 14), ("b", "d", 21),
                      ("c", "d", 31), ("d", "a", 45)]
        self.rows = [dict(name=n, score=i / 10, url=f"https://example.com/{n}.py#L1-L4")
                     for i, n in enumerate("dcba")]

    def test_cycle_and_diamond(self):
        results = paths(self.edges, "a", "callees", 4)
        self.assertEqual(set(results), {"b", "c", "d"})
        self.assertEqual([e["line"] for e in results["d"]], [12, 21])

    def test_depth_and_direction(self):
        self.assertEqual(set(paths(self.edges, "d", "callers", 1)), {"b", "c"})
        self.assertEqual(set(paths(self.edges, "d", "callees", 1)), {"a"})

    def test_reverse_path_points_to_caller(self):
        report = evidence(self.rows, self.edges, "change d", None, "callers", 2, 3)
        last = report["results"][-1]
        self.assertEqual(last["name"], "a")
        self.assertEqual([e["url"] for e in last["path"]],
                         ["https://example.com/a.py#L12", "https://example.com/b.py#L21"])

    def test_isolated_symbol(self):
        report = evidence(self.rows, [], "test", "b", "callers", 3, 3)
        self.assertEqual(report["results"], [])
        self.assertIn("No matching calls", report["answer"])

    def test_anchor_ambiguity(self):
        names = ["foo.send", "bar.send"]
        with self.assertRaises(ValueError):
            anchor("send()", names, None)
        self.assertEqual(anchor("send()", names, "bar.send"), ("bar.send", "explicit"))
        self.assertEqual(anchor("find delivery", names, None), ("foo.send", "semantic"))

    def test_unrelated_chunks_are_marked(self):
        report = evidence(self.rows, [("a", "b", 12)], "a", None, "both", 2, 4)
        self.assertEqual([r["relation"] for r in report["results"]],
                         ["target", "callees", "semantic", "semantic"])

    def test_model_candidates_are_evidence_only(self):
        from repograph.answer import candidates
        report = evidence(self.rows, self.edges, "change d", None, "callers", 2, 3)
        choices = candidates(report)
        self.assertEqual(choices[-1]["text"], "a calls d through b.")
        self.assertEqual(choices[-1]["sources"], [e["url"] for e in report["results"][-1]["path"]])
        self.assertEqual(candidates({"results": []}), [])
