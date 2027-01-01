from unittest import TestCase
from test_repository_evidence import project, ask
from repograph.walk import complete_nodes


class TraceQuality(TestCase):
    def test_long_listener(self):
        src = "export function listen(bus, save) {\n" + "  // context\n" * 82
        src += "  bus.on('data', (data) => { save(data); });\n}"
        p = project({"src/main.js": src})
        result = ask(p, "Trace listen through its callbacks")
        self.assertIn("callback for bus.on", result["answer"])
        self.assertIn("save(data)", result["answer"])
        self.assertIn("save(data)", result["results"][0]["snippet"])

    def test_mismatched_body(self):
        nodes = {
            "f": dict(
                file="f.py",
                name="f",
                line=1,
                end=81,
                code=["pass"] * 80,
                kind="function",
            )
        }
        result = complete_nodes(
            nodes, ["f"], [("f.py", "f", 1, "other\n" * 80 + "pass")]
        )
        self.assertEqual(result, nodes)

    def test_input_and_exception(self):
        p = project(
            {
                "jobs.py": """def retry(): pass
def execute(task):
    try: return task()
    except ValueError: raise
def runner(task):
    return execute(task)"""
            }
        )
        a = ask(p, "Trace how runner forwards the task through the retry loop.")[
            "answer"
        ]
        self.assertIn("runner returns the result of execute", a)
        self.assertIn("re-raises the active exception", a)
        self.assertNotIn("jobs.retry", a)

    def test_conditional_loop(self):
        p = project(
            {
                "lib.py": """class Store:
    def apply(self, keys, op):
        if keys is None:
            keys: list = list(self.tables)
        for k in keys:
            getattr(self.tables[k], op)()
"""
            }
        )
        a = ask(p, "Trace Store.apply through the loop")["answer"]
        for phrase in (
            "list(self.tables)",
            "for each k in keys",
            "getattr(self.tables[k], op)()",
        ):
            self.assertIn(phrase, a)

    def test_readme_example(self):
        p = project(
            {
                "README.md": "# Test\n\nThis package provides tools for\n[example][] applications.\n\n```python\nfrom lib import wrap\n\n@wrap()\ndef demo():\n    return 42\n```"
            }
        )
        a = ask(p, "What does this package do? Show an example.")["answer"]
        self.assertIn("example applications.", a)
        self.assertIn("return 42", a)

    def test_all_alternatives_survive(self):
        from repograph.execution import python_facts, web_facts

        cases = [
            web_facts(
                "demo.ts",
                "if (first) a(); else if (second) b(); else if (third) c(); else throw Error();",
            ),
            python_facts(
                "if first: a()\nelif second: b()\nelif third: c()\nelse: raise ValueError()"
            ),
        ]
        for facts in cases:
            failure = next(f for f in facts if f.kind == "raise")
            self.assertEqual(
                failure.condition, "not (first) and not (second) and not (third)"
            )

    def test_oversized_guard_is_omitted(self):
        from repograph.execution import python_facts, web_facts

        flag = "z" * 350
        for facts in [
            python_facts(f"if {flag}: raise ValueError()"),
            web_facts("demo.ts", f"if ({flag}) throw Error();"),
        ]:
            self.assertFalse(any(f.kind == "raise" for f in facts))
