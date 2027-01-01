"""Independent examples for evidence selection, source checks and call traversal."""

from unittest import TestCase
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from test_repository_evidence import project, ask
from repograph.chat import references, render
from repograph.evidence import repository_context
from repograph.api import run_search_task, search_slot
from test_api import SHA


class ReasoningTests(TestCase):
    def test_graph_trace_across_modules(self):
        p = project(
            {
                "app.py": "from lib import encode\ndef submit(value):\n    return encode(value)\n",
                "lib.py": "def encode(value):\n    return compress(value)\ndef compress(v):\n    return v.strip()\n",
            }
        )
        result = ask(p, "Trace execution of submit")
        self.assertIn("compress", result["answer"])
        self.assertEqual({h["file"] for h in result["results"]}, {"app.py", "lib.py"})

    def test_cycle_bound(self):
        p = project({"a.py": "def alpha():\n    beta()\ndef beta():\n    alpha()"})
        self.assertLessEqual(len(ask(p, "Trace alpha")["results"]), 2)

    def test_trace_unresolved_boundary(self):
        p = project({"app.py": "def store(data, port):\n    port.write(data)"})
        self.assertIn("port.write(data)", ask(p, "Trace store")["answer"])

    def test_reject_uncited_claims(self):
        hits = list(
            references(
                "org/repo",
                SHA,
                [
                    ("src.py", "load", 1, "def load(data): return list(data)"),
                    ("b.py", "store_rows", 1, "def store_rows(): pass"),
                ],
            )
        )
        for text in [
            "Calling it results in infinite recursion.",
            "It returns the latest record.",
            "This uses store_rows to persist output.",
            "The last value wins.",
            "An example follows:",
            "It always succeeds.",
        ]:
            self.assertEqual(render([dict(text=text, sources=[1])], hits)[0], [], text)
        self.assertTrue(
            render([dict(text="It calls store_rows.", sources=[2])], hits)[0]
        )

    def test_flag_across_boundary(self):
        p = project(
            {
                "handler.js": "const defaults = { fastMode: true };\n"
                + "// code\n" * 16
                + "function send(opts) {\nif (opts.fastMode) {\n return 1;\n} else {\n return 2;\n}\n}"
            }
        )
        answer = ask(p, "What happens when fastMode is false?")
        self.assertIn("false ·", answer["answer"])
        self.assertIn("return 2", answer["answer"])
        self.assertGreater(answer["results"][0]["last_line"], 20)

    def test_years(self):
        for data, expected in [
            ("a,1999\nb,2008\nc,1998", "latest year 2008"),
            ("a,1999\nb,unclear", "cannot verify"),
        ]:
            p = project({"events.csv": "Event,Year\n" + data})
            self.assertIn(
                expected, ask(p, "What is the latest year in events.csv?")["answer"]
            )

    def test_external_service(self):
        p = project({"db.py": "def persist(): pass"})
        self.assertEqual(
            ask(p, "Where is Kafka configured?")["strategy"], "insufficient evidence"
        )
        p = project({"db.py": "import kafka"})
        self.assertIsNone(
            repository_context("org/test", SHA, p, "Where is Kafka configured?")
        )

    def test_bounded_wait_for_search(self):
        # Keep first-time driver initialization outside the semaphore timing check.
        import psycopg  # noqa: F401

        ready = Event()

        def run():
            ready.set()
            return run_search_task(lambda: 42)

        with ThreadPoolExecutor(max_workers=1) as pool:
            with search_slot:
                task = pool.submit(run)
                self.assertTrue(ready.wait(2))
                self.assertFalse(task.done())
            self.assertEqual(task.result(timeout=2), 42)
