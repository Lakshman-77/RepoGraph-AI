from unittest import TestCase
from unittest.mock import patch
import json
from test_api import archive, SHA
from repograph.snapshot import inspect
from repograph.chat import answer, context, render
from repograph.workspaces import source
from repograph.evidence import repository_context


def notebook(src, output=""):
    return json.dumps(
        {
            "cells": [
                {"cell_type": "markdown", "source": ["# Experiment"]},
                {
                    "cell_type": "code",
                    "source": src,
                    "outputs": [
                        {"output_type": "stream", "text": output},
                        {
                            "output_type": "display_data",
                            "data": {
                                "text/html": "<script>never</script>",
                                "image/png": "binary-image",
                            },
                        },
                    ],
                },
            ]
        }
    )


def project(files):
    return inspect(archive(files), True)["project"]


def ask(p, q, prev=""):
    ctx = repository_context("org/demo", SHA, p, q, prev)
    return answer(ctx, q, prev)


class RepositoryTests(TestCase):
    def setUp(self):
        self.p = project(
            {
                "analysis.ipynb": notebook(
                    "raise Exception('must not run')\nX_train,X_test,y_train,y_test=train_test_split(X,y,test_size=.25,random_state=19)",
                    "Test Accuracy: 0.8375\nprivate table data\n",
                ),
                "raw.csv": 'text,label\n"example, secret",4\n"two\nlines",2\n',
                "README.md": "# Example\n\nComparison\n|analysis| 72–77% |",
                "requirements.txt": "numpy\nscipy>=1.4\n",
            }
        )

    def test_no_row_or_html_storage(self):
        text = json.dumps(self.p)
        for keyword in (
            "example, secret",
            "private table data",
            "binary-image",
            "<script>",
        ):
            self.assertNotIn(keyword, text)
        a = ask(self.p, "What is the shape of raw.csv?")
        self.assertIn("2 nonempty data rows × 2 columns", a["answer"])
        self.assertNotIn("#L", a["citations"][0])
        self.assertIn(
            "2 nonempty",
            ask(self.p, "What columns does it have?", "Show raw.csv")["answer"],
        )

    def test_notebook_scope_and_evidence(self):
        a = ask(self.p, "What random seed and split does analysis.ipynb use?")
        self.assertIn("random_state=19", a["answer"])
        self.assertIn("Cell 2", a["results"][0]["location"])
        self.assertTrue(a["citations"][0].endswith("/analysis.ipynb"))
        with patch(
            "repograph.workspaces.read_project", return_value=("a", SHA, self.p)
        ):
            body = "\n".join(source(SHA, "analysis.ipynb")["lines"])
            self.assertIn("Cell 2 · code", body)
            self.assertIn("Cell 2 · saved output", body)
            self.assertIn("random_state=19", body)

    def test_cross_checks(self):
        a = ask(self.p, "What is the test accuracy?")
        self.assertIn("83.75%", a["answer"])
        self.assertIn("outside", a["answer"])
        self.assertEqual(
            {r["file"] for r in a["results"]}, {"README.md", "analysis.ipynb"}
        )

    def test_absence(self):
        for q in ("Where is model.pkl?", "Which Flask API endpoint handles inference?"):
            a = ask(self.p, q)
            self.assertEqual(a["strategy"], "insufficient evidence")
            self.assertEqual(a["citations"], [])

    @patch("repograph.search.connect")
    def test_chat_priority(self, connect):
        connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (
            "a/b",
            SHA,
            json.dumps(self.p),
        )
        q = "What are the dependencies?"
        with patch("repograph.chat.generate", side_effect=AssertionError):
            a = answer(context(SHA, q, ""), q, "")
        self.assertIn("scipy>=1.4", a["answer"])
        self.assertTrue(a["citations"][0].endswith("requirements.txt#L1-L3"))

    def test_package_and_project(self):
        p = project(
            {
                "package.json": json.dumps({"scripts": {"test": "vitest run"}}),
                "pyproject.toml": '[project]\ndependencies = ["pandas>=2"]',
            }
        )
        self.assertIn("vitest run", ask(p, "Which command runs the tests?")["answer"])
        self.assertIn(
            "pandas>=2", ask(p, "List dependencies in pyproject.toml")["answer"]
        )

    def test_guard(self):
        hits = [
            dict(name="readme", file="README.md", snippet="230 samples. Use tool.py")
        ]
        for text in (
            "It has 30 samples.",
            "Run app.py.",
            "Read model.pkl.",
            "Accuracy is 98.66%.",
        ):
            self.assertEqual(render([dict(text=text, sources=[1])], hits)[0], [])
        self.assertTrue(
            render([dict(text="It has 230 samples.", sources=[1])], hits)[0]
        )

    def test_large_cell_unknown_files_and_broken_inputs(self):
        report = inspect(
            archive(
                {
                    "z.ipynb": notebook("print(1)\n" + " " * 600000),
                    "bad.ipynb": "not json",
                    "empty.csv": "",
                    "data.bin": "binary",
                    "notes.md": "notes",
                }
            ),
            True,
        )
        p = report["project"]
        self.assertIn("z.ipynb", {r[0] for r in p["rows"]})
        self.assertIn(
            "bad.ipynb", ask(p, "What files are missing from the index?")["answer"]
        )
        self.assertGreaterEqual(len(report["warnings"]), 2)

    def test_distinguish_table_text_from_feature_importance(self):
        p = project({"tutorial.ipynb": notebook("print('example')", "1. score: 0.98")})
        self.assertIsNone(
            repository_context("a", SHA, p, "What are the important features?")
        )

    def test_report_pages(self):
        with patch(
            "repograph.artifacts.pdf",
            return_value=[
                ("Page 3", 3, "Conclusion. The approach uses resampling.", False)
            ],
        ):
            p = project({"study.pdf": b"fixture"})
        a = ask(p, "Where does the PDF mention resampling?")
        self.assertIn("page 3", a["answer"])
        self.assertTrue(a["citations"][0].endswith("study.pdf"))

    def test_section_skips_contents(self):
        rows = [
            ("notes.pdf", "Page 1", 1, "Conclusion .... 31"),
            (
                "notes.pdf",
                "Page 31",
                31,
                "Conclusion\nOur evaluation showed that the proposed method works for this small sample only.",
            ),
        ]
        a = ask({"rows": rows}, "What does the report conclude?")
        self.assertIn("small sample", a["answer"])
        self.assertNotIn("....", a["answer"])

    def test_markdown_lesson(self):
        rows = [
            ("learn.ipynb", "Cell 1 · markdown", 1, "# Resampling methods"),
            (
                "learn.ipynb",
                "Cell 2 · markdown",
                2,
                "Goal: measure uncertainty across samples",
            ),
        ]
        self.assertIn(
            "uncertainty",
            ask({"rows": rows}, "What is the purpose of resampling in this course?")[
                "answer"
            ],
        )

    def test_doc_option_scope(self):
        rows = [
            (
                "README.md",
                "README.md",
                21,
                "### lifecycle\nOnly for `runAll`\nDefault: true\nWhen enabled, concurrent tasks finish.",
            )
        ]
        a = ask({"rows": rows}, "How does runAll handle concurrent tasks?")
        self.assertIn("enabled", a["answer"])
        self.assertIsNone(
            repository_context(
                "org/demo",
                SHA,
                {"rows": rows},
                "How does runOne handle concurrent tasks?",
            )
        )

    def test_notebook_function_only(self):
        p = project(
            {"nb.ipynb": notebook("def normalize(x):\n    return x.strip()\nother=20")}
        )
        a = ask(p, "How does normalize work?")
        self.assertIn("x.strip()", a["answer"])
        self.assertNotIn("other", a["answer"])

    def test_comparison_preserves_inclusive_boundaries(self):
        from repograph.chat import supported_literals

        self.assertFalse(
            supported_literals("Size must be greater than limit.", "size >= limit")
        )
        self.assertTrue(
            supported_literals("Size must be at least 10.", "size must be at least 10.")
        )
