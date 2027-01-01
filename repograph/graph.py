"""Bounded call-graph retrieval with inspectable, directed evidence."""
from collections import defaultdict, deque
import re

from .search import snapshot_id, connect, retrieve


def anchor(query, names, explicit):
    if explicit:
        if explicit not in names:
            raise ValueError("Unknown target. Use a fully qualified indexed function.")
        return explicit, "explicit"
    tokens = set(re.findall(r"[\w.]+", query))
    exact = [name for name in names if name in tokens]
    matches = exact or [name for name in names if name.split(".")[-1] in tokens]
    if len(matches) == 1:
        return matches[0], "symbol"
    if len(matches) > 1:
        raise ValueError("Multiple matching functions. Specify target by qualified name.")
    return next(iter(names)), "semantic"


def paths(edges, seed, direction, depth):
    """Walk upstream and downstream separately to avoid treating siblings as callers."""
    adjacency = defaultdict(list)
    for caller, callee, line in edges:
        edge = dict(caller=caller, callee=callee, line=line)
        adjacency[caller if direction == "callees" else callee].append(edge)
    found = {seed: []}
    queue = deque([seed])
    while queue:
        curr = queue.popleft()
        if len(found[curr]) >= depth:
            continue
        for edge in adjacency[curr]:
            upstream = direction == "callers"
            other = edge["caller" if upstream else "callee"]
            if other in found:
                continue
            found[other] = ([edge] + found[curr] if upstream else found[curr] + [edge])
            queue.append(other)
    del found[seed]
    return found


def evidence(ranked, edges, query, target, direction, depth, limit):
    best = {}
    for chunk in ranked:
        best.setdefault(chunk["name"], chunk)
    seed, method = anchor(query, best, target)
    routes = {}
    for mode in (["callers", "callees"] if direction == "both" else [direction]):
        for name, chain in paths(edges, seed, mode, depth).items():
            if name not in routes or len(chain) < len(routes[name][1]):
                routes[name] = (mode, chain)

    ordered = sorted(routes, key=lambda n: (len(routes[n][1]), -(best[n]["score"] or 0), n))
    if direction == "both":
        ordered = [seed] + ordered + [n for n in best if n != seed and n not in routes]

    results, citations, statements = [], [], []
    def cite(url):
        if url not in citations:
            citations.append(url)
        return f"[{citations.index(url) + 1}]"

    label = "Closest semantic match" if method == "semantic" else "Target"
    statements.append(f"{label} is {seed} {cite(best[seed]['url'])}.")
    if routes:
        direct = sum(len(chain) == 1 for _, chain in routes.values())
        noun = {"both": "related functions", "callers": "callers", "callees": "callees"}[direction]
        statements.append(f"Found {len(routes)} {noun} within {depth} hop(s). "
                          f"{direct} direct and {len(routes) - direct} indirect.")
    for name in ordered[:limit]:
        relation, chain = routes.get(name, ("target" if name == seed else "semantic", []))
        proof = []
        for edge in chain:
            url = best[edge["caller"]]["url"].split("#")[0] + f"#L{edge['line']}"
            proof.append(dict(**edge, url=url, reference=cite(url)))
        results.append(dict(**best[name], relation=relation, path=proof))
        if proof:
            text = " → ".join([f"{e['caller']} {e['reference']}" for e in proof] +
                              [proof[-1]["callee"]])
            statements.append(text)
    if not routes:
        statements.append("No matching calls were resolved in this static graph.")
    elif direction == "callers":
        statements.append("These callers may be affected. The graph cannot predict breakage.")
    return dict(target=seed, selection=method, direction=direction, reachable=len(routes),
                results=results, citations=citations, answer="\n".join(statements))


def read_edges(snapshot):
    with connect() as db:
        repo, sha = db.execute("""SELECT repo, revision FROM repograph_chunks
            WHERE snapshot = %s LIMIT 1""", (snapshot,)).fetchone()
        if snapshot_id(repo,sha) != snapshot:
            raise ValueError("This snapshot predates graph indexing. Run POST /index again.")
        edges = db.execute("""SELECT caller, callee, line FROM repograph_calls
            WHERE snapshot = %s ORDER BY caller, callee, line""", (snapshot,)).fetchall()
    return edges


def ask(snapshot, query, target, direction, depth, limit, generate):
    # Indexing caps each snapshot at 1,000 chunks. Keep its best chunk per symbol.
    ranked = retrieve(snapshot, query, 1000)
    if not ranked:
        return None
    edges = read_edges(snapshot)
    report = evidence(ranked, edges, query, target, direction, depth, limit)
    if generate:
        from .answer import summarize
        report["generated_summary"] = summarize(query, report, ranked)
    return report
