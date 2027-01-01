"""Cite the declarations behind static UI and HTTP relationships."""

import re
from .chat import references
from .framework import matches_path


def evidence(repo, sha, project):
    by_file = {}
    for path, _, start, body in project["rows"]:
        by_file.setdefault(path, []).append((start, body))

    def cite(item, name, line=None):
        line = line or item["line"]
        path = item["file"]
        for start, body in by_file.get(path, []):
            if start <= line <= start + body.count("\n"):
                code = body.split("\n")[line - start]
                return next(references(repo, sha, [(path, name, line, code)]))

    return cite


def describe_route(route, cite, add):
    name = route["handler"]
    if "mount" in route:
        add(
            "The Express app mounts this router here.",
            cite({"file": route["mount_file"]}, name, route["mount"]),
        )
    add(
        f'{route["framework"]} registers {route["method"]} {route["path"]} with {name}.',
        cite(route, name),
    )


def describe_link(graph, link, cite, add):
    source, target, label = link["source"], link["target"], link["label"]
    if "route" in link:
        add(
            f"{source} requests {label}. The handler match is inferred from the method and path.",
            cite(link, source),
        )
        describe_route(graph["routes"][link["route"]], cite, add)
    else:
        verb = "renders" if label == "renders" else "binds " + label + " to"
        add(f"{source} {verb} {target}.", cite(link, source))


def framework_context(repo, sha, project, query, matches):
    graph = project["graph"]
    if "framework" not in graph:
        return
    endpoint = re.search(
        r"\b(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)\s+(/[^\s?#`'\"]*)", query, re.I
    )
    listing = re.search(
        r"\b(?:list|show|which|what)\b.*\b(?:routes|endpoints)\b", query, re.I
    )
    requests = re.search(
        r"\b(?:requests?|endpoints?|API routes?)\b.*\b(?:call|make|use|fetch|hit|send)s?\b",
        query,
        re.I,
    )
    ui = re.search(r"\b(renders?|on[A-Z]\w*)\b", query)
    hits, lines = [], []
    cite = (
        evidence(repo, sha, project) if endpoint or listing or requests or ui else None
    )

    def add(text, hit):
        if hit:
            hits.append(hit)
            lines.append(f"{text} [{len(hits)}]")
        else:
            lines.append("Source outside indexed coverage.")

    target = None
    if endpoint or (
        listing
        and not requests
        and (not matches or query.lower().strip() == "list api routes")
    ):
        routes = graph["routes"]
        if endpoint:
            verb, path = endpoint.groups()
            routes = [
                r
                for r in routes
                if r["method"] == verb.upper()
                and matches_path(r["path"], path.rstrip("."))
            ]
            if len(routes) > 1:
                lines.append(
                    "Multiple possible handlers. Static analysis cannot determine which runs."
                )
        if len(routes) == 1:
            target = routes[0]["handler"]
        for route in routes[:12]:
            describe_route(route, cite, add)
        if len(routes) > 12:
            lines.append(f"Showing 12 of {len(routes)} indexed routes.")
    elif (requests or ui) and len(matches) == 1:
        target = matches[0]
        links = graph["framework"]
        if requests:
            candidates = [r for r in graph["requests"] if r["source"] == target]
            resolved = {
                (x["line"], x["label"]): x
                for x in links
                if "route" in x and x["source"] == target
            }
            for item in candidates[:12]:
                label = item["method"] + " " + item["path"]
                link = resolved.get((item["line"], label))
                if link:
                    describe_link(graph, link, cite, add)
                else:
                    add(
                        f'{target} requests {label}. Found {item["matches"]} candidate routes.',
                        cite(item, target),
                    )
        else:
            incoming = bool(re.search(r"\b(who|what component) renders\b", query, re.I))
            label = "renders" if ui[1].startswith("render") else ui[1]
            candidates = [
                x
                for x in links
                if x["label"] == label
                and x["target" if incoming else "source"] == target
            ]
            for link in candidates[:12]:
                describe_link(graph, link, cite, add)
            if not candidates:
                return
        if len(candidates) > 12:
            lines.append(f"Showing 12 of {len(candidates)} matches.")
    else:
        return
    if not hits:
        return "project", []
    return (
        "resolved",
        hits,
        dict(
            strategy="framework",
            tools=["Static framework analysis"],
            graph_target=target,
            answer="\n".join(lines),
            results=hits,
            citations=[h["url"] for h in hits],
        ),
    )
