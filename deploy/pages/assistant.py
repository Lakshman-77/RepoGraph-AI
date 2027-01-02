"""Source-only answers on a single public project. Runs in a browser worker."""

import json
import re
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from urllib.parse import quote
from repograph.snapshot import inspect
from repograph.overview import describe
from repograph.workspaces import source_lines
from pathlib import Path
from repograph.chat import answer, rank, references
from repograph.evidence import Evidence, repository_context
from repograph.explanations import documented_fact
from repograph.intent import prepare
from repograph.symbols import symbol_context
from repograph.hybrid import rank as rank_symbols


def select(data):
    global repo, sha, project, graph, definitions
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
            url=f'https://github.com/{repo}/blob/{sha}/{quote(s["file"])}#L{s["line"]}-L{s["line"]+len(s["code"])-1}',
        )
        for s in graph["symbols"]
        if s.get("code")
    ]


select(json.loads(Path("snapshot.json").read_text()))


def load_public(name, archive):
    # Analyze bytes only. Never extract user files into the interpreter environment.
    if len(archive) > 16 * 1024**2:
        raise ValueError("Archive exceeds 16 MiB.")
    with ZipFile(BytesIO(archive)) as z:
        revision = z.comment.decode("ascii")
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("Could not verify the GitHub revision.")
    parsed = inspect(archive, include_source=True, python_only=True)
    content = parsed.pop("project")
    if not content["rows"]:
        raise ValueError("No readable source or documentation was found.")
    if (
        len(content["graph"]["symbols"]) > 3000
        or len(content["graph"]["calls"]) > 10000
    ):
        raise ValueError("The graph is too large for a browser. Try a smaller project.")
    inventory = describe(name, revision, content["rows"])
    snapshot = sha256(f"{name}@{revision}".encode()).hexdigest()
    select(dict(repository=name, commit=revision, project=content))
    return dict(
        repository=name,
        commit=revision,
        snapshot=snapshot,
        graph=graph,
        inventory=inventory,
        assistant_files=len(inventory["files"]),
        stats=parsed["stats"],
        warnings=parsed["warnings"],
        functions=[],
        calls=[],
    )


def import_public(name, buffer):
    try:
        return json.dumps({"repo": load_public(name, buffer.to_bytes())})
    except (BadZipFile, ValueError, RuntimeError, OverflowError, RecursionError) as exc:
        return json.dumps({"error": str(exc)[:170]})


def search(query):
    return [
        hit for hit in rank_symbols(query, definitions, graph, 24) if hit["score"] > 0
    ]


def respond(payload):
    request = json.loads(payload)
    if "source" in request:
        return json.dumps(source_lines(project, request["source"]))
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
                else "No matching definitions. Try a function or class name."
            ),
        )
    else:
        scoped, ctx = prepare(repo, sha, project, query, search)
        if not ctx:
            ctx = repository_context(repo, sha, scoped, query, previous)
        if not ctx:
            ctx = symbol_context(repo, sha, scoped, query, previous)
        if not ctx:
            ctx = documented_fact(Evidence(repo, sha), scoped["rows"], query)
        if not ctx:
            rows = rank(scoped["rows"], query, previous, calls=scoped["calls"])
            ctx = "project", list(references(repo, sha, rows))
        from repograph.investigation import assemble
        ctx = assemble(repo, sha, scoped, query, ctx)
        result = answer(ctx, query, previous, source_only=True)
    return json.dumps({**result, "query": query})
