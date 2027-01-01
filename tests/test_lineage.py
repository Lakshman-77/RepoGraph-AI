from unittest import TestCase
from test_ml_pipeline import run

QUESTION = "Trace the inference pipeline across files from input to prediction."


class LineageTests(TestCase):
    def test_boolean_call_context(self):
        answer = run(
            {
                "main.py": """from data import build
from engine import evaluate
def main():
    a = build(flag=True)
    b = build(flag=False)
    unused = cv2.resize(a, shape)
    return evaluate(b)
""",
                "data.py": """def build(flag):
    if flag:
        return read_csv("train.csv")
    return read_csv("test.csv")
""",
                "engine.py": """def evaluate(source):
    for batch in source:
        x = batch[0]
        y = model(x)
        preview = cv2.resize(y, size)
    return y
""",
            },
            QUESTION,
        )
        text = answer["answer"]
        for label in (
            "test.csv",
            "flag=False",
            "main calls engine.evaluate",
            "model(x)",
        ):
            self.assertIn(label, text)
        for label in ("train.csv", "flag=True", "resize", "preview"):
            self.assertNotIn(label, text)

    def test_multiple_outputs_and_alias(self):
        text = run(
            {
                "predict.py": """from loaders import make
def main():
    first, second = make()
    chosen = second
    for i, (x,y) in enumerate(chosen):
        model.predict(x)
""",
                "loaders.py": """def make():
    x = read_csv('one.csv')
    y = read_csv('two.csv')
    return DataLoader(x), DataLoader(y)
""",
            },
            QUESTION,
        )["answer"]
        self.assertIn("two.csv", text)
        self.assertNotIn("one.csv", text)

    def test_unsupported_choice_is_explicit(self):
        text = run(
            {
                "app.py": """def main(mode):
    if mode:
        x = read_csv('left.csv')
    else:
        x = read_csv('right.csv')
    return model(x)
"""
            },
            QUESTION,
        )["answer"]
        self.assertIn("unresolved branches", text)
        self.assertNotIn("left.csv", text)
        self.assertNotIn("right.csv", text)

    def test_nested_condition_reassignment(self):
        text = run(
            {
                "cli.py": """from util import load
def main():
    x = read_csv('stale.csv')
    x = load('live')
    return classifier.predict(x)
""",
                "util.py": """def load(mode):
    if mode == 'live':
        return read_csv('current.csv')
    return read_csv('past.csv')
""",
            },
            QUESTION,
        )["answer"]
        self.assertIn("current.csv", text)
        self.assertNotIn("stale.csv", text)
        self.assertNotIn("past.csv", text)

    def test_same_line_nested_call(self):
        text = run(
            {
                "app.py": """def main():
    x = read_csv("in.csv")
    return model.predict(x.reshape(1,5))
"""
            },
            QUESTION,
        )["answer"]
        self.assertIn("in.csv", text)
        self.assertEqual(text.count("model.predict(x.reshape(1,5))"), 1)

    def test_nested_flags_and_callers(self):
        text = run(
            {
                "loader.py": """def build(training, cache=True):
    if training and cache:
        return read_csv("wrong.csv")
    if not training:
        return read_csv("correct.csv")
    return read_csv("fallback.csv")
""",
                "main.py": """from loader import build as create
def main():
    x = create(False)
    return model.predict(x)
""",
            },
            QUESTION,
        )["answer"]
        self.assertIn("correct.csv", text)
        self.assertNotIn("wrong.csv", text)
        self.assertNotIn("fallback.csv", text)
