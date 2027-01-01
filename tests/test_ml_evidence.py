from unittest import TestCase
from test_repository_evidence import ask, notebook, project
from repograph.evidence import Evidence, model_inventory
from repograph.reliability import gaps


class ModelEvidence(TestCase):
    def test_inventory_points_to_calls(self):
        p = project(
            {
                "train.ipynb": notebook(
                    "# FakeClassifier()\nprint('SVC()')\na = LogisticRegression()\nb = LogisticRegression()",
                    "RandomForestClassifier()",
                ),
                "forest.ipynb": notebook("m = ensemble.RandomForestClassifier()"),
            }
        )
        for q in ("Which machine learning models are used?", "List the classifiers"):
            result = ask(p, q)
            answer = result["answer"]
            self.assertIn("Logistic Regression", answer)
            self.assertIn("Random Forest", answer)
            self.assertNotIn("SVC", answer)
            self.assertEqual(len(result["results"]), 2)
            self.assertIn("train.ipynb · Cell 2", answer)

    def test_scoped_models(self):
        p = project(
            {
                "a.ipynb": notebook("m = SVC()"),
                "b.ipynb": notebook("x = XGBClassifier()"),
            }
        )
        result = ask(p, "Which models are used in a.ipynb?")
        self.assertIn("Support Vector Machine", result["answer"])
        self.assertNotIn("XGBoost", result["answer"])

    def test_script_location(self):
        p = project({"train.py": "def build():\n    return XGBClassifier()\n"})
        result = ask(p, "Which models are used?")
        self.assertIn("XGBoost", result["answer"])
        self.assertEqual(result["results"][0]["first_line"], 2)

    def test_no_training_inference(self):
        rows = [("train.py", "File", 1, "model = SVC()")]
        for q in (
            "which models were deployed?",
            "which models have the highest accuracy?",
        ):
            self.assertIsNone(model_inventory(Evidence("a/b", "abcd"), rows, q))

    def test_locations_and_genuine_gap(self):
        p = project(
            {
                "prep.ipynb": notebook("x = df.dropna()"),
                "other.ipynb": notebook("a = StandardScaler()"),
            }
        )
        q = "Where is data preprocessing implemented?"
        result = ask(p, q)
        self.assertIn("prep.ipynb · Cell 2", result["answer"])
        self.assertIn("other.ipynb · Cell 2", result["answer"])
        self.assertNotIn("unverified", result)
        self.assertEqual(gaps(q, "The code uses dropna()."), ["the source location"])

    def test_live_calls_only(self):
        p = project(
            {
                "encode.py": "# x.dropna()\nx = 'StandardScaler()'\ny = pd.get_dummies(df)\n"
            }
        )
        result = ask(p, "Where is data preprocessing implemented?")
        self.assertIn("One-hot encoding · encode.py · L3", result["answer"])
        self.assertNotIn("Scaling", result["answer"])
        self.assertNotIn("Missing-value", result["answer"])

    def test_database_model_is_not_ml(self):
        p = project({"models.py": "class User(db.Model):\n    pass\n"})
        result = ask(p, "Which machine learning models are used?")
        self.assertEqual(result["strategy"], "insufficient evidence")
        self.assertNotIn("User", result["answer"])

    def test_prefer_encoding_over_loader(self):
        from repograph.intent import prepare

        p = project(
            {
                "main.py": "def load_data():\n    return pd.read_csv('x')\n",
                "features.py": "def encode(x):\n    return pd.get_dummies(x)\n",
            }
        )
        _, ctx = prepare(
            "org/demo", "a" * 40, p, "Where is data preprocessing implemented?"
        )
        self.assertIn("features.py", ctx[2]["answer"])
        self.assertNotIn("load_data", ctx[2]["answer"])

    def test_prefer_dedicated_preprocessing_over_plotting(self):
        p = project(
            {
                "preprocessing.ipynb": notebook(
                    "df.fillna(0)\ndf.dropna()\nStandardScaler()"
                ),
                "plot.py": "results.fillna(0)\n",
            }
        )
        result = ask(p, "Where is data preprocessing implemented?")
        self.assertIn("dropna()", result["answer"])
        self.assertIn("fillna(0)", result["answer"])
        self.assertNotIn("plot.py", result["answer"])
