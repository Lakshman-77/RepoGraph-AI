from unittest import TestCase

from test_api import SHA, archive
from repograph.evidence import repository_context
from repograph.chat import answer
from test_repository_evidence import ask, notebook, project
from repograph.snapshot import inspect


class SourceAnswerTests(TestCase):
    def setUp(self):
        self.files = {
            "split.ipynb": notebook("pd.concat(parts).to_csv('train.csv')"),
            "forest.ipynb": notebook("x = pd.read_csv('./train.csv')\nmodel.fit(x, y)"),
        }
        self.query = "Trace the CSV across notebooks to forest"

    def trace(self):
        ctx = repository_context("org/demo", SHA, project(self.files), self.query, "")
        result = answer(ctx, self.query, "", source_only=True) if ctx else None
        return result["answer"] if result else ""

    def test_literal_handoff(self):
        text = self.trace()
        self.assertIn("writes train.csv", text)
        self.assertIn("forest.ipynb reads", text)
        self.assertIn("runtime verification", text)

    def test_ambiguous_writer(self):
        self.files["other.ipynb"] = self.files["split.ipynb"]
        self.assertNotIn("writes train.csv", self.trace())

    def test_dynamic_path(self):
        self.files["split.ipynb"] = notebook("data.to_csv(filename)")
        self.assertNotIn("writes train.csv", self.trace())

    def test_unknown_target(self):
        self.query = "Trace the CSV across notebooks to catboost"
        self.assertNotIn("writes train.csv", self.trace())

    def test_documented_error(self):
        p = project(
            {
                "registry.py": 'def register(plugin):\n    """If the plugin is already registered, raises a ValueError."""'
            }
        )
        self.assertIn(
            "ValueError",
            ask(p, "What happens if I register the same plugin twice?")["answer"],
        )

    def test_key_example(self):
        p = project({"README.md": "doc = parse(file)\nprint(doc['author'])"})
        self.assertIn(
            "doc['author']", ask(p, "How do I read the author from a file?")["answer"]
        )

    def test_branches(self):
        p = project(
            {
                "parse.py": "def parse(text_mode):\n    if text_mode == 'upper':\n        return 'A'\n    if text_mode == 'lower':\n        return 'a'"
            }
        )
        text = ask(p, "What happens when I enable text_mode?")["answer"]
        self.assertIn("returns 'A'", text)
        self.assertIn("returns 'a'", text)

    def test_wrapper(self):
        p = project(
            {
                "app.py": "def clean(data):\n    return data.strip()\ndef parse(data):\n    result = clean(data)\n    return result\ndef load(data):\n    return parse(data)"
            }
        )
        text = ask(p, "How does load() process data?")["answer"]
        self.assertIn("parse(data)", text)
        self.assertIn("clean(data)", text)

    def test_size_limit(self):
        data = archive({"huge.py": "#" * 524289, "small.py": "def ok(): pass"})
        with self.assertRaisesRegex(ValueError, "limits"):
            inspect(data, True)
        result = inspect(data, True, python_only=True)
        self.assertIn("huge.py", result["warnings"][0])
        self.assertEqual({r[0] for r in result["project"]["rows"]}, {"small.py"})
