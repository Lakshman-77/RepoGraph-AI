"""Answer symbol and relationship questions from a commit's typed graph."""

import re
from collections import defaultdict, deque
from .chat import references, is_test
from .framework_answers import describe_link, evidence, framework_context
from .grounding import call_evidence, focus_blocks


def resolve(text, nodes):
    tokens = set(re.findall(r"[\w$]+(?:\.[\w$]+)*", text))
    exact = sorted(tokens.intersection(nodes))
    if exact:
        return exact
    qualified = {t for t in tokens if "." in t}
    if qualified:
        return sorted(n for n in nodes if any(n.endswith("." + t) for t in qualified))
    explicit = re.search(
        r"(?:^|\b)(?:explain|describe|calls|function|method|class|callers of|callees of|define|change|does|where is)\s+[`']?(\w+)",
        text,
        re.I,
    )
    common = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "to",
        "from",
        "as",
        "in",
        "of",
        "on",
        "by",
        "with",
        "at",
        "for",
        "this",
        "it",
        "get",
        "set",
        "read",
        "run",
        "load",
        "send",
        "open",
        "request",
        "test",
        "main",
        "do",
        "is",
        "start",
        "work",
        "call",
        "use",
        "update",
        "data",
        "name",
        "process",
        "handle",
        "create",
        "build",
        "add",
        "find",
        "write",
    }
    return sorted(
        n
        for n in nodes
        if (last := n.split(".")[-1]) in tokens
        and (last not in common or explicit and explicit[1] == last)
    )


def symbol_context(repo, sha, project, query, previous):
    graph = project["graph"]
    nodes = {s["name"]: s for s in graph["symbols"]}
    route = re.search(
        r"\bfrom\s+[`']?([\w$.]+)[`']?\s+to\s+[`']?([\w$.]+)", query, re.I
    )
    if route:
        endpoints = [resolve("Explain " + t.rstrip("."), nodes) for t in route.groups()]
        if all(endpoints):
            matches = [n for group in endpoints for n in group]
        elif re.search(r"\b(trace|path|chain|reach)\b", query, re.I):
            return "project", []
        else:
            route = None
    if not route:
        render_query = re.search(r"\b(?:does|do) .+ render[?. ]*$", query, re.I)
        matches = resolve(
            re.sub(r" render[?. ]*$", "", query, flags=re.I) if render_query else query,
            nodes,
        )
        if render_query and len(matches) == 1 and matches[0] + ".render" in nodes:
            matches = [matches[0] + ".render"]
        framework = framework_context(repo, sha, project, query, matches)
        if framework:
            return framework
    if (
        not matches
        and not re.search(r"\w\.\w", query)
        and re.search(
            r"\b(it|its|this (?:class|method|function)|that method)\b", query, re.I
        )
    ):
        matches = resolve(previous, nodes)
    if not matches:
        if re.search(r"\b[A-Z]\w*\.\w+\b", query) and not re.search(
            r"\.(md|py|rst|js|ts)\b", query, re.I
        ):
            return "project", []
        return None

    def source(name):
        node = nodes[name]
        return next(
            references(
                repo,
                sha,
                [(node["file"], name, node["line"], "\n".join(node["code"][:12]))],
            )
        )

    if (
        len(matches) > 1
        and not route
        and not re.search(
            r"(?i)\b(?:tests?|fixtures?|examples?|compare|both|all)\b", query
        )
    ):
        production = [m for m in matches if not is_test(nodes[m]["file"])]
        if len(production) == 1 and "." in query.rstrip(".? "):
            matches = production
        explicit_call = re.search(r"(?i)\bhow does (\w+)\(\)", query)
        if explicit_call:
            roots = [
                m
                for m in production
                if m.split(".")[-1] == explicit_call[1]
                and nodes[m]["kind"] == "function"
            ]
            if len(roots) == 1:
                matches = roots
    if len(matches) > 1 and not route and re.match(r"(?i)^how does ", query):
        # An explicitly named class and its member outweigh unrelated verbs.
        members = [m for m in matches if nodes[m].get("owner") in matches]
        if len(members) == 1:
            matches = members
    if len(matches) > 1 and not (route and len(matches) == 2):
        return "clarify", [source(n) for n in matches[:10]]
    name = matches[0]
    node = nodes[name]
    kind = node["kind"]
    hits = []
    lines = []

    def add(text, hit):
        if not hit:
            lines.append("Source outside indexed coverage.")
            return
        hits.append(hit)
        lines.append(f"{text} [{len(hits)}]")

    def result():
        return (
            "resolved",
            hits,
            dict(
                strategy="symbol",
                tools=[
                    node.get("language", "Python") + " syntax tree",
                    "Resolved relationships",
                ],
                graph_target=name,
                answer="\n".join(lines),
                results=hits,
                citations=[h["url"] for h in hits],
            ),
        )

    q = query.lower()
    incoming = bool(
        re.search(
            r"\b(calls|callers|invokes|called by|uses|instantiates|creates an instance of)\b",
            q,
        )
    )
    outgoing = bool(
        re.search(r"\b(callees|dependencies|does .+ (?:call|invoke|use))\b", q)
    )
    impact = bool(
        re.search(r"\b(impact|break|affect|indirect|indirectly|transitive)\b", q)
    )
    edges = [(e["caller"], e["callee"], e["line"]) for e in graph["calls"]]
    rows = project["rows"]
    if re.search(
        r"\b(defined|declared|definition of|located|implemented|implementation location|location of (?:the )?(?:implementation|definition))\b",
        q,
    ) and not (route or incoming or outgoing or impact):
        add(
            f"{kind.capitalize()} {name} is defined in {node['file']} at line {node['line']}.",
            source(name),
        )
        return result()
    if route:
        target = matches[1]
        if target == name:
            add(f"Both names resolve to {name}.", source(name))
            return result()
        adjacency = defaultdict(list)
        for a, b, line in edges:
            adjacency[a].append((b, line, None))
        for link in graph.get("framework", []):
            adjacency[link["source"]].append((link["target"], link["line"], link))
        queue = deque([name])
        parents = {name: None}
        while queue and target not in parents:
            here = queue.popleft()
            for dest, line, link in adjacency[here]:
                if dest not in parents:
                    parents[dest] = (here, line, link)
                    queue.append(dest)
        if target not in parents:
            add(f"Start symbol: {name}.", source(name))
            add(f"Destination: {target}.", source(target))
            lines.append(
                "No directed call path was resolved. Dynamic calls may be missing."
            )
            return result()
        path = []
        while parents[target]:
            caller, line, link = parents[target]
            path.append((caller, target, line, link))
            target = caller
        lines.append(
            f"Shortest resolved path · {len(path)} hops. This is a static path, so branches may change what executes."
        )
        if len(path) > 16:
            lines.append("Showing the first 16 hops.")
        cite = evidence(repo, sha, project)
        for caller, callee, line, link in list(reversed(path))[:16]:
            if link:
                describe_link(graph, link, cite, add)
                continue
            fn = nodes[caller]
            code = next(
                (
                    body.split("\n")[line - first]
                    for file, _, first, body in rows
                    if file == fn["file"] and first <= line <= first + body.count("\n")
                ),
                None,
            )
            if code:
                add(
                    f"{caller} calls {callee} at line {line}.",
                    next(references(repo, sha, [(fn["file"], caller, line, code)])),
                )
            else:
                lines.append("Call site outside indexed text coverage.")
        return result()
    if incoming or outgoing or impact:
        forward = outgoing and not impact
        targets = {name}
        if impact and kind == "class":
            targets.update(k for k, v in nodes.items() if v.get("owner") == name)
        visited = set(targets)
        found = []
        for depth in range(1, 4 if impact else 2):
            following = set()
            for a, b, line in edges:
                src, dst = (a, b) if forward else (b, a)
                if src in targets:
                    found.append((depth, a, b, line))
                    if dst not in visited:
                        following.add(dst)
            targets = following
            visited.update(following)
        if (
            not found
            and incoming
            and kind == "function"
            and not node.get("language")
            and "." not in query.rstrip(".")
        ):
            return None
        add(
            f"{kind.capitalize()} {name} is defined in {node['file']} at line {node['line']}.",
            source(name),
        )
        if impact and kind == "class":
            lines.append("Includes calls to the class and its declared methods.")
        lines.append(
            f"Found {len(found)} statically resolved call site{'s' if len(found)!=1 else ''}. Dynamic calls may be missing."
            if found
            else "No matching calls were resolved. Dynamic calls may still exist."
        )
        if len(found) > 16:
            lines.append("Showing the first 16 sites.")
        found.sort(key=lambda item: (item[0], item[1], item[3]))
        paths = {nodes[a]["file"] for _, a, _, _ in found[:16]}
        sources = (
            {
                (p, start + i): s
                for p, _, start, body in rows
                for i, s in enumerate(body.split("\n"))
                if p in paths
            }
            if found
            else {}
        )
        for depth, a, b, line in found[:16]:
            path = nodes[a]["file"]
            code = sources.get((path, line))
            if not code:
                continue
            hit = next(references(repo, sha, [(path, a, line, code)]))
            prefix = f"Hop {depth} · " if impact else ""
            verb = "constructs" if nodes[b]["kind"] == "class" else "calls"
            add(f"{prefix}{a} {verb} {b} at line {line}.", hit)
        return result()
    if kind == "class":
        methods = [k for k, v in nodes.items() if v.get("owner") == name]
        children = [k for k, v in nodes.items() if name in v.get("bases", [])]
        add(f"{name} declares {len(methods)} methods in {node['file']}.", source(name))
        doc = re.search(r'"""(.+?)(?:\n\s*\n|""")', "\n".join(node["code"]), re.S)
        if doc:
            lines.append(" ".join(doc[1].split())[:360] + " [1]")
        if node["bases"]:
            lines.append(
                "Indexed base classes include " + ", ".join(node["bases"]) + ". [1]"
            )
        for child in children[:4]:
            add(f"{child} inherits from {name}.", source(child))
        if methods:
            lines.append(
                "Declared methods"
                if len(methods) <= 24
                else "First 24 declared methods"
            )
        for method in methods[:24]:
            definition = nodes[method]
            add(f"{method.split('.')[-1]} · line {definition['line']}", source(method))
        return result()
    if re.search(r"\b(test|tests|tested|testing)\b", q) and not node["name"].split(".")[
        -1
    ].startswith("test"):
        return None
    if kind == "method" and re.match(r"how does ", q):
        # A short wrapper often delegates the operation named in the question.
        delegate = re.search(
            r"(?m)^\s*return self\.(\w+)\(\)\s*$", "\n".join(node["code"])
        )
        if delegate and len(node["code"]) <= 8:
            child = node["owner"] + "." + delegate[1]
            if child in nodes and any(a == name and b == child for a, b, _ in edges):
                add(f"{name} returns the result of {child}().", source(name))
                snippet = "\n".join(nodes[child]["code"][:12]).strip()
                add(f"Implementation in {child}:\n{snippet}", source(child))
                return result()
    if node.get("language") and re.search(
        r"\b(buffer\w*|backpressure|unbounded|unlimited|queue limit)\b", q
    ):
        # Cite the guard that stops new work and any visible option defaults.
        for i, line in enumerate(node["code"]):
            guard = re.search(r"([\w.]+\.length(?:\s*-\s*\w+)?)\s*>=\s*(\w+)\b", line)
            if not guard or "&&" in line or not re.match(r"\s*if\s*\(", line):
                continue
            body = node["code"][i : i + 2]
            if len(body) != 2 or not re.match(r"^\s*return;", body[1]):
                continue
            start = node["line"] + i
            hit = next(
                references(repo, sha, [(node["file"], name, start, "\n".join(body))])
            )
            add(
                f"The guard returns when {guard[1]} reaches or exceeds {guard[2]}.", hit
            )
            defaults = "\n".join(node["code"][:12])
            if re.search(r"\b" + re.escape(guard[2]) + r"\s*=", defaults):
                option = guard[2]
                default = re.search(
                    r"\b" + re.escape(option) + r"\s*=\s*(\w+)\s*,", defaults
                )
                if default and re.search(
                    r"\b"
                    + re.escape(default[1])
                    + r"\s*=\s*(?:Number\.POSITIVE_INFINITY|Infinity)\s*,",
                    defaults,
                ):
                    add(
                        f"{option} defaults to {default[1]}, which defaults to infinity. With both defaults there is no finite cap from this check.",
                        source(name),
                    )
                else:
                    add(
                        "Check whether a finite limit is configured. The declaration starts with:\n"
                        + defaults,
                        source(name),
                    )
            return result()
    definition = dict(
        file=node["file"],
        first_line=node["line"],
        local=(
            name.split(".")[-1]
            if kind == "function"
            else ".".join(name.split(".")[-2:])
        ),
        end=node["end"],
    )
    if node.get("language"):
        # Exact AST spans prevent adjacent functions from leaking into an explanation.
        code = node["code"]
        selected = [
            (node["file"], name, node["line"] + i, "\n".join(code[i : i + 20])[:2400])
            for i in range(0, len(code), 20)
        ]
    else:
        selected = focus_blocks(rows, name, definition, query)
    if not selected:
        return "project", []
    facts = call_evidence(repo, sha, rows, nodes, edges, name)
    if kind == "method":
        facts.insert(
            0,
            (
                f"{name} is declared by {node['owner']} at line {node['line']}.",
                source(name),
            ),
        )
    retry = node.get("retry")
    if retry and re.search(
        r"\b(explain|describe|how|return|raise|exception|fail|error|what does)\w*\b", q
    ):
        start = retry["start"]
        snippet = node["code"][start - node["line"] :]
        if start + len(snippet) - 1 == node["end"]:
            hit = next(
                references(repo, sha, [(node["file"], name, start, "\n".join(snippet))])
            )
            add(
                f"{name} tries each item from {retry['items']} and returns the first successful result of {retry['value']}.",
                hit,
            )
            lines.append(
                f"If an attempt raises {retry['exception']}, the loop saves it and continues. If every attempt raises that exception, the code raises the last one after the loop. [1]"
            )
            for text, ref in facts:
                add(text, ref)
            return result()
    return kind, list(references(repo, sha, selected)), name, facts
