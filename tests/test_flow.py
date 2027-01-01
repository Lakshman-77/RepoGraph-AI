from unittest import TestCase
from repograph.flow import inspect_flow, binding
from repograph.chat import render
from test_repository_evidence import ask, project


def check(text, code):
    return render(
        [dict(text=text, sources=[1])], [dict(name="demo", file="lib.js", snippet=code)]
    )[0]


class FlowTest(TestCase):
    def test_argument_and_result(self):
        p = project(
            {
                "lib.py": "def run_job(x):\n    result = clean(x.strip())\n    return finish(result)\ndef clean(raw): return raw.lower()\ndef finish(value): return value.upper()"
            }
        )
        a = ask(p, "Trace run_job")["answer"]
        for term in [
            "raw ← x.strip()",
            "assigned to result",
            "value ← result",
            "returned by caller",
        ]:
            self.assertIn(term, a)

    def test_event_registration(self):
        p = project(
            {
                "lib.js": """export function attach(bus, save) {
 bus.on('data', (v) => {
   const clean = v.trim();
   save(clean);
 });
}"""
            }
        )
        a = ask(p, "Trace attach")["answer"]
        for term in [
            "callback passed to bus.on",
            "data",
            "clean = v.trim()",
            "save(clean)",
        ]:
            self.assertIn(term, a)

    def test_closure(self):
        p = project(
            {
                "lib.py": "def wrap(callback):\n    def inner(arg):\n        return callback(arg.strip())\n    return inner"
            }
        )
        a = ask(p, "Trace wrap")["answer"]
        self.assertIn("callback(arg.strip())", a)
        self.assertIn("return inner", a)

    def test_no_spread_assumption(self):
        def flow(s):
            return inspect_flow(dict(file="a.js", code=[s], line=1))

        self.assertEqual(
            binding(
                flow("function outer(xs){return inner(...xs)}"),
                flow("function inner(a,b){}"),
                1,
                "inner",
            ),
            ("", 1),
        )

    def test_index(self):
        self.assertTrue(check("Reads data[0].", "return data[0]"))
        self.assertFalse(check("Reads data[1].", "return data[0]"))
        self.assertFalse(check("Invented [1].", "return data[1]"))

    def test_flag(self):
        s = "if (enabled) {return next();} res.statusCode = 405;"
        self.assertTrue(check("With enabled false, it sets res.statusCode to 405.", s))
        self.assertFalse(check("With enabled true, it sets res.statusCode to 405.", s))
        self.assertFalse(check("With enabled false, it calls next().", s))
        self.assertFalse(check("It returns false.", s))

    def test_implicit_return(self):
        self.assertTrue(
            check("It calls end() and returns undefined.", "end(); return;")
        )
        self.assertFalse(
            check("It calls end() and returns undefined.", "end(); return 3;")
        )

    def test_broken_continuation(self):
        draft = [
            dict(text="If empty, it calls invented().", sources=[1]),
            dict(text="Otherwise, it returns 1.", sources=[1]),
        ]
        self.assertFalse(
            render(draft, [dict(name="f", file="a.js", snippet="return 1;")])[0]
        )
