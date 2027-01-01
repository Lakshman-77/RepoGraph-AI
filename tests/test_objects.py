import unittest
from repograph.snapshot import inspect
from repograph.symbols import symbol_context
from repograph.chat import answer
from test_api import archive, SHA


class ObjectTests(unittest.TestCase):
    def setUp(self):
        self.project = inspect(
            archive(
                {
                    "src/pkg/base.py": """def normalize(value): return value
class Store:
    def load(self, value):
        return self.parse(value)
    @staticmethod
    def parse(value): return normalize(value)
    @classmethod
    def empty(cls): return cls.parse('')
class Other:
    def parse(self): pass
""",
                    "src/pkg/app.py": """from .base import Store as S
class Cache(S):
    async def fetch(self):
        return super().load('cached')
    def get(self):
        return self.parse('new')
def run():
    obj = Cache()
    return obj.get()
def direct():
    return S().load('x')
def unknown(obj):
    return obj.parse()
def ambiguous():
    obj = S()
    obj = Cache()
    return obj.get()
def typed(obj: S):
    return obj.load('test')
""",
                }
            ),
            True,
        )["project"]
        self.graph = self.project["graph"]
        self.nodes = {n["name"]: n for n in self.graph["symbols"]}
        self.edges = {
            (e["caller"], e["callee"], e["line"]) for e in self.graph["calls"]
        }

    def ask(self, q, prev=""):
        ctx = symbol_context("org/demo", SHA, self.project, q, prev)
        return answer(ctx, q, prev)

    def test_class_ownership_and_inheritance(self):
        self.assertEqual(self.nodes["pkg.app.Cache"]["bases"], ["pkg.base.Store"])
        self.assertEqual(self.nodes["pkg.app.Cache.fetch"]["owner"], "pkg.app.Cache")
        self.assertIn(("pkg.app.Cache.fetch", "pkg.base.Store.load", 4), self.edges)
        self.assertIn(("pkg.app.Cache.get", "pkg.base.Store.parse", 6), self.edges)
        self.assertNotIn(("pkg.app.Cache", "pkg.app.Cache.get", 5), self.edges)

    def test_receivers_and_construction(self):
        self.assertIn(("pkg.base.Store.load", "pkg.base.Store.parse", 4), self.edges)
        self.assertIn(("pkg.base.Store.empty", "pkg.base.Store.parse", 8), self.edges)
        self.assertIn(("pkg.base.Store.parse", "pkg.base.normalize", 6), self.edges)
        self.assertIn(("pkg.app.run", "pkg.app.Cache", 8), self.edges)
        self.assertIn(("pkg.app.run", "pkg.app.Cache.get", 9), self.edges)
        self.assertIn(("pkg.app.direct", "pkg.base.Store.load", 11), self.edges)
        self.assertIn(("pkg.app.typed", "pkg.base.Store.load", 19), self.edges)
        self.assertIn(("pkg.app.ambiguous", "pkg.app.Cache", 16), self.edges)
        self.assertFalse(
            any(
                a.endswith((".unknown", ".ambiguous"))
                and self.nodes[b]["kind"] == "method"
                for a, b, n in self.edges
            )
        )

    def test_method_lookup(self):
        self.assertEqual(self.ask("Explain parse")["strategy"], "clarify")
        self.assertFalse(self.ask("Explain Unknown.parse")["results"])
        result = self.ask("Who calls Store.parse?")
        self.assertIn("Store.load", result["answer"])
        self.assertNotIn("Other", result["answer"])
        self.assertNotIn("unknown", result["answer"])
        self.assertTrue(
            any(url.endswith("base.py#L4-L4") for url in result["citations"])
        )
        self.assertEqual(result["graph_target"], "pkg.base.Store.parse")

    def test_method_context_excludes_unrelated_classes(self):
        ctx = symbol_context("org/demo", SHA, self.project, "Explain Store.parse", "")
        self.assertEqual(ctx[0], "method")
        self.assertEqual(ctx[1][0]["first_line"], 6)
        self.assertEqual(len(ctx[1]), 1)
        result = self.ask("What does it call?", "Explain Store.parse")
        self.assertIn("pkg.base.normalize", result["answer"])
        self.assertNotIn("Other", result["answer"])

    def test_class_answers(self):
        result = self.ask("What methods does Store have?")
        self.assertIn("declares 3 methods", result["answer"])
        self.assertIn("Cache inherits", result["answer"])
        self.assertEqual(result["graph_target"], "pkg.base.Store")

    def test_retry_loop(self):
        self.project = inspect(
            archive(
                {
                    "pkg/retry.py": """class Reader:
    def choose(self, values):
        last = None
        for value in values:
            try:
                return int(value)
            except ValueError as err:
                last = err
        raise last
"""
                }
            ),
            True,
        )["project"]
        result = self.ask("Explain Reader.choose")
        self.assertIn("saves it and continues", result["answer"])
        self.assertIn("int(value)", result["answer"])
        self.assertTrue(result["citations"][0].endswith("#L4-L9"))
