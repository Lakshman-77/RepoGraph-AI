"""Workspace routing, with both neural services unavailable."""

import json
import unittest
from unittest.mock import patch

from repograph.chat import answer, context
from repograph.intent import asks_summary, introduction
from test_api import SHA
from test_repository_evidence import project

README = "# Parcel\n\n[![CI](badge)](url)\n\nTrack deliveries across multiple carriers."
BOOK = json.dumps(
    {
        "cells": [
            {
                "cell_type": "code",
                "source": "# train model\nclf = RandomForestClassifier()\nclf.fit(X, y)",
            }
        ]
    }
)


def ask(files, question, previous=""):
    p = project(files)
    with patch("repograph.search.connect") as connect, patch(
        "repograph.router.definitions", return_value={}
    ), patch("repograph.intent.semantic_summary", return_value=False), patch(
        "repograph.intent.related", return_value=[]
    ), patch.dict(
        "os.environ", {"REPOGRAPH_LLM_URL": ""}
    ):
        connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (
            "org/parcel",
            SHA,
            json.dumps(p),
        )
        return answer(context("0" * 64, question, previous), question, previous)


class PythonChatTests(unittest.TestCase):
    def test_brief(self):
        for q in (
            "explain the repo in brief",
            "what is repo doing",
            "What does this project do?",
            "TL;DR",
            "What is this codebase about?",
            "Give me a brief overview of the app",
            "Summarise this repository in plain English",
        ):
            with self.subTest(q=q):
                response = ask(
                    {"README.md": README, "train.ipynb": BOOK},
                    q,
                    "Which columns are used?",
                )
                self.assertIn("Track deliveries", response["answer"])
                self.assertIn("README.md#L5-L5", response["citations"][0])
                self.assertIn("Cell 1", response["results"][1]["location"])

    def test_scope(self):
        files = {
            "README.md": README,
            "app.py": "def track_order(x): return x",
            "ui.ts": "export function drawMap() { return 5 }",
        }
        for q in (
            "Where is the JavaScript code?",
            "Explain drawMap",
            "How does the TypeScript implementation work?",
        ):
            with self.subTest(q=q):
                r = ask(files, q)
                self.assertIn("Python", r["answer"])
                self.assertFalse(r["citations"])
        r = ask(files, "Where is track order implemented?")
        self.assertIn("app.py · line 1 defines track_order", r["answer"])

    def test_docs_across_languages(self):
        for path in [
            "README",
            "readme",
            "README.rst",
            "README.txt",
            "README.markdown",
            "docs/ReadMe.md",
        ]:
            files = {path: README, "main.rs": "fn main() {}"}
            r = ask(files, "Explain this Rust project in brief")
            self.assertIn("Track deliveries", r["answer"])
            self.assertEqual(r["results"][0]["file"], path)
            self.assertIn(
                "Python",
                ask(files, "Where is the tracking feature implemented?")["answer"],
            )

    def test_notebook_lookup(self):
        r = ask({"train.ipynb": BOOK}, "Where is random forest implemented?")
        self.assertIn("cell 1 calls RandomForestClassifier", r["answer"])
        self.assertTrue(r["citations"][0].endswith("train.ipynb"))

    def test_comments_not_calls(self):
        r = ask(
            {
                "a.py": "# save_order()\nx='save_order()'\n",
                "b.py": "def submit():\n    save_order()",
            },
            "Where is save order implemented?",
        )
        self.assertIn("b.py · line 2 calls save_order", r["answer"])
        self.assertEqual(len(r["citations"]), 1)

    def test_csv_scope(self):
        r = ask(
            {
                "data/raw/a.csv": "label,score\nprivate,1",
                "data/processed/b.csv": "out\nother",
            },
            "What are the columns in the raw csv?",
        )
        self.assertIn("label, score", r["answer"])
        self.assertNotIn("private", str(r))
        self.assertEqual(len(r["citations"]), 1)

    def test_avoid_broadening(self):
        for q in [
            "Summarize the report.pdf",
            "Where is the feature implemented?",
            "What dependencies does this project use?",
            "How does the project handle failed payments?",
        ]:
            self.assertFalse(asks_summary(q))

    def test_document_boundaries(self):
        row = introduction(
            [
                ("README.md", "README.md", 1, "# Demo\n```python\n"),
                (
                    "README.md",
                    "README.md",
                    21,
                    "irrelevant code goes here\n```\nProvides a search engine.",
                ),
            ]
        )
        self.assertEqual(row[2:], (23, "Provides a search engine."))

    def test_report_overview(self):
        from repograph.evidence import repository_context

        p = {
            "manifest": ["report.pdf"],
            "rows": [
                ("report.pdf", "Page 1", 1, "Title"),
                (
                    "report.pdf",
                    "Page 2",
                    2,
                    "Abstract\nThe project explores a forecasting method.",
                ),
            ],
            "calls": {},
        }
        r = repository_context("org/parcel", SHA, p, "Summarize the PDF report")[2]
        self.assertIn("page 2", r["answer"])
        self.assertIn("forecasting", r["answer"])
