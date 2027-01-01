from unittest import TestCase
from test_python_chat import ask
from test_repository_evidence import project, ask as trace


class DiscoveryTests(TestCase):
    def test_docstring_match(self):
        files = {
            "core.py": 'def dispatch(item):\n    """Schedule delivery for an order."""\n    return item',
            "tests/test_demo.py": "def demo(): pass",
        }
        answer = ask(files, "Where is order delivery implemented?")
        self.assertIn("core.dispatch", answer["answer"])
        self.assertIn("Schedule delivery", answer["answer"])
        self.assertEqual(answer["results"][0]["last_line"], 2)

    def test_stems(self):
        files = {"core.py": "def validate_payment(x): return x"}
        self.assertIn(
            "validate_payment",
            ask(files, "Where is payment validation implemented?")["answer"],
        )

    def test_via_keyword_and_result(self):
        p = project(
            {
                "src.py": "def start(x): return stage(raw=x)\ndef stage(*,raw): return finish(raw.strip())\ndef finish(value): return value.upper()"
            }
        )
        answer = trace(p, "Trace from start via stage to finish")["answer"]
        for part in (
            "raw ← x",
            "value ← raw.strip()",
            "return value.upper()",
            "src.finish → src.stage → src.start",
        ):
            self.assertIn(part, answer)

    def test_disconnected(self):
        p = project(
            {
                "src.py": "def start(x): return finish(x)\ndef stage(raw): return raw\ndef finish(value): return value.upper()"
            }
        )
        answer = trace(p, "Trace from start via stage to finish")["answer"]
        self.assertIn("could not verify", answer)

    def test_await(self):
        p = project(
            {
                "src.py": "async def start(x): return await stage(x)\nasync def stage(v): return await finish(v)\nasync def finish(s): return s.strip()"
            }
        )
        answer = trace(p, "Trace from start to finish")["answer"]
        self.assertIn("src.finish → src.stage → src.start", answer)

    def test_property_read_needs_decorator(self):
        for decorator in ("@property", ""):
            p = project(
                {
                    "store.py": f"""class Store:
    {decorator}
    def backend(self):
        return self.services['db']
    def fetch(self, key):
        return self.backend.get(key)
"""
                }
            )
            r = trace(p, "Trace Store.fetch to its backend")
            self.assertEqual("self.services" in r["answer"], bool(decorator))
