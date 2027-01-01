"""Offline checks using the local app database. No training or network requests to a model provider."""

import ast
import json
import textwrap
import numpy as np
from repograph.search import connect, encoder
from repograph.intent import prepare, readme

PROMPTS = [
    "explain the repo in brief",
    "what is repo doing",
    "Can you summarize this project in 2 sentences?",
    "Give me the gist of this library",
    "What's this codebase all about?",
    "Describe the project in simple terms",
    "What problem does this tool solve?",
    "Give me a high level overview",
    "I'm new here, what is this software meant to accomplish?",
    "What's the main idea behind this project?",
    "Explain the repository to a beginner",
    "Can you give me a quick rundown of this app?",
]


def examples(p):
    seen = set()
    for n in p.get("graph", {}).get("symbols", []):
        if not n["file"].endswith(".py") or n["kind"] == "class":
            continue
        try:
            fn = ast.parse(textwrap.dedent("\n".join(n["code"]))).body[0]
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            doc = ast.get_docstring(fn)
            if doc:
                fn.body = fn.body[1:]
            if not fn.body:
                continue
            code = ast.unparse(fn)
            query = doc.split("\n")[0] if doc else ""
            if len(query) < 24 or query in seen or query in code:
                query = ""
            if query:
                seen.add(query)
            yield code[:460], query[:200]
        except (SyntaxError, ValueError, IndexError, RecursionError):
            continue


def benchmark(repo, sha, p):
    model = encoder()
    pairs = list(examples(p))
    ids = [i for i, (_, q) in enumerate(pairs) if q]
    if len(pairs) < 10 or not ids:
        return

    def embed(x):
        return model.encode(
            x, normalize_embeddings=True, show_progress_bar=False, batch_size=48
        )

    X = embed([c for c, _ in pairs])
    q = embed([pairs[i][1] for i in ids])
    ranks = (-(q @ X.T)).argsort(axis=1, kind="stable")
    count = lambda k: int(
        np.sum(np.any(ranks[:, :k] == np.array(ids)[:, None], axis=1))
    )
    result = dict(
        repo=repo,
        sha=sha,
        symbols=len(pairs),
        queries=len(ids),
        top1=count(1),
        top5=count(5),
    )
    return result


def run():
    with connect() as db:
        records = db.execute(
            "select repo,revision,blocks from repograph_projects order by repo"
        )
        for repo, sha, blocks in records:
            p = json.loads(blocks)
            record = dict(repo=repo, sha=sha, sections=len(p["rows"]))
            if any(readme(r[0]) for r in p["rows"]):
                misses = []
                for i, q in enumerate(PROMPTS):
                    _, ctx = prepare(repo, sha, p, q)
                    if not (
                        ctx
                        and ctx[0] == "resolved"
                        and ctx[1]
                        and readme(ctx[1][0]["file"])
                        and "/blob/" + sha + "/" in ctx[1][0]["url"]
                    ):
                        misses.append(i)
                record.update(summary_prompts=len(PROMPTS), misses=misses)
            record["retrieval"] = benchmark(repo, sha, p)
            print(json.dumps(record), flush=True)


if __name__ == "__main__":
    run()
