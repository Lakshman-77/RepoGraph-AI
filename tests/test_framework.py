import unittest
from test_api import archive, SHA
from repograph.snapshot import inspect
from repograph.symbols import symbol_context
from repograph.chat import answer

CLIENT = {
    "App.tsx": "import Button from './Button';\nexport function App(){return <Button/>}",
    "Button.tsx": "import {submit} from './client';\nexport default function Button(){return <button onClick={submit}>Go</button>}",
    "client.ts": "export function submit(){return fetch('/api/items/42',{method:'POST'})}",
}
SERVER = """import express from 'express';
const app=express();
const router=express.Router();
router.post('/items/:id', save);
app.use('/api',router);
function save(){return persist()}
function persist(){}"""


def parse(**files):
    return inspect(archive(files), True)["project"]


def ask(project, q):
    return answer(symbol_context("org/demo", SHA, project, q, ""), q, "")


class FrameworkTests(unittest.TestCase):
    def test_trace(self):
        p = parse(**CLIENT, **{"server.js": SERVER})
        a = ask(p, "Trace from App to persist")
        self.assertIn("renders", a["answer"], a["answer"])
        self.assertIn("onClick", a["answer"])
        self.assertIn("inferred", a["answer"])
        self.assertEqual([x["first_line"] for x in a["results"]], [2, 2, 1, 5, 4, 6])
        self.assertEqual(len(p["graph"]["calls"]), 1)
        for q in [
            "What components does App render?",
            "Who renders Button?",
            "Which endpoints does submit call?",
            "Who handles POST /api/items/12?",
            "List API routes",
        ]:
            self.assertEqual(ask(p, q)["strategy"], "framework", q)

    def test_python(self):
        p = parse(
            **CLIENT,
            **{
                "api.py": """from fastapi import FastAPI
app=FastAPI()
@app.post('/api/items/{id}')
async def save(id): pass
""",
                "other.py": """from flask import Flask
app=Flask(__name__)
@app.route('/api/items/<id>',methods=['GET','DELETE'])
def read(id): pass
""",
            }
        )
        self.assertEqual(len(p["graph"]["routes"]), 3)
        self.assertIn("api.save", ask(p, "Trace from App to save")["answer"])
        self.assertEqual(ask(p, "GET /api/items/4")["graph_target"], "other.read")

    def test_ambiguous(self):
        p = parse(
            **CLIENT,
            **{
                "server.js": SERVER
                + "\napp.post('/api/items/42', (req,res)=>res.end())"
            }
        )
        self.assertEqual(p["graph"]["requests"][0]["matches"], 2)
        self.assertFalse(any("route" in l for l in p["graph"]["framework"]))
        self.assertIn("Multiple", ask(p, "POST /api/items/42")["answer"])

    def test_dynamic_and_external(self):
        p = parse(
            **{
                "client.js": """import axios from 'axios';
function run(opts){fetch('/x',opts); fetch('https://example.org/x');fetch(`/x/${opts}`);axios.get('/x?q=2')}""",
                "server.js": """const express=require('express'); const app=express();app.post('/x',()=>{})""",
            }
        )
        self.assertEqual(len(p["graph"]["routes"]), 1)
        self.assertEqual([r["matches"] for r in p["graph"]["requests"]], [0])

    def test_imported_router_and_local_callbacks(self):
        p = parse(
            **{
                "App.tsx": """function App(){
const load=()=>fetch('/api/list');
return <button onClick={load} onFocus={()=>fetch('/api/list')}>Open</button>
}""",
                "server.ts": """import express from 'express';
import items from './routes';
const app=express();
app.use('/api', items);""",
                "routes.ts": """import {Router} from 'express';
const router=Router();
router.get('/list',listItems);
function listItems(){}
export default router;""",
            }
        )
        a = ask(p, "Trace from App to listItems")
        self.assertEqual(
            [h["file"] for h in a["results"]],
            ["App.tsx", "App.tsx", "server.ts", "routes.ts"],
            a["answer"],
        )
        self.assertEqual(len(p["graph"]["requests"]), 2)
        self.assertEqual(len(p["graph"]["framework"]), 4)
