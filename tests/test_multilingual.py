import unittest
from repograph.snapshot import inspect
from repograph.symbols import symbol_context
from repograph.chat import answer, render
from test_api import archive, SHA


class LanguageTests(unittest.TestCase):
    def build(self, files):
        self.report = inspect(archive(files), True)
        self.project = self.report["project"]
        graph = self.project["graph"]
        self.nodes = {n["name"]: n for n in graph["symbols"]}
        self.edges = {(e["caller"], e["callee"], e["line"]) for e in graph["calls"]}

    def ask(self, query):
        return answer(
            symbol_context("org/demo", SHA, self.project, query, ""), query, ""
        )

    def test_context_return_self_only(self):
        self.build(
            {
                "session.py": """class Session:
    def __enter__(self): return self
    def request(self): pass
class Other:
    def __enter__(self): return something_else()
    def request(self): pass
def send():
    with Session() as s:
        s.request()
    with Other() as t:
        t.request()
"""
            }
        )
        self.assertIn(("session.send", "session.Session.request", 9), self.edges)
        self.assertNotIn(("session.send", "session.Other.request", 11), self.edges)
        self.assertIn("session.send", self.ask("Who calls Session.request?")["answer"])

    def test_reject_unsupported_named_calls(self):
        lines, _ = render(
            [dict(text="It calls invented(). It calls save().", sources=[1])],
            [dict(file="a.py", name="run", snippet="def run(): save()")],
        )
        self.assertEqual(lines, ["It calls save(). [1]"])

    def test_mixed_js_ts_and_tsx(self):
        self.build(
            {
                "src/store.ts": """import {persist as save} from './db.js'
export default class Store {
  write(value: string) { return save(value) }
  submit() { return this.write('hello') }
}""",
                "src/db.js": "export const persist = x => x.trim()",
                "src/page.tsx": """import Store from './store.js'
export function App(){const store = new Store()
return <div>{store.submit()}</div>}""",
            }
        )
        self.assertEqual(self.report["stats"]["web_files"], 3)
        self.assertEqual(
            self.nodes["ts.src.store.Store.submit"]["owner"], "ts.src.store.Store"
        )
        self.assertIn(("ts.src.store.Store.write", "js.src.db.persist", 3), self.edges)
        self.assertIn(("tsx.src.page.App", "ts.src.store.Store.submit", 3), self.edges)
        data = self.ask("Trace from App to persist")
        self.assertIn("3 hops", data["answer"])
        self.assertEqual([r["first_line"] for r in data["results"]], [3, 4, 3])
        self.assertTrue(all(SHA in url for url in data["citations"]))
        self.assertIn("No directed", self.ask("Trace from persist to App")["answer"])
        self.assertIn("line 3", self.ask("Where is Store.write defined?")["answer"])
        self.assertIn(
            "line 3",
            self.ask("What is the implementation location of Store.write?")["answer"],
        )
        self.assertIn(
            "TypeScript syntax tree", self.ask("Who calls Store.submit?")["tools"]
        )
        self.assertEqual(
            {f["name"] for f in self.report["functions"]},
            {"tsx.src.page.App", "js.src.db.persist"},
        )

    def test_commonjs_and_namespace(self):
        self.build(
            {
                "a.cjs": "function sum(a,b){return a+b}\nmodule.exports={sum}",
                "b.cjs": "const {sum:total}=require('./a.cjs');\nexports.cost = () => total(1,2)",
                "c.mjs": "import * as a from './a.cjs';export const run = () => a.sum(1,2)",
            }
        )
        self.assertIn(("cjs.b.cost", "cjs.a.sum", 2), self.edges)
        self.assertIn(("mjs.c.run", "cjs.a.sum", 1), self.edges)
        self.assertEqual(len(self.report["calls"]), 2)

    def test_shadowed_and_ambiguous(self):
        self.build(
            {
                "util.ts": "export function parse(){return 0}",
                "view.jsx": "import {parse} from './util'; export function render(parse){return <i>{parse()}</i>}",
                "lib.js": "function parse(){return 1};function fromParam(obj){return obj.parse()}",
                "broken.ts": "export function incomplete(",
            }
        )
        self.assertFalse(self.edges)
        self.assertEqual(self.ask("Explain parse")["strategy"], "clarify")
        self.assertTrue(self.report["warnings"])
        ctx = symbol_context("org/demo", SHA, self.project, "Explain js.lib.parse", "")
        self.assertNotIn("fromParam", ctx[1][0]["snippet"])
        self.assertNotIn(
            "code", inspect(archive({"a.js": "function x(){}"}))["graph"]["symbols"][0]
        )

    def test_typescript_inheritance(self):
        self.build(
            {
                "client.ts": "class Base {send(){}}\nclass Client extends Base {go(){return super.send()}}"
            }
        )
        self.assertEqual(self.nodes["ts.client.Client"]["bases"], ["ts.client.Base"])
        self.assertIn(("ts.client.Client.go", "ts.client.Base.send", 2), self.edges)

    def test_unsupported_return_and_exception_are_removed(self):
        hits = [
            dict(
                file="clock.ts",
                name="clock",
                snippet="() => globalThis.performance?.now() ?? Date.now()",
            )
        ]
        lines, _ = render(
            [
                dict(
                    text="It falls back to Date.now(). Returns NaN if neither is available. Throws a RangeError.",
                    sources=[1],
                )
            ],
            hits,
        )
        self.assertEqual(lines, ["It falls back to Date.now(). [1]"])

    def test_trace_cannot_substitute_other_endpoint(self):
        self.build({"a.ts": "export const send = () => 1;"})
        self.assertFalse(self.ask("Trace from send to Missing.call")["results"])
