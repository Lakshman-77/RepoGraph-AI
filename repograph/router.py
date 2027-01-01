"""Bounded, rule-based tool selection for natural-language Python questions."""
import re
from urllib.parse import quote

from .graph import evidence, read_edges
from .search import connect, retrieve


def definitions(snapshot):
    """One first chunk per symbol, even if a function spans several windows."""
    with connect() as db:
        rows = db.execute("""SELECT DISTINCT ON (symbol) symbol, path, first_line,
            last_line, snippet, repo, revision FROM repograph_chunks
            WHERE snapshot = %s ORDER BY symbol, position""", (snapshot,)).fetchall()
    return {name: dict(name=name, file=path, first_line=a, last_line=b,
                       snippet=code, score=None,
                       url=f"https://github.com/{repo}/blob/{sha}/{quote(path)}#L{a}-L{b}")
            for name, path, a, b, code, repo, sha in rows}


def matches(query, names):
    tokens = set(re.findall(r"\b\w+(?:\.\w+)*\b", query))
    return sorted(n for n in names if n in tokens or n.rsplit(".", 1)[-1] in tokens)


def intent(query):
    # A negated side effect is a constraint on a lookup, not a change request.
    q = re.sub(r"\bwithout\s+(?:changing|modifying|removing|renaming)\b", "", query.lower())
    if re.search(r"\b(impacts?|impacted|affected|affect|breaks?|blast radius|what happens if|consequences of)\b", q):
        return "impact", "callers"
    if re.search(r"\b(?:if|after|when|would|could)\b.*\b(?:chang|modif|remov|renam|refactor|delet)\w*\b", q):
        return "impact", "callers"
    if re.search(r"\b(called by|used by|invoked by)\s+\w+", q) and not re.search(
            r"\b(is|are)\s+\S+\s+(called|used|invoked) by", q):
        return "dependencies", "callees"
    if re.search(r"\b(callees?|downstream|dependencies of|depends on what)\b", q) or re.search(
            r"\b(does|do)\b.*\b(call|invoke|use|depend on)\b", q):
        return "dependencies", "callees"
    if re.search(r"\b(callers?|upstream|dependents?|depends? on|rel(?:y|ies) on|calls?|uses?|invokes?|"
                 r"called|referenced|used|invoked)\b", q):
        return "dependencies", "callers"
    if re.search(r"\b(defined|definition|declared|locate|implemented|source of)\b", q):
        return "definition", None
    return "lookup", None


def lookup(rows, strategy, tools):
    first = rows[0]
    label = "Definition" if strategy == "symbol" else "Closest semantic match"
    return dict(strategy=strategy, tools=tools, target=first["name"], selection=strategy,
                direction=None, reachable=None, citations=[r["url"] for r in rows],
                answer=f"{label} is {first['name']} in {first['file']} at line {first['first_line']} [1].",
                results=[dict(**r, relation=strategy, path=[]) for r in rows])


def module_callers(module, seeds, ranked, edges, depth, limit):
    """Find external callers of any function in a module via a multi-source BFS."""
    from collections import defaultdict, deque
    incoming = defaultdict(list)
    for a, b, line in edges:
        incoming[b].append((a, line))
    best = {}
    for item in ranked:
        best.setdefault(item["name"], item)
    queue = deque(seeds)
    paths = {name: [] for name in seeds}
    while queue:
        callee = queue.popleft()
        if len(paths[callee]) >= depth:
            continue
        for caller, line in incoming[callee]:
            if caller in paths:
                continue
            url = best[caller]["url"].split("#")[0] + f"#L{line}"
            paths[caller] = [dict(caller=caller, callee=callee, line=line, url=url)] + paths[callee]
            queue.append(caller)
    names = sorted((n for n in paths if paths[n]),
                   key=lambda n: (len(paths[n]), -best[n]["score"], n))
    citations = [best[seeds[0]]["url"].split("#")[0]]
    answer = [f"Found {len(names)} external callers of {module} [1]."]
    rows = []
    for name in names[:limit]:
        chain = paths[name]
        for edge in chain:
            if edge["url"] not in citations:
                citations.append(edge["url"])
            edge["reference"] = f"[{citations.index(edge['url']) + 1}]"
        answer.append(" → ".join([f"{e['caller']} {e['reference']}" for e in chain] +
                                  [chain[-1]["callee"]]))
        rows.append(dict(**best[name], relation="callers", path=chain))
    return dict(target=module, selection="module", direction="callers", reachable=len(names),
                results=rows, citations=citations, answer="\n".join(answer))


def route(snapshot, query, target=None, depth=2, limit=5, generate=False):
    catalog = definitions(snapshot)
    if not catalog:
        return None
    tools = ["symbol lookup"]
    task, direction = intent(query)
    if target and target not in catalog:
        raise ValueError("Unknown target. Select an indexed function.")
    options = [target] if target else matches(query, catalog)
    if len(options) > 1:
        return dict(strategy="clarify", tools=tools, choices=options, results=[],
                    answer="Several functions match. Choose one to continue.")
    name = options[0] if options else None
    if not name and re.search(r"`[^`]+`|\b\w+\s*\(\)|\b\w+_\w+\b", query):
        return dict(strategy="unresolved", tools=tools, results=[],
                    answer="No indexed function matches that identifier. Check its spelling or try a description.")

    if task == "lookup" and name and re.search(
            r"\b(?:change|changing|remove|rename|modify|refactor|delete)\b", query, re.I):
        task, direction = "impact", "callers"
    if not direction and name:
        return lookup([catalog[name]], "symbol", tools)
    if not direction:
        tools.append("vector search")
        return lookup(retrieve(snapshot, query, limit), "semantic", tools)

    tokens = set(re.findall(r"\b\w+(?:\.\w+)*\b", query))
    modules = sorted({n.rsplit(".", 1)[0] for n in catalog})
    scopes = [m for m in modules if m in tokens or m.split(".")[-1] in tokens]
    if not name and direction == "callers" and len(scopes) > 1:
        return dict(strategy="clarify", tools=tools, results=[],
                    choices=[n for n in catalog if n.rsplit(".", 1)[0] in scopes],
                    answer="Multiple modules match. Select a function to trace.")
    hybrid = not name or task == "impact"
    if hybrid:
        tools.append("vector search")
        # Keep graph expansion tied to the named target, even if a test scores higher.
        ranked = retrieve(snapshot, query, 1000)
    else:
        ranked = list(catalog.values())
    tools.append("reverse calls" if direction == "callers" else "forward calls")
    if re.search(r"\b(direct|directly|immediate)\b", query, re.I) and not re.search(
            r"\b(indirect|indirectly|transitive)\b", query, re.I):
        depth = 1
    edges = read_edges(snapshot)
    if not name and direction == "callers" and scopes:
        seeds = [n for n in catalog if n.rsplit(".", 1)[0] == scopes[0]]
        report = module_callers(scopes[0], seeds, ranked, edges, depth, limit)
        return dict(**report, strategy="hybrid", tools=tools, depth=depth)
    report = evidence(ranked, edges, query, name, direction, depth, limit)
    report.update(strategy="hybrid" if hybrid else "graph", tools=tools, depth=depth,
                  selection="explicit" if target else "symbol" if name else "semantic")
    if generate and report["results"]:
        from .answer import summarize
        report["generated_summary"] = summarize(query, report, ranked)
        tools.append("local path selection")
    return report
