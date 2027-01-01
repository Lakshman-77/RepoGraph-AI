import json
import os
from unittest import TestCase
from unittest.mock import patch
from repograph.ledger import conflicts, observations
from repograph.provider import provider
from repograph.chat import generate, render


def hit(source, path="main.py"):
    return dict(file=path, name="compute", first_line=11, snippet=source)


class LedgerTest(TestCase):
    def test_python(self):
        facts = observations(
            [hit("if empty:\n    raise ValueError()\nelse:\n    return 2")], "empty"
        )
        self.assertEqual(
            [(f["line"], f["guard"]) for f in facts],
            [(12, "empty"), (14, "not (empty)")],
        )

    def test_js(self):
        facts = observations(
            [hit("if (option === false) {resolve();} else {reject();}", "lib.ts")],
            "option",
        )
        self.assertEqual(facts[0]["guard"], "(option === false)")
        self.assertEqual(facts[1]["guard"], "not (option === false)")

    def test_scope(self):
        self.assertFalse(observations([hit("if bad: return 1", "test_main.py")], "bad"))
        self.assertFalse(observations([hit("if bad: return 1", "README.md")], "bad"))

    def test_conflicting_guards(self):
        self.assertTrue(
            conflicts(
                [
                    "If message is false, the promise resolves. [1]",
                    "If message is an error or false, the promise rejects with timeoutError. [2]",
                ]
            )
        )
        self.assertFalse(
            conflicts(
                ["If ready is true, it resolves.", "If ready is false, it rejects."]
            )
        )

    def test_cross_paragraph(self):
        d = [
            dict(text="If ready is true, it " + v + ".", sources=[1])
            for v in ("resolves", "rejects")
        ]
        h = [hit("if (ready === true) {resolve();} else {reject();}", "a.js")]
        for p in d:
            self.assertTrue(render([p], h)[0])
        self.assertEqual(render(d, h), ([], []))

    @patch.dict(
        os.environ, {"REPOGRAPH_PROVIDER": "local", "REPOGRAPH_REMOTE_KEY": "ignored"}
    )
    def test_local(self):
        self.assertEqual(provider("http://llm:8080")[2], {})
        with self.assertRaises(ValueError):
            provider("https://other.invalid")

    @patch.dict(
        os.environ,
        {
            "REPOGRAPH_PROVIDER": "compatible",
            "REPOGRAPH_REMOTE_MODEL": "sample",
            "REPOGRAPH_REMOTE_KEY": "dummy",
            "REPOGRAPH_REMOTE_URL": "https://provider.invalid/v1/chat/completions",
        },
    )
    @patch("repograph.chat.httpx.Client")
    def test_transport(self, client):
        post = client.return_value.__enter__.return_value.post
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": '{"paragraphs":[]}'}}]
        }
        generate(
            "http://llm", "What happens if empty?", "", [hit("if empty: return 1")]
        )
        self.assertEqual(post.call_args.args[0], os.environ["REPOGRAPH_REMOTE_URL"])
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"], "Bearer dummy"
        )
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "sample")
        self.assertEqual(
            json.loads(body["messages"][1]["content"])["observations"][0]["guard"],
            "empty",
        )
        with patch.dict(
            os.environ, {"REPOGRAPH_REMOTE_URL": "http://provider.invalid"}
        ):
            with self.assertRaises(ValueError):
                provider("")

    def test_branch_evidence(self):
        from repograph.decisions import branch_answer
        from repograph.evidence import Evidence
        from repograph.execution import analyze
        from repograph.planning import plan_query

        q = "What happens when enabled is false?"
        plan = plan_query(q, {})
        for path, source in [
            (
                "flag.py",
                "def check(enabled):\n    if enabled is False:\n        return 42",
            ),
            (
                "flag.ts",
                "function check(enabled:boolean){if(enabled === false){return 42;}}",
            ),
        ]:
            rows = [(path, "check", 1, source)]
            facts = analyze(plan, rows, rows)
            reply = branch_answer(Evidence("a/b", "c" * 40), q, facts)
            self.assertIn("returns 42", reply[2]["answer"])
            self.assertIsNone(
                branch_answer(
                    Evidence("a/b", "c" * 40), q.replace("false", "true"), facts
                )
            )
            self.assertIsNone(
                branch_answer(Evidence("a/b", "c" * 40), q, facts + facts)
            )
