from unittest import TestCase

from test_api import SHA
from test_repository_evidence import project
from repograph.evidence import Evidence
from repograph.explanations import function_rows
from repograph.usage import usage, guarded_call


class UsageTests(TestCase):
    def example(self, text, query):
        rows = project({"README.rst": text})["rows"]
        result = usage(Evidence("org/lib", SHA), rows, query)
        return result[2] if result else {}

    def test_block_across_chunks(self):
        text = "\n".join(
            ["Introduction"] * 18
            + [
                ".. code-block:: python",
                "",
                "    from lib import Writer",
                "    w = Writer()",
                "    w.send('hello')",
                "    w.remove()",
            ]
        )
        answer = self.example(text, "How do I send hello?")
        self.assertIn("from lib import Writer", answer["answer"])
        self.assertNotIn("remove", answer["answer"])
        self.assertEqual(answer["results"][0]["first_line"], 21)
        self.assertEqual(answer["results"][0]["last_line"], 23)

    def test_prefer_imported_api(self):
        text = ">>> print('green')\n\n```python\nfrom lib import Color\nprint(Color.GREEN)\n```"
        a = self.example(text, "How do I print green?")
        self.assertIn("Color.GREEN", a["answer"])

    def test_context_required_for_encoding(self):
        text = ">>> from lib import Encoder\n>>> e = Encoder()\n>>> payload = ['abc']\n>>> e.encode(payload)"
        q = "How do I compress the payload?"
        self.assertFalse(self.example(text, q))
        a = self.example("Payload compression\n" + text, q)
        self.assertIn("payload =", a["answer"])

    def test_constructor(self):
        a = self.example(
            ">>> from lib import Cache\n>>> c = Cache()", "How do I create a Cache?"
        )
        self.assertIn("Cache()", a["answer"])

    def test_missing_binding(self):
        self.assertFalse(self.example(">>> obj.save()", "How do I save?"))

    transcript = ">>> stream.close()\n>>> stream.write(1)\nTraceback (most recent call last):\nValueError: closed stream"
    query = "What happens if I write after closing?"

    def test_outcome(self):
        self.assertIn(
            "raises ValueError", self.example(self.transcript, self.query)["answer"]
        )

    def test_distinct_receiver(self):
        self.assertFalse(
            self.example(
                self.transcript.replace("stream.write", "other.write"), self.query
            )
        )

    def test_opposite_order(self):
        self.assertFalse(
            self.example(self.transcript, "What happens if I close after writing?")
        )

    def test_rebound_receiver(self):
        self.assertFalse(
            self.example(
                self.transcript.replace(
                    ">>> stream.write", ">>> stream = Stream()\n>>> stream.write"
                ),
                self.query,
            )
        )

    def guard(self, source, q="What happens if I call start twice?"):
        p = project({"lib.py": source})
        r = guarded_call(Evidence("org/lib", SHA), function_rows(p["rows"]), q)
        return r[2]["answer"] if r else ""

    def test_persistent_guard(self):
        source = "def start():\n    global ready\n    if ready:\n        return 42\n    ready = True"
        self.assertIn("returns 42", self.guard(source))
        self.assertFalse(self.guard(source.replace("global ready", "ready = False")))

    def test_repeat_raises(self):
        s = "class Client:\n    def start(self):\n        if self.running:\n            raise RuntimeError('running')\n        self.running = True"
        self.assertIn("raises RuntimeError", self.guard(s))

    def test_empty_input(self):
        s = "def parse(items):\n    if not items:\n        raise ValueError('empty')\n    return items[0]"
        self.assertIn(
            "raises ValueError", self.guard(s, "What happens if parse has empty items?")
        )
        self.assertFalse(self.guard(s, "What happens if parse gets duplicate records?"))

    def test_embedded_transcript(self):
        a = self.example(
            ".. code-block:: python\n\n    >>> from lib import cache\n    >>> x = cache()\n    >>> x\n    cache()",
            "How do I create a cache?",
        )
        self.assertIn("x = cache()", a["answer"])

    def test_no_related_constructor(self):
        self.assertFalse(
            self.example(
                ">>> from lib import TinyCache\n>>> x = TinyCache()",
                "How do I create a cache?",
            )
        )

    def test_repl_setup_citations(self):
        a = self.example(
            ">>> from lib import Client\n>>> c = Client()\n\nUsage\n\n>>> c.send('hello')",
            "How do I send hello?",
        )
        self.assertEqual([hit["first_line"] for hit in a["results"]], [1, 6])

    def test_docstring_scope(self):
        source = 'def configure(x): ...\ndef configure(*args):\n    """Clear settings if None is passed."""\n    return args'
        self.assertIn(
            "Clear settings",
            self.guard(source, "What happens if I pass None to configure?"),
        )
        self.assertFalse(
            self.guard(source, "What happens if I pass False to configure?")
        )
