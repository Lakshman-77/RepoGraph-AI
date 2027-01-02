import os
from unittest import TestCase
from unittest.mock import patch

from repograph.chat import answer, references
from repograph.investigation import assemble, collect, intent, verify
from test_api import SHA
from test_repository_evidence import project


class InvestigationTests(TestCase):
    q = "What happens if run receives empty input?"

    def setUp(self):
        self.p = project(
            {
                "app.py": "def run(x):\n    if not x:\n        raise ValueError('empty')\n    return clean(x)\n\ndef clean(x):\n    return x.strip()",
                "README.md": "To normalize whitespace, use clean().",
            }
        )
        self.hit = next(
            references(
                "owner/tool", SHA, [next(r for r in self.p["rows"] if r[1] == "run")]
            )
        )
        self.candidate = dict(
            answer="If x is empty, run raises ValueError.", sources=[1]
        )

    def test_direct_routes(self):
        for q in (
            "Where is parse defined?",
            "What does this repository do?",
            "What columns are in the CSV?",
        ):
            self.assertIsNone(intent(q))
        self.assertEqual(intent("How can I load a record?"), "usage")

    def test_semantic_ranking(self):
        def score(query, rows):
            return [1 if r[0] == "README.md" else 0 for r in rows]

        hits, edges = collect("owner/tool", SHA, self.p, self.q, "behavior", score)
        self.assertEqual(hits[0]["file"], "README.md")
        self.assertTrue(any("clean" in edge and "run" in edge for edge in edges))
        self.assertTrue(all(SHA in h["url"] for h in hits))

    def test_grounded_claim(self):
        text, hits = verify(self.candidate, [self.hit], self.q, "behavior")
        self.assertIn("raise ValueError('empty')", text)
        self.assertEqual(hits, [self.hit])

    def test_wrong_citation(self):
        for ids in ([], [0], [True], [2], [1, 1], ["1"], [-1]):
            self.assertIsNone(
                verify(
                    dict(self.candidate, sources=ids), [self.hit], self.q, "behavior"
                )
            )

    def test_wrong_claim(self):
        for text in (
            "run raises KeyError.",
            "run returns False.",
            "run raises ValueError. [1]",
        ):
            self.assertIsNone(
                verify(
                    dict(self.candidate, answer=text), [self.hit], self.q, "behavior"
                )
            )

    def test_mutation_contradiction(self):
        hit = dict(
            self.hit, snippet="Return a new copy leaving the original untouched."
        )
        self.assertIsNone(
            verify(
                dict(answer="It changes the original copy.", sources=[1]),
                [hit],
                "Does copy change the original?",
                "behavior",
            )
        )

    def test_test_alone_is_not_public_contract(self):
        hit = dict(self.hit, file="tests/test_run.py")
        self.assertIsNone(verify(self.candidate, [hit], self.q, "behavior"))

    @patch("repograph.investigation.draft")
    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    def test_source_only_does_not_send(self, draft):
        ctx = assemble("owner/tool", SHA, self.p, self.q, ("project", [self.hit]))
        self.assertEqual(ctx[0], "investigate")
        answer(ctx, self.q, "", source_only=True)
        draft.assert_not_called()

    @patch("repograph.investigation.draft", side_effect=ValueError)
    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    def test_model_error(self, draft):
        ctx = assemble("owner/tool", SHA, self.p, self.q, ("project", [self.hit]))
        ctx[2]["semantic"] = True
        result = answer(ctx, self.q, "")
        draft.assert_called_once()
        self.assertIn("No verified model", result["answer"])
