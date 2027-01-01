from unittest import TestCase
from unittest.mock import patch
import os

from repograph.chat import answer, render, references
from repograph.planning import plan_query, retrieve_plan, role
from repograph.execution import python_facts, web_facts, index_files
from repograph.verification import supported_sentence
from repograph.evidence import repository_context
from test_repository_evidence import project, ask
from test_api import SHA


class PlanningTest(TestCase):
    def test_plan_has_separate_goals(self):
        p = plan_query(
            "What does readBuffer return when strict_mode is false and which error is raised first?",
            {},
        )
        self.assertEqual(set(p.tasks), {"order", "return", "branches", "errors"})
        self.assertIn("strict_mode", p.anchors)
        self.assertIn("readBuffer", p.anchors)

    def test_neighbor_tests_and_docs(self):
        p = project(
            {
                "main.py": "from helper import trim\ndef normalize_name(s):\n    return trim(s)\n",
                "helper.py": "def trim(text):\n    return text.strip()",
                "test_normal.py": 'assert normalize_name(" ") == ""',
                "README.md": "normalize_name removes spaces.",
                "CHANGELOG.md": "normalize_name was deprecated.",
            }
        )
        plan = plan_query(
            "What happens when normalize_name gets empty input?", p["graph"]
        )
        rows, _ = retrieve_plan(plan, p)
        self.assertEqual(
            {r[0] for r in rows},
            {"main.py", "helper.py", "test_normal.py", "README.md"},
        )
        self.assertEqual(role("src/index.test-d.ts"), "test")
        self.assertEqual(role("src/index.d.ts"), "documentation")

    def test_no_legacy_history_only(self):
        for file in ["CHANGELOG.md", "history.rst"]:
            self.assertFalse(
                supported_sentence(
                    "It uses uppercase.",
                    [dict(file=file, snippet="It uses uppercase.")],
                )
            )

    def test_conditions_and_exceptions(self):
        facts = list(
            python_facts(
                "def lookup(x):\n    if x:\n        return 7\n    else:\n        raise KeyError(x)"
            )
        )
        self.assertEqual(
            [(f.kind, f.condition) for f in facts],
            [("return", "x"), ("raise", "not (x)")],
        )
        self.assertFalse(list(python_facts("def (")))

    def test_typescript_conditions(self):
        facts = list(
            web_facts(
                "index.ts",
                'function get(x: number){ if (x<1) throw Error("bad"); else return x; }',
            )
        )
        self.assertTrue(any(f.kind == "raise" and "x<1" in f.condition for f in facts))
        self.assertTrue(any(f.kind == "return" and "not" in f.condition for f in facts))

    def test_reconstruct_blank_lines_and_limit(self):
        self.assertEqual(
            index_files([("a", "a", 3, "return b")], ["a"])["a"], ["", "", "return b"]
        )
        self.assertNotIn("x", index_files([("x", "x", 20000, "skip")], ["x"]))

    def test_verifier_requires_local_proof(self):
        hits = list(
            references(
                "r/p",
                SHA,
                [
                    ("test.ts", "spec", 1, "expect(request.options()).toBe(405);"),
                    ("a.py", "handler", 7, 'if method == "POST": return 405'),
                ],
            )
        )
        statement = "POST returns 405."
        self.assertFalse(render([dict(text=statement, sources=[1])], hits)[0])
        self.assertTrue(render([dict(text=statement, sources=[2])], hits)[0])
        self.assertFalse(supported_sentence("It returns false.", hits))

    def test_scope_and_order(self):
        self.assertFalse(
            supported_sentence(
                "The default is strict.",
                [
                    dict(
                        file="README.md",
                        snippet="Preview mode only: the default is strict.",
                    )
                ],
            )
        )
        code = [dict(file="a.js", snippet="firstStep(); lastStep();")]
        self.assertFalse(supported_sentence("lastStep runs before firstStep.", code))
        self.assertTrue(supported_sentence("firstStep runs before lastStep.", code))

    def test_source_based_comparison(self):
        p = project(
            {
                "filters.py": 'class ByDate:\n    """Sort by date."""\nclass BySize:\n    """Sort by size."""'
            }
        )
        result = ask(p, "Compare ByDate versus BySize")
        self.assertIn("Sort by date", result["answer"])
        self.assertIn("Sort by size", result["answer"])

    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    @patch("repograph.chat.generate")
    def test_planned_route(self, gen):
        p = project(
            {
                "a.py": "def find_name(x):\n    if not x:\n        return False\n    return True"
            }
        )
        q = "What does find_name return if the argument is empty?"
        ctx = repository_context("r/p", SHA, p, q)
        self.assertEqual(ctx[0], "planned")
        gen.return_value = [
            {
                "text": "It returns False for empty input. It calls invented_helper.",
                "sources": [1],
            }
        ]
        result = answer(ctx, q, "")
        self.assertIn("False", result["answer"])
        self.assertNotIn("invented_helper", result["answer"])
        self.assertIn("branches", result["plan"]["tasks"])
