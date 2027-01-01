from unittest import TestCase
from test_python_chat import ask
from repograph.focus import target
from repograph.discovery import ranked
from repograph.evidence import Evidence
from test_repository_evidence import project


class Explanations(TestCase):
    def test_reassigned_default(self):
        result = ask(
            {
                "item.py": "def add(child, name=None):\n    if name is None:\n        name = child.key()\n    return name"
            },
            "How does add handle name if omitted?",
        )
        self.assertIn("initially defaults to None", result["answer"])
        self.assertIn("sets name to child.key()", result["answer"])
        self.assertEqual(result["results"][-1]["last_line"], 3)

    def test_context(self):
        data = {
            "a.load": {
                "code": ["def load(schema, validator): return validator(schema)"]
            },
            "b.load": {"code": ["def load(path): return open(path)"]},
        }
        self.assertEqual(
            target("Trace how load selects a schema validator", data), "a.load"
        )
        self.assertIsNone(target("Trace how load works", data))

    def test_parallel_methods(self):
        r = ask(
            {
                "page.py": "class A:\n    def render(self): return 2\nclass B:\n    def render(self): return 5"
            },
            "Trace how A.render works and how B.render works",
        )
        self.assertIn("returns 2", r["answer"])
        self.assertIn("returns 5", r["answer"])
        self.assertNotIn("→", r["answer"])

    def test_wrapper(self):
        r = ask(
            {
                "auth.py": "def protect(view):\n    def inner():\n        if blocked(): return deny()\n        return view()\n    return inner"
            },
            "Trace how protect wraps a view",
        )
        self.assertIn("If blocked(), inner returns deny()", r["answer"])
        self.assertEqual(r["answer"].count("deny()"), 1)
        self.assertIn("protect returns inner", r["answer"])
        self.assertNotIn("def inner", r["answer"])

    def test_semantic_evidence(self):
        graph = project(
            {
                "main.py": "def save_invoice(data): return persist(data)",
                "tests/test_save.py": "def save_invoice(): pass",
            }
        )["graph"]
        hits = [dict(name="main.save_invoice", file="main.py", score=0.71)]
        ev = Evidence("org/demo", "a" * 40)
        result = ranked(
            ev, graph, "Where is invoice storage implemented?", lambda q: hits
        )
        self.assertIn("main.save_invoice", result[2]["answer"])
        self.assertFalse(
            ranked(
                Evidence("org/demo", "a" * 40),
                graph,
                "Where is encryption implemented?",
                lambda q: hits,
            )
        )
