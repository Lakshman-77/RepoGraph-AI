import unittest
from unittest.mock import patch

from repograph.router import intent, route


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {n: dict(name=n, url=f"https://example.org/{n}#L1-L2", score=None,
                                file=n+".py", first_line=1)
                        for n in ("app.main", "app.send", "api.send", "utils.encode", "utils.decode")}
        self.edges = [("app.main", "app.send", 3), ("app.send", "utils.encode", 8),
                      ("app.send", "utils.decode", 9), ("utils.encode", "utils.decode", 5)]
        self.tools = {}
        for name, value in [("definitions", self.catalog), ("read_edges", self.edges),
                            ("retrieve", [dict(row, score=0.5) for row in self.catalog.values()])]:
            mock = patch("repograph.router."+name, return_value=value)
            self.tools[name] = mock.start()
            self.addCleanup(mock.stop)

    def test_directions(self):
        for q in ["What calls encode?", "What depends on main?", "Where is encode used?"]:
            self.assertEqual(intent(q)[1], "callers")
        for q in ["What does main call?", "Functions called by main", "Dependencies of main"]:
            self.assertEqual(intent(q)[1], "callees")

    def test_exact_definition_skips_graph_and_model(self):
        self.assertEqual(route("s", "Where is app.send defined?")["strategy"], "symbol")
        self.tools["read_edges"].assert_not_called()
        self.tools["retrieve"].assert_not_called()

    def test_ambiguity_and_retry(self):
        result = route("s", "What calls send?")
        self.assertEqual(result["choices"], ["api.send", "app.send"])
        self.assertEqual(route("s", "What calls send?", target="app.send")["reachable"], 1)

    def test_missing_symbol(self):
        self.assertEqual(route("s", "What calls no_such_fn()?")["strategy"], "unresolved")
        self.tools["retrieve"].assert_not_called()

    def test_direct_only(self):
        self.assertEqual(route("s", "What directly calls encode?")["reachable"], 1)
        self.assertEqual(route("s", "What calls encode?")["reachable"], 2)
        self.tools["retrieve"].assert_not_called()

    def test_module_scope(self):
        result = route("s", "What breaks if I modify utils?")
        self.assertEqual(result["selection"], "module")
        self.assertEqual([r["name"] for r in result["results"]], ["app.send", "app.main"])
        self.assertEqual(len(result["results"][1]["path"]), 2)

    def test_semantic_only(self):
        result = route("s", "How is data processed?")
        self.assertEqual(result["strategy"], "semantic")
        self.tools["read_edges"].assert_not_called()

    def test_impact_uses_named_seed(self):
        result = route("s", "What happens if I change encode?")
        self.assertEqual(result["target"], "utils.encode")
        self.assertEqual(result["strategy"], "hybrid")
        self.tools["retrieve"].assert_called_once()

    def test_missing_snapshot(self):
        self.tools["definitions"].return_value = {}
        self.assertIsNone(route("s", "main"))

    def test_paraphrases_and_negation(self):
        for question in ["Which components rely on encode?", "Who relies on encode?"]:
            self.assertEqual(route("s", question)["direction"], "callers")
        for question in ["What is impacted if I refactor encode?", "What if I delete encode?"]:
            self.assertEqual(route("s", question)["strategy"], "hybrid")
        for question in ["Read settings without changing environment variables",
                         "Remove an item from a dictionary"]:
            self.assertEqual(route("s", question)["strategy"], "semantic")
