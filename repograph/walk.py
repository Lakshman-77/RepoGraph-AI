"""Explain directed calls and scoped operations without executing repository code."""

from collections import defaultdict, deque
import ast
import re
import textwrap
from .execution import python_facts, web_facts
from .planning import role


def scoped(query, nodes):
    """Require an explicit, unique owner before resolving a common member name."""
    tokens = set(re.findall(r"[\w$]+(?:\.[\w$]+)*", query))
    owners = {
        n
        for n, v in nodes.items()
        if v["kind"] == "class"
        and n.split(".")[-1] in tokens
        and role(v["file"]) == "implementation"
    }
    names = []
    for key, node in nodes.items():
        if not node.get("owner") or role(node["file"]) != "implementation":
            continue
        leaf = key.split(".")[-1]
        if (node["owner"] in owners and leaf in tokens) or any(
            "." in t and (key == t or key.endswith("." + t)) for t in tokens
        ):
            names.append(key)
    if len({nodes[k]["owner"] for k in names}) != 1:
        return []
    return sorted(names, key=lambda n: query.find(n.split(".")[-1]))


def visible(text):
    return re.sub(r"\[(\d+)\]", r"[ \1 ]", text)


def span(node, start, end):
    i = max(0, start - node["line"])
    code = node["code"][i : end - node["line"] + 1]
    return node["file"], node["name"], node["line"] + i, "\n".join(code)


def outcomes(node):
    source = textwrap.dedent("\n".join(node["code"]))
    if len(source) > 32000 or node.get("end", 0) - node.get("line", 0) >= len(
        node["code"]
    ):
        return
    if node["file"].endswith(".py"):
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            return
        if not tree.body or not isinstance(
            tree.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            return
        if any(
            isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n is not tree.body[0]
            for n in ast.walk(tree)
        ):
            return
        facts = python_facts(source)
    else:
        # A method fragment needs the class grammar, on the same first line.
        if node.get("owner"):
            source = "class Scope {" + source + "\n}"
        # Never attribute a nested callback return to its enclosing method.
        from .ecma import parser, FUNCTIONS

        ext = node["file"].rsplit(".", 1)[-1]
        root = (
            parser(
                "tsx" if ext == "tsx" else "ts" if ext in {"ts", "mts", "cts"} else "js"
            )
            .parse(source.encode())
            .root_node
        )
        if root.has_error:
            return
        stack = [root]
        count = 0
        while stack:
            item = stack.pop()
            count += item.type in FUNCTIONS
            if count > 1:
                return
            stack.extend(item.named_children)
        if count != 1:
            return
        facts = web_facts(node["file"], source)
    for fact in facts:
        if (
            fact.kind not in ("return", "raise", "assign", "call")
            or len(fact.text) >= 220
            or fact.end - fact.line > 8
        ):
            continue
        if fact.kind == "call" and not re.search(
            r"^(?:self|this)\.[\w.#]+\.(?:set|add|append|push|pop|popleft|delete|clear|remove|update)\(",
            fact.text,
        ):
            continue
        if fact.kind == "assign" and not fact.condition:
            continue
        yield fact


def path_to(start, targets, edges):
    queue = deque([(start, [])])
    seen = {start}
    while queue and len(seen) <= 400:
        name, path = queue.popleft()
        if len(path) >= 5:
            continue
        for line, dest in edges[name]:
            if dest in seen:
                continue
            step = path + [(name, line, dest)]
            if dest in targets:
                return step
            seen.add(dest)
            queue.append((dest, step))
    return []


def complete_nodes(nodes, keys, rows):
    """Recover bounded function bodies only when the stored prefix matches."""
    from .execution import index_files

    candidates = [
        nodes[k]
        for k in keys
        if nodes[k]["kind"] != "class"
        and len(nodes[k]["code"]) == 80
        and 80 <= nodes[k].get("end", 0) - nodes[k]["line"] < 320
    ]
    if not candidates:
        return nodes
    files = index_files(rows, {n["file"] for n in candidates})
    result = dict(nodes)
    for node in candidates:
        body = files.get(node["file"], [])[node["line"] - 1 : node["end"]]
        if len(body) != node["end"] - node["line"] + 1 or not body[-1].strip():
            continue
        if not node["file"].endswith(".py"):
            # The parser starts at the function, after any module export keyword.
            body[0] = re.sub(r"^\s*export\s+(?:default\s+)?", "", body[0])
        if any(a.strip() != b.strip() for a, b in zip(body, node["code"])):
            continue
        result[node["name"]] = dict(node, code=body)
    return result


def named_route(question, nodes):
    """Resolve explicit endpoints independently, including common method names."""
    token = r"[`']?([a-zA-Z_]\w*(?:\.\w+)*)[`']?(?:\(\))?"
    route = re.search(
        r"(?i)\btrace (?:the (?:call |execution )?flow )?from "
        + token
        + r"(?:\s+(?:through|via)\s+"
        + token
        + r")?\s+to\s+"
        + token,
        question,
    )
    if not route:
        return []
    result = []
    for term in route.groups():
        if not term:
            continue
        options = [
            k
            for k, n in nodes.items()
            if (k == term or k.endswith("." + term))
            and n["kind"] != "class"
            and role(n["file"]) == "implementation"
        ]
        if len(options) != 1:
            return []
        result.append(options[0])
    return result


def explain(ev, graph, nodes, matches, question, rows=()):
    q = question.lower()
    # Preserve the symbol inspector's graph focus, specialized retry-loop
    # evidence and call listing for direct navigation requests.
    if re.fullmatch(
        r"\s*(?:explain|describe)\s+[`']?[\w$.]+[`']?(?:\s+and how it works)?[?.!]?\s*",
        q,
    ) or re.fullmatch(r"\s*what does [`']?[\w$.]+[`']? call\??\s*", q):
        return
    if re.search(
        r"\b(?:callers|callees?|impact|affected|tests?|defined|located|who calls|what calls|path from|dependencies)\b",
        q,
    ):
        return
    if "caller" in q.split() and not re.search(
        r"\b(?:trace|returns?|result|through)\b", q
    ):
        return
    waypoints = named_route(question, nodes)
    explicit = waypoints or scoped(question, nodes)
    trace = bool(
        re.search(
            r"\b(?:trace|flow|steps|pipeline|dispatch|through|interact|calls? into|pass(?:es)? .+ to)\b",
            q,
        )
    )
    compare = bool(re.search(r"\b(compare|difference|differ|versus|vs)\b", q))
    behavior = bool(
        re.search(
            r"\b(?:how|when|why|what happens|returns?|raises?|throws?|if|handle|explain)\b",
            q,
        )
    )
    if not (trace or behavior or compare):
        return
    names = explicit or [
        n
        for n in matches
        if role(nodes[n]["file"]) == "implementation" and nodes[n]["kind"] != "class"
    ]
    start = re.search(
        r"(?i)\b(?:how (?:does|do)|trace(?: how)?|follow)\s+(?:the\s+)?(?:public\s+|exported\s+)?`?([\w$]+)",
        question,
    )
    if (
        start
        and trace
        and not explicit
        and not compare
        and start[1].lower() not in {"from", "the", "how", "a", "an", "this"}
    ):
        roots = [
            k
            for k, n in nodes.items()
            if k.split(".")[-1] == start[1]
            and n["kind"] != "class"
            and role(n["file"]) == "implementation"
        ]
        if len(roots) == 1 and not names:
            names = roots
    if start and not explicit and not compare:
        preferred = [k for k in names if k.split(".")[-1] == start[1]]
        # Preserve named destinations, even if another word matches a symbol.
        destinations = set(
            re.findall(
                r"\b(?:to|via|through|into)\s+`?([\w$]+)|([\w$]+)\s*\(", question
            )
        )
        targets = {part for pair in destinations for part in pair if part}
        if len(preferred) == 1 and not any(
            n not in preferred and n.split(".")[-1] in targets for n in names
        ):
            names = preferred
    if not names or len(names) > 6:
        return
    if (
        not waypoints
        and re.search(r"\b(?:trace|path) from\b.*\bto\b", q)
        and len(names) != 2
    ):
        return
    if (
        not explicit
        and not trace
        and not re.search(r"(?i)\bhow (?:does|do)\b", question)
    ):
        return
    if (
        not waypoints
        and len(names) > 1
        and len({n.split(".")[-1] for n in names}) != len(names)
    ):
        return
    if not waypoints:
        names.sort(key=lambda n: question.find(n.split(".")[-1]))
    eligible = {k for k, n in nodes.items() if role(n["file"]) == "implementation"}
    # Restore source lazily for just the bounded walk. The graph edge already
    # has a parser-resolved target and source line even if the preview ends early.
    edges = defaultdict(list)
    for edge in graph.get("calls", []):
        a, b, line = edge["caller"], edge["callee"], edge["line"]
        if (
            a in eligible
            and b in eligible
            and nodes[a]["line"]
            <= line
            <= nodes[a].get("end", nodes[a]["line"] + len(nodes[a]["code"]) - 1)
        ):
            edges[a].append((line, b))
    for lst in edges.values():
        lst.sort()
    root = names[0]
    route = []
    if len(names) > 1 and not compare:
        if waypoints:
            for a, b in zip(names, names[1:]):
                segment = path_to(a, {b}, edges)
                if not segment or len(route) + len(segment) > 6:
                    return ev.result(
                        f"I could not verify a bounded call path from {a} to {b}."
                    )
                route.extend(segment)
        else:
            route = path_to(root, set(names[1:]), edges)
        if not route and not explicit:
            return
    if not route and not compare and len(names) > 1:
        return
    if not route and not compare:
        queue = deque([(root, 0)])
        seen = {root}
        while queue and len(route) < 6:
            name, depth = queue.popleft()
            if depth >= 4:
                continue
            for line, dest in edges[name]:
                if dest in seen:
                    continue
                route.append((name, line, dest))
                seen.add(dest)
                queue.append((dest, depth + 1))
                if len(route) >= 6:
                    break
    from .flow import inspect_flow, binding

    nodes = complete_nodes(nodes, set(names) | {d for _, _, d in route}, rows)
    # Discard unreachable descendants if an intermediate call lacks source.
    reachable = {root}
    supported = []
    for a, line, b in route:
        if a in reachable and line - nodes[a]["line"] < len(nodes[a]["code"]):
            supported.append((a, line, b))
            reachable.add(b)
    if not compare and not set(names).issubset(reachable):
        return
    route = supported
    flows = {
        k: inspect_flow(nodes[k])
        for k in dict.fromkeys([root] + [d for _, _, d in route] + names)
    }
    callbacks = bool(flows[root].notes) and (
        trace
        or re.search(
            r"\b(?:callback|event|listener|handler|trigger|register|subscribe|closure|emit|dispatch|how does)\b",
            q,
        )
    )
    from .discovery import property_reads

    properties = list(property_reads(nodes[root], nodes, rows))[:2] if trace else []
    if not explicit and not route and not callbacks and not properties:
        return
    if not trace and not explicit and len(route) < 2 and not callbacks:
        return
    if compare and (not explicit or len(names) != 2):
        return
    visited = list(dict.fromkeys([root] + [d for _, _, d in route] + names))
    for i, (caller, line, target) in enumerate(route, 1):
        node = nodes[caller]
        raw = node["code"][line - node["line"]].strip()
        detail, end = binding(
            flows[caller], flows[target], line - node["line"] + 1, target
        )
        refs = [span(node, line, node["line"] + end - 1)]
        if "←" in detail and len(ev.hits) < 6:
            dest = nodes[target]
            refs.append(
                span(dest, dest["line"], dest["line"] + flows[target].header_end - 1)
            )
        elif "←" in detail:
            detail = ""
        if "returned by caller" in detail:
            detail += f" · {caller.split('.')[-1]} returns the result of {target.split('.')[-1]}"
        ev.add(
            visible(
                f"{i}. {caller} → {target} · {raw[:200]}"
                + (f" · {detail}" if detail else "")
            ),
            *refs,
        )
    if not compare:
        for line, key, declaration in properties:
            if len(ev.hits) > 8:
                break
            ev.add(
                f"{root} reads the property {key} at line {line}.",
                span(nodes[root], line, line),
                declaration,
            )
            visited.append(key)
            flows[key] = inspect_flow(nodes[key])
        for key in visited[:4]:
            flow = flows[key]
            node = nodes[key]
            details = sorted(flow.notes)
            if not details or len(ev.hits) >= 10:
                continue
            if len(details) > 12:
                terms = set(re.findall(r"\w{4,}", q))

                def priority(item):
                    label = item[2].lower()
                    return (
                        3 * sum(t in label for t in terms if t != "callback")
                        + 2
                        * ("callback passed" in label or "returns a closure" in label)
                        + 3
                        * int(
                            "resolve(" in label
                            or "reject(" in label
                            or "return " in label
                        )
                        + 3 * int("[" in label and "](" in label)
                        + int("=" in label)
                        - 2 * int("debug(" in label or "createerror(" in label)
                    )

                details = sorted(sorted(details, key=priority, reverse=True)[:12])
            start = node["line"] + details[0][0] - 1
            end = node["line"] + max(row[1] for row in details) - 1
            ev.add(
                visible(
                    key
                    + " · source order\n"
                    + "\n".join(
                        f"L{node['line']+a-1} · {label}" for a, _, label in details
                    )
                ),
                span(node, start, end),
            )
    # Reserve evidence for the terminal operation instead of spending the
    # entire budget on branches in the entry point.
    if route and trace:
        terminal = route[-1][2]
        visited = [terminal] + [k for k in visited if k != terminal]
    for key in visited[:7]:
        node = nodes[key]
        if node["kind"] == "class":
            continue
        facts = list(outcomes(node))
        exits = {f.line for f in facts if f.kind in ("return", "raise")}
        facts = [f for f in facts if not (f.kind == "call" and f.line in exits)]
        if not facts:
            continue
        # Leave room for a downstream outcome even in a branch-heavy caller.
        if len(facts) > 6:
            relevant = [
                f for f in facts if f.kind != "assign" or "caught " not in f.condition
            ]
            if relevant:
                facts = relevant
        # Include exceptional exits as well as the final return path.
        selected = (
            facts
            if len(facts) <= 6
            else [
                facts[0],
                next((f for f in facts[1:-1] if f.kind == "raise"), facts[1]),
                facts[-1],
            ]
        )
        for fact in selected:
            if len(ev.hits) >= 12:
                break
            line = node["line"] + fact.line - 1
            if not fact.condition and any(c == key and l == line for c, l, _ in route):
                continue
            first = node["line"] if fact.condition else line
            label = f"when {fact.condition} · " if fact.condition else ""
            if (
                fact.kind == "return"
                and "this.#" in fact.text
                and not any(c == key and l == line for c, l, _ in route)
            ):
                label += "private dispatch, target unverified · "
            if fact.text == "raise":
                label += "re-raises the active exception · "
            elif fact.kind == "return" and key != root:
                label += "returns to its caller · "
            if compare and node["code"]:
                first = node["line"]
                if re.search(r"\basync\b", node["code"][0]):
                    label = "async · " + label
            ev.add(
                visible(f"{key} · {label}{fact.text}"),
                span(node, first, node["line"] + fact.end - 1),
            )
    if ev.hits:
        if len(route) > 1 and all(a[2] == b[0] for a, b in zip(route, route[1:])):
            # Only claim a return chain for direct forwarding at every hop.
            if all(
                "returned by caller"
                in binding(flows[c], flows[t], line - nodes[c]["line"] + 1, t)[0]
                for c, line, t in route
            ):
                markers = " ".join(
                    dict.fromkeys(
                        m
                        for line in ev.lines[: len(route)]
                        for m in re.findall(r"\[\d+\]", line)
                    )
                )
                ev.lines.append(
                    "On this path the result flows back through "
                    + " → ".join([route[-1][2]] + [c for c, _, _ in reversed(route)])
                    + ". "
                    + markers
                )
        ev.lines.append(
            "Static call sites and selected outcomes. Branches may skip calls. Dynamic dispatch and callbacks can change the runtime path."
            if route or callbacks
            else "Selected source branches. Earlier exits and unshown conditions may also apply."
        )
        result = ev.result()
        result[2]["tools"].append("Scoped call traversal")
        return result


def implementation_hits(query, hits):
    """Prefer implementation for behavior questions. Preserve coordinates when hiding commented-out code."""
    if re.search(
        r"(?i)\b(?:tests?|benchmarks?|examples?|usage|docs?|readme|overview|installation|documentation)\b",
        query,
    ):
        return hits
    if not re.search(
        r"(?i)\b(?:if|when|returns?|raises?|throws?|fails?|how does|how do|trace|flow|implementation|algorithm|strict|default|handles?)\b",
        query,
    ):
        return hits
    result = []
    for hit in hits:
        if role(hit["file"]) != "implementation":
            continue
        s = hit["snippet"]
        lines = s.split("\n")
        code = "\n".join(
            "" if re.match(r"^\s*(?://|#|/\*|\*[/ ])", line) else line for line in lines
        )
        if code.strip():
            result.append(dict(hit, snippet=code))
    return result or hits
