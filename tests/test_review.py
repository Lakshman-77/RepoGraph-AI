import os
import unittest
from unittest.mock import patch

from repograph.chat import answer, references
from repograph.review import details, needs_revision, score


def excerpt(code, path="codec.py"):
    return list(references("org/demo", "a" * 40, [(path, "check", 1, code)]))


def draft(text):
    return [dict(text=text, sources=[1])]


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.hits = excerpt(
            """def check(value):
    try:
        return codec.parse(value)
    except (ValueError, TypeError) as err:
        raise FormatFault() from err"""
        )

    def test_python_handler(self):
        review = details(self.hits)
        self.assertTrue(needs_revision(review, ["Parses a string."]))
        self.assertFalse(
            needs_revision(
                review,
                ["codec.parse errors ValueError and TypeError become FormatFault."],
            )
        )
        self.assertFalse(details(self.hits * 2))
        self.assertFalse(details(excerpt("try:")))
        self.assertFalse(
            details(
                excerpt("def f():\n    # except WrongError: return False\n    pass")
            )
        )
        self.assertFalse(
            details(
                excerpt(
                    "def f():\n    try: parse()\n    except OSError: return False\n    finally: return True"
                )
            )
        )

    def test_web_guard_and_property(self):
        review = details(
            excerpt(
                """function check(n:number){
if (!Number.isInteger(n) || n <= 0) throw new RangeError();
}""",
                "validate.ts",
            )
        )
        self.assertTrue(needs_revision(review, ["An integer is required."]))
        self.assertFalse(needs_revision(review, ["Non-integers trigger RangeError."]))
        review = details(
            excerpt(
                """function check(){
const wrapped = () => go();
Object.defineProperty(wrapped, 'reset', {value: clear});
return wrapped;
}""",
                "wrapper.js",
            )
        )
        self.assertTrue(needs_revision(review, ["Returns a function."]))
        self.assertEqual(
            score(review, ["Object.defineProperty sets reset on wrapped."]), (3, 1)
        )

    @patch.dict(os.environ, {"REPOGRAPH_LLM_URL": "http://local"})
    @patch("repograph.chat.generate")
    def test_retry_is_bounded_and_preserves_evidence(self, generate):
        first = draft("Calls codec.parse.")
        good = draft("codec.parse maps ValueError or TypeError to FormatFault.")
        for other, expected in [
            (good, good),
            (ValueError(), first),
            (draft("Unrelated."), first),
            ([dict(text="FormatFault", sources=[7])], first),
        ]:
            generate.reset_mock()
            generate.side_effect = [first, other]
            result = answer(("project", self.hits), "Explain check", "")
            self.assertEqual(result["answer"], expected[0]["text"] + " [1]")
            self.assertEqual(result["citations"], [self.hits[0]["url"]])
            self.assertEqual(generate.call_count, 2)
        generate.reset_mock()
        generate.side_effect = [good]
        answer(("project", self.hits), "Explain check", "")
        generate.assert_called_once()

    def test_numeric_predicate_supports_nan_only_when_present(self):
        from repograph.chat import render

        message = draft("NaN uses the default.")
        for code, expected in [
            ("Number.isNaN(value)", True),
            ("Number.isFinite(value)", False),
        ]:
            lines, _ = render(message, excerpt(code, "parse.ts"))
            self.assertEqual(bool(lines), expected)

    def test_template_and_callback(self):
        thrown = details(
            excerpt(
                "function fail(x:never){throw new Error(`Unexpected: ${format(x)}`)}",
                "fail.ts",
            )
        )
        self.assertTrue(thrown[0].expression)
        self.assertFalse(
            needs_revision(thrown, ["The error uses Unexpected: and format(x)."])
        )
        guard = details(
            excerpt(
                'function check(x,msg){if(!x) throw new Error(typeof msg==="function"?msg():msg)}',
                "guard.js",
            )
        )
        self.assertTrue(guard[0].expression)
        self.assertTrue(needs_revision(guard, ["Throws an Error."]))
        self.assertFalse(
            needs_revision(guard, ["The Error uses msg() when msg is callable."])
        )

    def test_argument_forwarding_requires_no_prior_processing(self):
        source = """def check(value):
    \"\"\"Check input.\"\"\"
    try:
        codec.parse(value)
    except ValueError:
        return False
    return True"""
        self.assertTrue(details(excerpt(source))[0].direct_input)
        transformed = source.replace("    try:", "    value = value.strip()\n    try:")
        self.assertFalse(details(excerpt(transformed))[0].direct_input)
        self.assertFalse(
            details(excerpt(source.replace("parse(value)", "parse(str(value))")))[
                0
            ].direct_input
        )
