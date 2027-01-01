import unittest
from repograph.grounding import call_evidence, choose_symbol, focus_blocks, enrich
from repograph.overview import describe
from repograph.chat import answer


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            (
                "README.md",
                "README.md",
                1,
                "# Demo\n\n[![Badge](image)](site)\n\nA small package for writing reports.\n",
            ),
            ("src/a.py", "run", 2, "def run():\n    return save()"),
            ("src/b.py", "save", 1, "def save(): pass"),
            ("tests/test_a.py", "test_run", 5, "def test_run(): run()"),
        ]
        self.catalog = {
            "a.run": {"file": "src/a.py", "first_line": 2},
            "b.save": {"file": "src/b.py", "first_line": 1},
            "tests.test_run": {"file": "tests/test_a.py", "first_line": 5},
        }
        self.edges = [("a.run", "b.save", 3), ("tests.test_run", "a.run", 5)]

    def test_summary(self):
        data = describe("org/repo", "sha", self.rows + [self.rows[-1]])
        self.assertEqual(data["types"], {"Docs": 1, "Python": 3})
        self.assertEqual(data["tests"], 1)
        self.assertEqual(data["readme"]["text"], "A small package for writing reports.")
        self.assertTrue(data["readme"]["url"].endswith("#L5-L5"))

    def test_exact_name_and_follow_up(self):
        self.assertEqual(choose_symbol("Explain a.run", "", self.catalog), ["a.run"])
        self.assertEqual(
            choose_symbol("What does it return?", "Explain a.run", self.catalog),
            ["a.run"],
        )
        self.assertEqual(
            focus_blocks(self.rows, "a.run", self.catalog["a.run"], "Explain a.run"),
            [self.rows[1]],
        )

    def test_duplicate_short_names(self):
        self.catalog["c.save"] = self.catalog["b.save"]
        self.assertEqual(
            choose_symbol("Explain save", "", self.catalog), ["b.save", "c.save"]
        )
        self.assertEqual(choose_symbol("Explain c.save", "", self.catalog), ["c.save"])

    def test_graph_facts(self):
        facts = call_evidence(
            "org/repo", "sha", self.rows, self.catalog, self.edges, "a.run"
        )
        self.assertEqual([h["first_line"] for _, h in facts], [3, 5])
        result = enrich(
            dict(answer="Example", results=[], citations=[]), "a.run", facts
        )
        self.assertIn("a.run calls b.save", result["answer"])
        self.assertTrue(result["citations"][0].endswith("/src/a.py#L3-L3"))
        self.assertEqual(result["graph_target"], "a.run")
        self.assertEqual(result["results"][0]["snippet"], "    return save()")

    def test_overview_excludes_tests_and_invalid_edges(self):
        facts = call_evidence(
            "org/repo",
            "sha",
            self.rows,
            self.catalog,
            self.edges + [("missing", "b.save", 7)],
        )
        self.assertEqual(len(facts), 1)
        self.assertNotIn("test", facts[0][0])

    def test_readme_links_are_renumbered(self):
        from repograph.grounding import lead_with_readme

        intro = {"url": "readme", "snippet": "A project for writing small reports."}
        result = dict(
            answer="A call [1] and context [2]",
            citations=["code", "readme"],
            results=[{"url": "code"}, intro],
        )
        lead_with_readme(result, intro)
        self.assertEqual(result["citations"], ["readme", "code"])
        self.assertIn("A call [2] and context [1]", result["answer"])
