"""Source-only answers on a single public project. Runs in a browser worker."""

import json
from pathlib import Path
from repograph.chat import answer, rank, references
from repograph.evidence import repository_context
from repograph.intent import prepare
from repograph.symbols import symbol_context
from repograph.hybrid import rank as rank_symbols

data = json.loads(Path("snapshot.json").read_text())
repo, sha, project = data["repository"], data["commit"], data["project"]
graph = project["graph"]
definitions = [
    dict(
        name=s["name"],
        file=s["file"],
        first_line=s["line"],
        last_line=s["line"] + len(s["code"]) - 1,
        snippet="\n".join(s["code"]),
        score=0,
        url=f'https://github.com/{repo}/blob/{sha}/{s["file"]}#L{s["line"]}-L{s["line"]+len(s["code"])-1}',
    )
    for s in graph["symbols"]
    if s.get("code")
]


def search(query):
    return [
        hit for hit in rank_symbols(query, definitions, graph, 24) if hit["score"] > 0
    ]


def respond(payload):
    request = json.loads(payload)
    query = request["query"].strip()[:500]
    previous = request.get("previous", "")[:500]
    if request.get("search"):
        hits = search(query)[:8]
        result = dict(
            strategy="source search",
            tools=["Symbol and call graph search"],
            results=hits,
            answer=(
                "Matching definitions"
                if hits
                else "No matching definitions. Try Serializer.loads."
            ),
        )
    else:
        scoped, ctx = prepare(repo, sha, project, query, search)
        if not ctx:
            ctx = repository_context(repo, sha, scoped, query, previous)
        if not ctx:
            ctx = symbol_context(repo, sha, scoped, query, previous)
        if not ctx:
            rows = rank(scoped["rows"], query, previous, calls=scoped["calls"])
            ctx = "project", list(references(repo, sha, rows))
        result = answer(ctx, query, previous, source_only=True)
    return json.dumps({**result, "query": query})
