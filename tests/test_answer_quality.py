import ast
from unittest import TestCase

from repograph.ml import classify, inspect_sources
from repograph.overview import describe
from test_ml_pipeline import run
from test_repository_evidence import project


class AnswerQuality(TestCase):
    def test_purpose_and_exact_lines(self):
        files = {
            "README.md": "# Demo\nRelease notes for this year\n"
            "<!--\nThis project is a hidden idea.\n-->\n"
            "```\nThis project is a code example.\n```\n"
            + "\n" * 20
            + "## Overview\nThis package converts photos\ninto searchable text.\n"
        }
        info = describe("org/demo", "a" * 40, project(files)["rows"])["readme"]
        self.assertEqual(
            info["text"], "This package converts photos into searchable text."
        )
        self.assertTrue(info["url"].endswith("#L30-L31"))
        response = run(files, "What does this repository do?")
        self.assertIn(info["text"], response["answer"])
        self.assertIn("#L30-L31", response["citations"][0])

    def test_model_roles(self):
        def stage(expr, scope="predict", target="output"):
            node = ast.parse(expr, mode="eval").body
            return classify(ast.unparse(node.func), node, scope, target, lambda _: None)

        self.assertIsNone(stage("model(opt)", "create_model", "instance"))
        self.assertIsNone(stage("scheduler.load_state_dict(state)"))
        p = project(
            {"demo.py": "out = cv2.resize(onnx_result[0].astype(float), size)\n"}
        )
        sites = inspect_sources(p["rows"], p["graph"], lambda _: None)[0]
        self.assertFalse(any(s.stage == "Prepare" for s in sites))
        self.assertEqual(stage("model(images)")[0], "Predict")

    def test_example_output_is_not_a_description(self):
        result = run(
            {
                "README.md": "# Demo\n\nTrain models in Python then deploy in C.\n\n> This project is a fake example.\n"
            },
            "Explain the repo in brief",
        )
        self.assertIn("Train models", result["answer"])
        self.assertNotIn("fake example", result["answer"])

    def test_no_model_evidence(self):
        files = {
            "tools.py": 'def docs(session):\n    session.run("python", "-m", "sphinx")\n'
        }
        response = run(
            files, "Trace the inference pipeline across files from input to prediction."
        )
        self.assertIn("couldn't verify", response["answer"])

    def test_training_state_and_tokenizers(self):
        for expr in (
            "self._scaler.load_state_dict(state)",
            "self.sp_model.decode(ids)",
            "session.run('pytest')",
        ):
            node = ast.parse(expr, mode="eval").body
            self.assertIsNone(
                classify(
                    ast.unparse(node.func), node, "main", "result", lambda _: None
                ),
                expr,
            )

    def test_skip_ellipsis_tagline(self):
        response = run(
            {
                "README.md": "# Atlas\n\n... find the way\n\nMap routes across multiple cities."
            },
            "Explain the repo in brief",
        )
        self.assertIn("Map routes", response["answer"])
