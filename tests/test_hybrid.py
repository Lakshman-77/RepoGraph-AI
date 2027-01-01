from unittest import TestCase
from repograph.hybrid import rank
from repograph.search import definitions_for_index, chunks
from test_repository_evidence import project
from test_search import tokenize


def hit(name, score=0.5, path="main.py"):
    return dict(name=name, file=path, score=score, snippet="process invoice")


class HybridTests(TestCase):
    def test_class_method_only(self):
        p = project(
            {"jobs.py": "class Queue:\n    def deliver(self):\n        return 1"}
        )
        defs = definitions_for_index([], p)
        self.assertEqual(
            {d["name"] for d in defs}, {"jobs.Queue", "jobs.Queue.deliver"}
        )
        pieces = list(chunks(defs, tokenize))
        h = next(c for c in pieces if c["name"].endswith("deliver"))
        self.assertEqual((h["first"], h["last"]), (2, 3))
        self.assertIn("Queue deliver", h["text"])

    def test_dedup_preserves_full_code(self):
        fn = dict(file="test.py", name="test.run", code=["def run():", "    pass"])
        p = {"graph": {"symbols": [dict(fn, code=fn["code"][:1], kind="function")]}}
        self.assertEqual(definitions_for_index([fn], p), [fn])

    def test_production_before_example(self):
        hits = [
            hit("sample.invoice", 0.74, "examples/demo.py"),
            hit("core.invoice"),
            hit("core.invoice", 0.45),
            hit("tests.invoice", 0.8, "tests/test_x.py"),
        ]
        answers = rank("invoice", hits, {}, 4)
        self.assertEqual(answers[0]["name"], "core.invoice")
        self.assertEqual(len(answers), 3)

    def test_neighbor_bonus_from_production(self):
        hits = [hit("m.a"), hit("m.b"), hit("m.save")]
        graph = dict(calls=[dict(caller="m.b", callee="m.save")])
        self.assertEqual(
            [x["name"] for x in rank("save", hits, graph, 2)], ["m.save", "m.b"]
        )

    def test_qualified_method(self):
        self.assertEqual(
            rank(
                "How does A.save work?",
                [hit("m.B.save", 0.8), hit("m.A.save", 0.2)],
                {},
                1,
            )[0]["name"],
            "m.A.save",
        )

    def test_concise_keeps_conditional_returns_together(self):
        from repograph.focus import concise

        body = "\n".join(
            ["If disabled, the following branch applies.", "  run returns None."]
            + [f"run calls config.setdefault('k{i}', 0)." for i in range(12)]
            + ["run returns response."]
        )
        result = concise(body, "What does run return?")
        self.assertIn("12 keys", result)
        self.assertIn("If disabled", result)
        self.assertIn("returns response", result)
        self.assertLess(len(result), len(body))

    def test_assertion(self):
        from test_python_chat import ask

        a = ask(
            {
                "a.py": "def process(batch):\n    assert batch, 'empty'\n    return len(batch)"
            },
            "What happens when process is called without a batch of items?",
        )
        self.assertIn("With assertions enabled", a["answer"])
        self.assertIn("AssertionError", a["answer"])

    def test_retrieval_metric_requires_path_and_name(self):
        from evaluation.repository_review import score_search

        target = ["main.py", "main.save"]
        self.assertEqual(
            score_search(target, [hit("main.save", path="wrong.py")])[
                "reciprocal_rank"
            ],
            0,
        )
        result = score_search(target, [hit("other.save"), hit("main.save")])
        self.assertFalse(result["hit1"])
        self.assertTrue(result["hit5"])
        self.assertEqual(result["reciprocal_rank"], 0.5)
