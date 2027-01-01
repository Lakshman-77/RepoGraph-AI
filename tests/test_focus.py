from unittest import TestCase
from test_python_chat import ask
from repograph.verification import supported_sentence


class FocusTests(TestCase):
    def test_mixed_side(self):
        files = {
            "bridge.py": "def expose(fn): return fn",
            "bridge.js": "function expose(x){return x;}",
        }
        a = ask(
            files,
            "Where is exposing a Python function to JavaScript implemented on the Python side?",
        )
        self.assertEqual([r["file"] for r in a["results"]], ["bridge.py"])
        self.assertFalse(
            ask(files, "Where is the JavaScript implementation of expose?")["results"]
        )

    def test_module_level(self):
        files = {
            "main.py": "class Store:\n    def get(self): return 8\ndef get(): return 9"
        }
        a = ask(files, "Trace how the module-level get delegates to Store.get.")
        self.assertIn("get returns 9", a["answer"])
        self.assertNotIn("get returns 8", a["answer"])

    def test_defaults(self):
        files = {
            "main.py": "def emit(*, mode='sync', **kwargs):\n    channel = kwargs.pop('channel', '/')\n    return channel"
        }
        for key, value in [("channel", "'/'"), ("mode", "'sync'")]:
            r = ask(files, f"How does emit handle {key} if not provided?")
            self.assertIn(value, r["answer"])
            self.assertIn(value, r["results"][0]["snippet"])

    def test_hook(self):
        files = {
            "main.py": "class App:\n    def start(self, server): server.after(self.write)\n    def write(self, value): return value.strip()"
        }
        a = ask(
            files, "Trace how App.start registers the handler and writes the value."
        )
        self.assertIn("passes main.App.write as an argument", a["answer"])
        self.assertIn("write calls value.strip() and returns its result", a["answer"])

    def test_guarded_exit(self):
        files = {
            "main.py": "def normalize(v):\n    if v is None:\n        return 0\n    else:\n        return v"
        }
        a = ask(files, "What does normalize return if v is None?")
        self.assertIn("If v is None", a["answer"])
        self.assertIn("Otherwise", a["answer"])
        self.assertEqual(a["results"][0]["last_line"], 5)

    def test_test_only_raise(self):
        hits = [
            dict(file="tests/test_flow.py", snippet="raise TimeoutError()"),
            dict(file="run.py", snippet="return expired"),
        ]
        self.assertFalse(supported_sentence("It raises TimeoutError.", hits))

    def test_exception_alternative(self):
        hits = [
            dict(
                file="run.py",
                snippet="try:\n    parse()\nexcept ValueError:\n    if empty:\n        return None\n    return retry()",
            )
        ]
        self.assertFalse(supported_sentence("ValueError always calls retry().", hits))

    def test_default_must_match_parameter(self):
        from repograph.verification import check_python

        hits = [dict(file="run.py", snippet="def send(limit=5, retries=2): pass")]
        self.assertFalse(check_python("limit defaults to 2.", hits))
        self.assertTrue(check_python("limit defaults to 5.", hits))
