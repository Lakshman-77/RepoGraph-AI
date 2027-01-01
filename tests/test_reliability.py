from unittest import TestCase
from repograph.chat import render
from repograph.reliability import proven_answer, gaps, consistent
from test_repository_evidence import project, ask


def snippet(code, path="main.py"):
    return dict(file=path, name="example", snippet=code, first_line=1)


class Reliability(TestCase):
    def test_pair(self):
        hit = snippet("def ready(x):\n    if not x: return False\n    return True")
        answer, _ = proven_answer("What does ready return?", [hit])
        self.assertIn("not x, ready returns False", answer)
        self.assertIn("Otherwise it returns True", answer)

    def test_js(self):
        code = "export function check(x: boolean) {if (!x) {throw new TypeError();} return true;}"
        self.assertIn(
            "throws TypeError",
            proven_answer("When does check throw?", [snippet(code, "a.ts")])[0],
        )

    def test_ambiguous(self):
        code = "def ready(x):\n    if x: return True\n    return False"
        self.assertIsNone(
            proven_answer(
                "What does ready return?", [snippet(code), snippet(code, "other.py")]
            )
        )
        self.assertIsNone(
            proven_answer("What does ready return?", [snippet(code, "test_main.py")])
        )
        self.assertIsNone(
            proven_answer("What does ready return?", [snippet(code + "\n    return 3")])
        )

    def test_orphan(self):
        self.assertFalse(
            render(
                [dict(text="It calls fake(). Otherwise it returns True.", sources=[1])],
                [snippet("return True")],
            )[0]
        )

    def test_conflict(self):
        self.assertFalse(
            consistent(
                "It does not throw if no message is provided.",
                [snippet("throw new Error(message)")],
            )
        )
        self.assertFalse(
            consistent(
                "It compresses all responses.", [snippet("// compresses all responses")]
            )
        )
        self.assertFalse(
            consistent(
                "AbortError triggers another attempt.",
                [snippet("if (err instanceof AbortError) { throw err; }")],
            )
        )

    def test_coverage(self):
        self.assertEqual(
            len(
                gaps(
                    "Compare left and right. Show an example and its result.",
                    "left is fast.",
                )
            ),
            3,
        )
        self.assertFalse(
            gaps("Show an example and its result.", "run(0) returns true.")
        )

    def test_setup(self):
        p = project(
            {
                "package.json": '{"name":"pkg","scripts":{"test":"node --test"}}',
                "README.md": "npm install pkg",
            }
        )
        self.assertEqual(
            ask(p, "How do I install the required PostgreSQL database?")["strategy"],
            "insufficient evidence",
        )

    def test_multiple(self):
        p = project({"package.json": '{"name":"pkg","scripts":{"test":"node --test"}}'})
        r = ask(p, "Which command runs the tests in package.json? Where is missing.py?")
        self.assertIn("node --test", r["answer"])
        self.assertIn("missing.py", r["answer"])
        self.assertEqual(len(r["citations"]), 1)
