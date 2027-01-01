from unittest import TestCase

from repograph.intent import prepare
from repograph.chat import answer
from test_repository_evidence import project, notebook


def run(files, question="Which pretrained models are used?"):
    p = project(files)
    _, ctx = prepare("org/sample", "a" * 40, p, question)
    assert ctx is not None
    return answer(ctx, question, "", source_only=True)


class ModelPipelines(TestCase):
    def test_multiline_loader_and_checkpoint(self):
        result = run(
            {
                "net.py": "from transformers import AutoModel as M\nMODEL='org/demo'\n"
                + "x = 0\n" * 17
                + "m = M.from_pretrained(\n    MODEL,\n)\n"
            }
        )
        self.assertIn("org/demo", result["answer"])
        self.assertIn("M.from_pretrained", result["answer"])
        self.assertIn("#L20-L22", result["citations"][1])

    def test_non_models(self):
        result = run(
            {
                "tokens.py": """import pickle
vocab = pickle.load(file)
t = AutoTokenizer.from_pretrained("vocab")
# m = torch.load('ignored')
s = "YOLO('not-real')"
m = models.resnet18(pretrained=False, weights=None)
"""
            }
        )
        self.assertEqual("insufficient evidence", result["strategy"])

    def test_wrapped_loader(self):
        result = run(
            {
                "cv.py": """def infer(img):
    def load(cfg, path):
        return cv2.dnn.readNetFromDarknet(cfg, path)
    net=load('demo.cfg', 'demo.weights')
    return net.forward()
"""
            }
        )
        self.assertIn("demo.weights", result["answer"])
        self.assertIn("readNetFromDarknet", result["answer"])

    def test_notebook_and_aliases(self):
        result = run(
            {
                "n.ipynb": notebook(
                    "from joblib import load as get\nmodel = get('tree.joblib')",
                    "YOLO('other')",
                ),
                "a.py": "import torch as t\nnet = t.hub.load('org/repo','small')",
            }
        )
        self.assertIn("tree.joblib", result["answer"])
        self.assertIn("Cell 2", result["answer"])
        self.assertIn("org/repo", result["answer"])
        self.assertNotIn("other", result["answer"])

    def test_multifile_call_graph(self):
        files = {
            "app.py": "from tools import prepare\nfrom inference import score\ndef main(x):\n    return score(prepare(x))",
            "tools.py": "def prepare(x):\n    return normalize(x)",
            "inference.py": "from factory import load_weights\ndef score(x):\n    m = load_weights()\n    return m.predict(x)",
            "factory.py": "def load_weights():\n    return AutoModel.from_pretrained('acme/demo')",
            "offline.py": "def train():\n    model.fit(X, y)",
        }
        result = run(files, "Trace the inference pipeline across files")
        body = result["answer"]
        for text in (
            "app.main calls tools.prepare",
            "app.main calls inference.score",
            "inference.score calls factory.load_weights",
            "acme/demo",
            "m.predict",
        ):
            self.assertIn(text, body)
        self.assertNotIn("offline.py", body.split("Other indexed operations")[0])
        self.assertEqual(len(result["results"]), len(result["citations"]))

    def test_entry_point_import(self):
        result = run(
            {
                "entry.py": "from weights import build as make\nm=make()\nm.predict(x)",
                "weights.py": "def build():\n    return YOLO('obj.pt')",
            },
            "Explain the model pipeline",
        )
        self.assertIn("entry.py calls weights.build", result["answer"])

    def test_no_guessed_link(self):
        result = run(
            {
                "a.py": "def train():\n    model.fit(x,y)",
                "b.py": "def serve():\n    model.predict(x)",
            },
            "Trace the inference pipeline",
        )
        body = result["answer"]
        self.assertIn("no verified call path", body)
        self.assertNotIn("calls a.train", body)

    def test_class_imported_from_package(self):
        result = run(
            {
                "pkg/__init__.py": "from .engine import *",
                "pkg/engine.py": "class Runner:\n    def __init__(self):\n        self.model = torch.jit.load('x.pt')\n    def evaluate(self, x):\n        return self.model(x)",
                "cli.py": "from pkg import Runner\ndef main():\n    m = Runner()\n    return m.evaluate(cv2.imread('x.jpg'))",
                "tests/test_cli.py": "def test_model():\n    net(x)",
            },
            "Trace the inference pipeline across files",
        )
        for target in (
            "cli.main calls pkg.engine.Runner.evaluate",
            "cli.main calls pkg.engine.Runner.__init__",
            "torch.jit.load",
            "self.model(x)",
        ):
            self.assertIn(target, result["answer"])

    def test_no_ambiguous_receiver(self):
        from repograph.ml import instance_links
        import ast

        tree = ast.parse("m = Runner()\nm = other()\nm.evaluate(x)")
        edges = instance_links(
            tree,
            {"Runner": "pkg.Runner"},
            "cli.py",
            {},
            {"pkg.Runner": "class", "pkg.Runner.evaluate": "method"},
            {},
        )
        self.assertEqual(list(edges), [])

    def test_choose_validation_loader(self):
        response = run(
            {
                "app.py": """from metrics import evaluate
def run():
    train = DataLoader(train_data)
    validation = DataLoader(dev_data)
    optimizer.load_state_dict(state)
    return evaluate(validation, model)
""",
                "metrics.py": """def evaluate(data, model):
    return model.predict(next(data))
""",
            },
            "Trace the inference pipeline from inputs to prediction",
        )
        self.assertIn("DataLoader(dev_data)", response["answer"])
        self.assertNotIn("train_data", response["answer"])
        self.assertNotIn("optimizer.load_state_dict", response["answer"])
