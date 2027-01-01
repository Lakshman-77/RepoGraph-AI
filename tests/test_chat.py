import json
import os
import unittest
from unittest.mock import MagicMock, patch

from repograph.chat import answer, context, rank, references, render
from repograph.snapshot import inspect
from test_api import archive, SHA


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.data = archive(
            {
                "README.md": "A shipping library. Try ship().",
                "src/cart.py": "class Cart:\n    def send(self):\n        # ship()\n        return ship()\n",
                "src/main.py": "def ship():\n    return 'shipped'",
                "tests/test_cart.py": "def test_ship(): assert ship()",
                "ui/view #1.ts": "export const price = 12;",
                ".env": "TOKEN=private",
                "node_modules/demo.js": "skip",
                "pyproject.toml": "[project]\nname='shipping'",
            }
        )
        self.project = inspect(self.data, True)["project"]
        self.rows = self.project["rows"]
        self.hits = list(references("org/repo", SHA, self.rows))

    def test_project_scope(self):
        self.assertEqual(len({p for p, *_ in self.rows}), 6)
        self.assertNotIn("project", inspect(self.data))
        self.assertNotIn("private", json.dumps(self.project))
        self.assertEqual(
            rank(self.rows, "How does this repository work?")[0][0], "README.md"
        )
        self.assertEqual(rank(self.rows, "Explain Cart.send")[0][1], "Cart.send")
        self.assertTrue(
            rank(self.rows, "How is this project tested?")[0][0].startswith("tests/")
        )
        self.assertFalse(rank(self.rows, "Explain kubernetes"))
        self.assertTrue(rank(self.rows, "How does it work?", "Explain shipping"))

    def test_pinned_references(self):
        row = next(r for r in self.hits if r["name"] == "Cart.send")
        self.assertEqual(
            row["url"], f"https://github.com/org/repo/blob/{SHA}/src/cart.py#L2-L4"
        )
        self.assertIn("return ship()", row["snippet"])
        self.assertTrue(any("view%20%231.ts#L1-L1" in r["url"] for r in self.hits))

    @patch("repograph.search.connect")
    def test_ast_call_sites(self, connect):
        db = MagicMock()
        connect.return_value.__enter__.return_value = db
        db.execute.return_value.fetchone.return_value = (
            "org/repo",
            SHA,
            json.dumps(self.project),
        )
        kind, hits = context("a" * 64, "What directly calls ship?", "")
        self.assertEqual(kind, "call sites")
        self.assertEqual([r["first_line"] for r in hits], [4, 1])
        self.assertEqual(db.execute.call_args.args[1], ("a" * 64,))

    def test_untrusted_citations(self):
        paragraphs = [
            dict(text="bad", sources=[0]),
            dict(text="bad", sources=[99]),
            dict(text="bad [7]", sources=[1]),
            dict(text="valid", sources=[2, 2, 1]),
        ]
        lines, hits = render(paragraphs, self.hits)
        self.assertEqual(lines, ["valid [1] [2]"])
        self.assertEqual(hits, [self.hits[1], self.hits[0]])

    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    @patch("repograph.chat.generate")
    def test_fallback(self, generate):
        generate.return_value = []
        self.assertEqual(answer(("project", self.hits), "question", "")["results"], [])
        generate.return_value = [dict(text="bad", sources=[99])]
        self.assertEqual(
            answer(("project", self.hits), "question", "")["strategy"],
            "source excerpts",
        )


class ChatApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_streamed_preview_and_final_citations(self):
        import httpx
        from repograph.api import app

        hits = list(
            references("org/demo", SHA, [("file.py", "run", 1, "def run(): pass")])
        )
        with patch(
            "repograph.api.run_search_task", return_value=("project", hits)
        ), patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"}), patch(
            "repograph.chat.generate",
            return_value=[dict(text="run does nothing.", sources=[1])],
        ) as gen:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/chat?stream=true",
                    json={
                        "snapshot": "a" * 64,
                        "query": "What does it do?",
                        "previous": "Explain run",
                    },
                )
                preview, final = map(json.loads, response.text.splitlines())
                self.assertEqual(preview["preview"], hits)
                self.assertEqual(final["answer"], "run does nothing. [1]")
                self.assertEqual(final["citations"], [hits[0]["url"]])
                self.assertEqual(gen.call_args.args[2], "Explain run")
                self.assertEqual(
                    (
                        await client.post(
                            "/chat", json={"snapshot": "a" * 64, "query": " "}
                        )
                    ).status_code,
                    422,
                )

    def test_qualified_method_isolated_from_wrappers(self):
        project = inspect(
            archive(
                {
                    "api.py": "def request(): return Session().request()",
                    "client.py": "class Session:\n    def request(self): return 42",
                }
            ),
            True,
        )["project"]
        selected = rank(project["rows"], "Explain Session.request")
        self.assertEqual([n for _, n, _, _ in selected], ["Session.request"])

    def test_incomplete_model_sentence(self):
        hits = list(references("org/repo", SHA, [("a.py", "a", 1, "def a(): pass")]))
        text = "The function returns None. " + ("fragment " * 37) + "and"
        lines, _ = render([dict(text=text, sources=[1])], hits)
        self.assertEqual(lines, ["The function returns None. [1]"])

    def test_overview_avoids_mixing_same_named_methods(self):
        rows = [
            ["a.py", "A.read", 1, "    def read(self): pass"],
            ["b.py", "B.read", 1, "    def read(self): pass"],
        ]
        self.assertEqual(len(rank(rows, "How does this repository work?")), 1)

    def test_wrong_method_claim_falls_back_to_its_docstring(self):
        hits = list(
            references(
                "org/repo",
                SHA,
                [
                    (
                        "a.py",
                        "Base.load",
                        1,
                        'def load():\n    """Check the signature."""',
                    ),
                    ("b.py", "Timed.load", 1, "def load(timestamp): pass"),
                ],
            )
        )
        lines, _ = render(
            [dict(text="Base.load checks the timestamp.", sources=[1])], hits
        )
        self.assertIn("Check the signature.", lines[0])
        self.assertNotIn("timestamp", lines[0])


class SourceModeTests(unittest.TestCase):
    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    @patch("repograph.chat.generate")
    def test_drafts_are_skipped_even_when_model_is_configured(self, generate):
        hits = list(
            references("org/demo", SHA, [("main.py", "run", 4, "def run(): pass")])
        )
        for ctx in [("project", hits), ("function", hits, "run", [])]:
            result = answer(ctx, "Explain run", "", source_only=True)
            self.assertEqual(result["strategy"], "source excerpts")
            self.assertEqual(result["citations"], [hits[0]["url"]])
            self.assertIn("line 4", result["answer"])
        generate.assert_not_called()

    def test_partial_source_is_labeled(self):
        result = answer(
            (
                "resolved",
                [],
                dict(
                    strategy="repository evidence",
                    answer="Selected steps in source order\nIf ready, run returns 1.",
                ),
            ),
            "Trace run",
            "",
            source_only=True,
        )
        self.assertEqual(result["strategy"], "partial trace")
        self.assertIn("omits", result["answer"])
