from unittest import TestCase
from test_repository_evidence import project, ask
from repograph.walk import implementation_hits, outcomes
from repograph.planning import role


class WalkTest(TestCase):
    def test_cross_module(self):
        p = project(
            {
                "start.py": "from middle import convert\ndef submit(x):\n    return convert(x)",
                "middle.py": "from end import finish\ndef convert(x):\n    return finish(x.strip())",
                "end.py": "def finish(y):\n    if not y: raise ValueError('empty')\n    return y.upper()",
            }
        )
        r = ask(p, "How does submit process its input?")
        self.assertIn("middle.convert", r["answer"])
        self.assertIn("ValueError", r["answer"])
        self.assertIn("return y.upper()", r["answer"])
        self.assertEqual(
            {h["file"] for h in r["results"]}, {"start.py", "middle.py", "end.py"}
        )

    def test_same_name(self):
        p = project(
            {
                "a.py": "class Source:\n    def read(self, value):\n        if not value: raise ValueError()\n        return value.strip()\nclass Cache:\n    def read(self, value):\n        raise KeyError()"
            }
        )
        r = ask(p, "How does Source.read handle a missing value?")
        self.assertIn("ValueError", r["answer"])
        self.assertNotIn("KeyError", r["answer"])
        self.assertTrue(all(h["name"].endswith("Source.read") for h in r["results"]))

    def test_method_chain(self):
        p = project(
            {
                "a.ts": "export class Job {\n run(x: string) {return this.clean(x);}\n clean(x: string) {return this.finish(x.trim());}\n finish(y: string) {return y.toUpperCase();}\n}"
            }
        )
        r = ask(p, "Trace Job.run through its helpers")
        self.assertIn("Job.finish", r["answer"])
        self.assertIn("toUpperCase", r["answer"])

    def test_implementation(self):
        for f in (
            "bench/index.js",
            "perf/bench.py",
            "benchmark/run.js",
            "fixtures/demo.js",
        ):
            self.assertEqual(role(f), "reference")
        rows = [
            dict(file="bench/index.js", snippet="throw Error()"),
            dict(file="main.js", snippet="// throw Error()\nreturn 42"),
        ]
        self.assertEqual(
            implementation_hits("What happens if empty?", rows),
            [dict(file="main.js", snippet="\nreturn 42")],
        )
        self.assertEqual(
            implementation_hits("How does this benchmark work?", rows), rows
        )

    def test_nested(self):
        for path, code in [
            ("x.py", "def outer():\n    def inner(): return 12\n    return inner"),
            ("x.js", "function outer() { return list.map(x => {return 12;}); }"),
        ]:
            self.assertFalse(list(outcomes(dict(file=path, code=code.splitlines()))))

    def test_named_target_excludes_sibling(self):
        p = project(
            {
                "a.py": "def start_job(x):\n    side(x)\n    return stage(x)\ndef stage(x): return finish(x)\ndef finish(x): return x.strip()\ndef side(x): return x.upper()"
            }
        )
        r = ask(p, "Trace from start_job to finish")
        self.assertIn("a.stage", r["answer"])
        self.assertNotIn("a.side", r["answer"])
        self.assertIn("return x.strip()", r["answer"])

    def test_production_bench_class(self):
        self.assertEqual(role("src/bench.ts"), "implementation")

    def test_same_owner_comparison(self):
        p = project(
            {
                "a.py": "class Service:\n    def run(self): return 1\n    def runSync(self): return 2\nclass Other:\n    def runSync(self): return 3"
            }
        )
        r = ask(p, "Compare run and runSync in Service")
        self.assertIn("return 1", r["answer"])
        self.assertIn("return 2", r["answer"])
        self.assertNotIn("return 3", r["answer"])

    def test_symbol_navigation_remains_available(self):
        from repograph.walk import explain

        for q in ("Explain Serializer.loads", "What does Serializer.loads call?"):
            self.assertIsNone(explain(None, {}, None, [], q))

    def test_inspector_prompt_keeps_graph_target(self):
        p = project(
            {
                "jobs.py": (
                    "def finish(value): return value\n"
                    "def process(value): return finish(value)\n"
                    """class Worker:
    def run(self, values):
        last = None
        for value in values:
            try:
                return process(value)
            except ValueError as err:
                last = err
        raise last
"""
                )
            }
        )
        import json
        from unittest.mock import patch
        from repograph.chat import answer, context

        q = "Explain jobs.Worker.run and how it works."
        with patch("repograph.search.connect") as connect:
            db = connect.return_value.__enter__.return_value
            db.execute.return_value.fetchone.return_value = (
                "org/demo",
                "b" * 40,
                json.dumps(p),
            )
            r = answer(context("a" * 64, q, ""), q, "")
        self.assertEqual(r.get("graph_target"), "jobs.Worker.run")
        self.assertEqual(r["strategy"], "symbol")
