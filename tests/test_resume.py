import unittest
from unittest.mock import patch
from fastapi import HTTPException
from repograph.api import resume_workspace
from repograph.workspaces import reopen, source


class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.project = {
            "workspace": {"functions": [], "calls": [], "warnings": [], "stats": {}},
            "graph": {"version": 2},
            "rows": [["a.py", "f", 3, "def f():\n    pass"], ["b.py", "f", 1, "other"]],
        }
        self.record = ("org/repo", "f" * 40, self.project)

    def test_resume_local_revision(self):
        with patch("repograph.workspaces.read_project", return_value=self.record):
            result = reopen("a" * 64)
        self.assertEqual(result["commit"], self.record[1])
        self.assertEqual(result["inventory"]["files"], ["a.py", "b.py"])
        self.assertNotIn("rows", result)

    def test_file_lines_preserved_and_paths_exact(self):
        with patch("repograph.workspaces.read_project", return_value=self.record):
            self.assertEqual(
                source("a" * 64, "a.py")["lines"], ["", "", "def f():", "    pass"]
            )
            self.assertIsNone(source("a" * 64, "../a.py"))

    def test_missing_or_outdated_snapshot(self):
        for record in [None, ("org/repo", "f" * 40, {"rows": []})]:
            with patch("repograph.workspaces.read_project", return_value=record):
                self.assertIsNone(reopen("a" * 64))
        with self.assertRaises(HTTPException) as error:
            resume_workspace("invalid")
        self.assertEqual(error.exception.status_code, 422)
