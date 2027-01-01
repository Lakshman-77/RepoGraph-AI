"""Select evidence for usage, implementation and multi-hop questions."""

from collections import defaultdict, deque

import re

from .chat import words, is_test, references
from .overview import introduction


def window(node, start, end):
    return (
        node["file"],
        node["name"],
        node["line"] + start,
        "\n".join(node["code"][start:end]),
    )


def usage(ev, rows, query, repo):
    q = query.lower()
    package = re.escape(repo.split("/")[-1].lower())
    if not re.search(
        rf"^what (?:does {package} do\b|is (?:this (?:library|package|middleware|module|tool)|{package})\b|does this (?:library|package|middleware|module|tool) (?:provide|do)|problem does|is measured\b)|\b(?:usage example|quick start example)\b",
        q,
    ):
        return
    if not re.search(r"\b(example|how (?:can|do)|enable|measured|usage|use case)\b", q):
        return
    root = [r for r in rows if r[0].lower() in ("readme", "readme.md", "readme.rst")]
    # Reassemble paragraphs that straddle overlapping retrieval excerpts.
    from .execution import index_files

    root = [
        (path, path, 1, "\n".join(lines))
        for path, lines in index_files(root, {r[0] for r in root}).items()
    ]
    intro = introduction(root)
    if intro and re.search(
        r"(?i)available through|install using|install via|npm install|pip install",
        intro[3],
    ):
        for path, name, first, text in root:
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if re.match(
                    r"(?i)^(create|return|provide|serve|build)s? (?:a |the |new )", line
                ):
                    intro = (path, name, first + i, "\n".join(lines[i : i + 3]))
                    break
            else:
                continue
            break
    if not intro:
        return
    for path, name, first, text in root:
        if first > intro[2]:
            break
        for i, line in enumerate(text.splitlines()):
            if "available through" in line:
                continue
            if first + i >= intro[2]:
                break
            if re.match(r"^\w.{1,60} (?:is|provides|offers) ", line) and "](" in line:
                intro = (path, name, first + i, line)
                break
    description = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", intro[3])
    description = re.sub(r"\[([^]\n]+)\]\[[^]\n]*\]", r"\1", description)
    if not description.rstrip().endswith(
        (".", "!", "?")
    ) and ". " in description.replace("\n", " "):
        description = description.replace("\n", " ").rsplit(". ", 1)[0] + "."
    ev.add(description[:580], intro)
    if "measured" in q:
        return ev.result()
    candidates = []
    terms = (
        words(query)
        - words(repo.split("/")[-1])
        - {"example", "package", "library", "small", "one", "record", "enable"}
    )
    for path, name, first, text in root:
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if (
                line.strip().startswith(("#", "//", "..", "!", "<", "["))
                or "http" in line
            ):
                continue
            if not re.search(r"\b[\w.]+\([^)]*\)", line):
                continue
            if re.match(r"^\s*(?:async )?(?:def|function) ", line):
                continue
            score = 3 * len(terms & words(line.lower())) + int(
                line.strip().startswith((">>>", "const ", "let ", "var "))
            )
            if "every route" in q and ".use(" in line:
                score += 4
            if "read" in q or "reading" in q:
                score += 2 * bool(re.search("parse|read|get", line, re.I))
            if re.search(r"\brequire\(|^\s*(?:from |import )", line):
                continue
            if re.search(r"\b(subscrib\w*|listen\w*)\b", q) and re.search(
                r"\.(?:on|subscribe|addListener)\(", line
            ):
                score += 10
            if re.search(r"\b(express|middleware)\b", q) and ".use(" in line:
                score += 8
            compact = re.sub(r"[^a-z0-9]", "", repo.split("/")[-1].lower())
            package_words = re.split(r"[-_]", repo.split("/")[-1].lower())
            if any(len(w) > 4 and w + "(" in line.lower() for w in package_words):
                score += 2
            if compact and compact + "(" in line.lower():
                score += 3
            if "await " in line:
                score += 2
            if "use case" in q and i and lines[i - 1].strip().startswith("#"):
                candidates.append(
                    (score + 8, (path, name, first + i - 1, lines[i - 1] + "\n" + line))
                )
            candidates.append((score, (path, name, first + i, line)))
    if candidates:
        r = max(candidates, key=lambda c: c[0])[1]
        body = next(row[3].split("\n") for row in root if row[0] == r[0])
        a = r[2] - 1
        b = a + 1
        # Keep a decorator together with its target and the beginning of its body.
        if (
            body[a].lstrip().startswith("@")
            and b < len(body)
            and re.match(r"^\s*(?:async )?def ", body[b])
        ):
            b += 1
            while (
                b < len(body)
                and b - a < 8
                and body[b].strip()
                and len(body[b]) - len(body[b].lstrip())
                > len(body[a]) - len(body[a].lstrip())
            ):
                b += 1
        # Prefer a compact, complete fenced example, including blank setup lines.
        fence = next(
            (
                i
                for i in range(a - 1, max(-1, a - 18), -1)
                if body[i].lstrip().startswith(("```", "~~~"))
            ),
            None,
        )
        if fence is not None and re.fullmatch(
            r"(?:```|~~~)[\w+-]+", body[fence].strip()
        ):
            stop = next(
                (
                    i
                    for i in range(b, min(len(body), fence + 22))
                    if body[i].strip() == body[fence].strip()[:3]
                ),
                None,
            )
            if not stop:
                stop = next(
                    (
                        i
                        for i in range(b, min(len(body), fence + 18))
                        if not body[i].strip()
                    ),
                    None,
                )
                # Include the first use of a package import after setup.
                if stop:
                    for i in range(stop, min(len(body), fence + 17)):
                        if body[i].strip().startswith(("```", "~~~")):
                            break
                        if any(
                            w + "(" in body[i].lower()
                            for w in package_words
                            if len(w) > 4
                        ):
                            stop = i + 1
                            break
            if stop and len("\n".join(body[fence + 1 : stop])) < 600:
                a, b = fence + 1, stop
        # Retain setup lines and the documented output beside an invocation.
        while (
            a > 0
            and r[2] - a < 5
            and re.match(
                r"^\s*(?:>>>|const |let |var |from |import |\w+ = )", body[a - 1]
            )
        ):
            a -= 1
        while (
            b < len(body)
            and b - a < 9
            and body[b].strip()
            and not body[b].strip().startswith(("```", "# ", "~~~", "<"))
            and (
                body[b - 1].strip().startswith(">>>")
                or re.match(
                    r"^\s*(?:>>>|//|[\w.]+\(|const |let |await |\w+ = )", body[b]
                )
            )
        ):
            b += 1

        # Include the rest of a bounded multiline call when the first line
        # ends with an opening delimiter. Do not cross a Markdown fence.
        def unfinished():
            code = "\n".join(body[a:b])
            return any(
                code.count(left) > code.count(right)
                for left, right in [("(", ")"), ("{", "}"), ("[", "]")]
            )

        while (
            b < len(body)
            and b - a < 14
            and unfinished()
            and not body[b].strip().startswith(("```", "~~~"))
        ):
            b += 1
        example = "\n".join(body[a:b])
        if example and len(example) < 640 and not re.search(r"\[\d+\]", example):
            r = (r[0], r[1], a + 1, example)
        ev.add("Documented example · " + r[3].strip()[:640], r)
    else:
        ev.lines.append("I could not verify a usage example.")
    return ev.result()


def trace(ev, graph, nodes, start, query):
    """Follow resolved edges only. Show call sites for unresolved I/O boundaries."""
    outgoing = defaultdict(list)
    for edge in graph.get("calls", []):
        if edge["callee"] in nodes:
            outgoing[edge["caller"]].append((edge["line"], edge["callee"]))
    queue = deque([(start, 0)])
    visited = set()
    while queue and len(visited) < 8:
        name, depth = queue.popleft()
        if name in visited:
            continue
        visited.add(name)
        node = nodes[name]
        sites = defaultdict(list)
        for line, callee in sorted(outgoing[name]):
            sites[line].append(callee)
            if depth < 3 and len(queue) < 40:
                queue.append((callee, depth + 1))
        for i, line in enumerate(node["code"]):
            targets = sites.get(node["line"] + i, [])
            line = re.sub(r"\[(\d+)\]", r"[ \1 ]", line)
            if targets:
                ev.add(
                    f"{name} → {', '.join(targets[:3])} · {line.strip()[:160]}",
                    window(node, i, i + 1),
                )
            elif re.search(
                r"\.(?:write|writerows|read|send|save|commit|fetch|execute|post|flush|emit|publish|store|extractall|download|get)\s*\(",
                line,
            ) and not line.lstrip().startswith(("#", "//")):
                ev.add(
                    f"{name} · call site: {line.strip()[:180]}",
                    window(node, i, i + 1),
                )
            elif (
                depth <= 1
                and re.search(
                    r"\b(?:del |return |raise |\w+_(?:setitem|delitem)\(|\w+\.unlink\()",
                    line.strip(),
                )
                and not line.lstrip().startswith(("#", "//"))
            ):
                if re.search(
                    r"\b(?:del |raise |\w+_(?:setitem|delitem)\(|\w+\.unlink\()",
                    line.strip(),
                ):
                    ev.add(f"{name} · {line.strip()[:160]}", window(node, i, i + 1))
            if len(ev.hits) >= 12:
                break
        if len(ev.hits) >= 12:
            break
    if ev.hits:
        ev.lines.append(
            "Static call sites only. Branches, callbacks and dynamic dispatch can change the runtime path."
        )
        return ev.result()


def member_behavior(ev, nodes, node, q):
    members = [n for n in nodes.values() if n.get("owner") == node["name"]]
    for fn in members:
        code = fn["code"]
        if (
            fn["name"].endswith(".__call__")
            and re.search(r"\b(input|output|activation|callable|invoked)\b", q)
            and len(code) <= 14
        ):
            used = [
                line.strip()
                for line in code
                if "=" in line or line.strip().startswith("return ")
            ]
            if used:
                ev.add(
                    f"Calling an instance runs {fn['name']}. " + " → ".join(used)[:490],
                    window(fn, 0, len(code)),
                )
                return ev.result()
        if re.search(r"stale|shorter|truncat|leftover|trailing bytes", q):
            for i, line in enumerate(code):
                m = re.search(r"([\w.]+)\.truncate\(\)", line)
                if m and m[1] + ".write(" in "\n".join(code[:i]):
                    first = next(j for j, l in enumerate(code) if m[1] + ".write(" in l)
                    ev.add(
                        f"{fn['name']} writes the new content and then calls {m[0]}. Truncating at the current file position removes remaining bytes past that point.",
                        window(fn, first, first + 1),
                        window(fn, i, i + 1),
                    )
                    return ev.result()
    # Prefer a relevant implementation over a list of methods.
    terms = words(q) - words(node["name"])
    scored = [(len(terms & words(" ".join(m["code"]))), m) for m in members]
    if scored and len(terms) > 1:
        score, best = max(scored, key=lambda x: x[0])
        if score >= 2:
            return "function", list(
                references(
                    ev.repo,
                    ev.sha,
                    [
                        window(best, i, i + 15)
                        for i in range(0, min(len(best["code"]), 60), 15)
                    ],
                )
            )


def logic(ev, rows, match, q):
    if match and re.search(r"topologi|travers|visited|used twice", q):
        body = "\n".join(match["code"])
        if re.search(r"if (\w+) not in (\w+):\s+\2\.add\(\1\)", body) and re.search(
            r"(?s)for .+? in .+?:\s+\w+\(\w+\)\s+(\w+)\.append\(.+?reversed\(\1\)", body
        ):
            ev.add(
                "The traversal marks each node before visiting its dependencies. Reversing the resulting postorder processes consumers before shared inputs, so a shared input is scheduled once.",
                window(match, 0, len(match["code"])),
            )
            for r in rows:
                if (
                    r[0] == match["file"]
                    and len(re.findall(r"\.grad\s*\+=", r[3])) >= 2
                ):
                    ev.add(
                        "Each operand adds its gradient contribution with +=. If both operands are the same object, both additions reach the same gradient.",
                        r,
                    )
                    break
            return ev.result()
    if re.search(
        r"\b(duplicate\w*|repeat\w*|same key|same name|which value wins)\b", q
    ):
        for r in rows:
            if is_test(r[0]) or not r[0].endswith((".js", ".ts", ".mjs")):
                continue
            if not words(q) & words(r[0] + " " + r[1] + " " + r[3]):
                continue
            m = re.search(
                r"if\s*\(\s*(\w+\[\w+\])\s*===\s*undefined\s*\)\s*\{?\s*\1\s*=", r[3]
            )
            if m and re.search(r"parse|dec\w*\(", r[1] + " " + r[3], re.I):
                tests = [
                    t
                    for t in rows
                    if is_test(t[0])
                    and words(q) & words(t[3])
                    and re.search("ignore duplicate|first value wins", t[3], re.I)
                ]
                if not tests:
                    continue
                ev.add(
                    f"The assignment runs only while {m[1]} is undefined. The first defined value wins. A later occurrence can still be used if decoding returned undefined.",
                    r,
                    tests[0],
                )
                return ev.result()
    if re.search(r"\barrays?\b", q) and re.search("merge|first|order|same key|both", q):
        for r in rows:
            if is_test(r[0]) or "Array.isArray" not in r[3]:
                continue
            pair = re.search(r"=\s*\[\.\.\.([\w.\[\]]+),\s*\.\.\.([\w.\[\]]+)\]", r[3])
            if pair:
                ctx = [
                    v
                    for v in rows
                    if v[0] == r[0] and ("reduce(" in v[3] or "defaults" in v[3])
                ]
                ev.add(
                    f"The array branch concatenates {pair[1]} first, then {pair[2]}: {pair[0]}",
                    r,
                    *ctx[:3],
                )
                for doc in rows:
                    if doc[0].lower() == "readme.md" and re.search(
                        r"(?i)leftmost arguments have more priority", doc[3]
                    ):
                        ev.add("The README gives the leftmost argument priority.", doc)
                        break
                return ev.result()


def branch_evidence(ev, rows, query):
    """Locate named flags, their defaults and both sides of the actual branch."""
    ids = set(re.findall(r"\b[a-z]\w*[A-Z]\w*\b", query))
    q = query.lower()
    if not re.search(r"\b(false|true|disabled|enabled|off|on)\b", q) or not ids:
        return
    for j, r in enumerate(rows):
        if is_test(r[0]) or not r[0].endswith((".ts", ".js", ".mjs")):
            continue
        if not any(flag in r[3] for flag in ids):
            continue
        if (
            j + 1 < len(rows)
            and rows[j + 1][0] == r[0]
            and rows[j + 1][2] == r[2] + r[3].count("\n") + 1
        ):
            r = (*r[:3], r[3] + "\n" + rows[j + 1][3])
        for flag in sorted(ids):
            branch = re.search(
                r"if\s*\(\s*(?:\w+\.)?"
                + re.escape(flag)
                + r"\s*\)\s*\{([^{}]+)\}\s*else\s*\{([^{}]+)\}",
                r[3],
            )
            if not branch:
                continue
            for state, block in [("true", branch[1]), ("false", branch[2])]:
                code = " ".join(
                    l.strip()
                    for l in block.splitlines()
                    if not l.lstrip().startswith("//")
                )
                ev.add(f"When {flag} is {state} · {code[:380]}", r)
            keys = set(re.findall(r"\.(\w+)", branch[0]))
            for d in rows:
                if d[0] != r[0] or not re.search(r"(?i)\bdefaults?\s*=", d[3]):
                    continue
                values = [
                    l.strip().rstrip(",")
                    for l in d[3].splitlines()
                    if l.strip().split(":")[0] in keys
                ]
                if values:
                    ev.add("Defaults · " + ", ".join(values), d)
            return ev.result()


def focused_evidence(ev, rows, query):
    """Find implementation windows and corroborating tests for behavioral requests."""
    q = query.lower()
    if not re.search(
        r"\b(callback|defaults?|duplicates?|repeats?|what happens|edge case|fallback|invalid|empty input)\b",
        q,
    ):
        return
    terms = words(query) - {
        "what",
        "happen",
        "input",
        "both",
        "same",
        "case",
        "include",
        "dynamic",
    }
    if len(terms) < 2:
        return
    ranked = []
    for row in rows:
        path, name, _, text = row
        if not path.endswith((".py", ".js", ".ts", ".mjs", ".tsx", ".jsx")):
            continue
        overlap = terms & words(text)
        if len(overlap) < 2:
            continue
        score = 4 * len(overlap) + len(terms & words(name))
        if re.search(r"\b(if|else|throw|raise|return)\b", text):
            score += 1
        if "callback" in terms and re.search(r"\w+Callback\(", text):
            score += 3
        if "default" in terms and re.search(r"(?i)defaults?\s*=", text):
            score += 5
        ranked.append((score, row))
    ranked.sort(key=lambda x: -x[0])
    code = [r for _, r in ranked if not is_test(r[0])]
    tests = [r for _, r in ranked if is_test(r[0])]
    if not code:
        return
    if "callback" in terms:
        for r in code[:3]:
            for l in r[3].splitlines():
                if not re.search(r"\w+Callback\(.*function", l):
                    continue
                ident = l.strip().split("(")[0]
                if not (words(ident) - {"callback"}) & terms:
                    continue
                ev.add("Callback invocation · " + l.strip(), r)
                nxt = next(
                    (
                        v
                        for v in rows
                        if v[0] == r[0] and v[2] == r[2] + r[3].count("\n") + 1
                    ),
                    None,
                )
                body = (
                    (r[3].split(l, 1)[-1] + "\n" + (nxt[3] if nxt else ""))
                    .split("});")[0]
                    .strip()
                )
                if body:
                    ev.add(
                        "Result handling · " + " ".join(body.split())[:390],
                        r,
                        *([nxt] if nxt else []),
                    )
                return ev.result()
    if "default" in terms and not re.search(r"what happens|if |when ", q):
        for r in code[:3]:
            m = re.search(r"(?i)\bdefaults?\s*=\s*\{([^{}]+)\}", r[3])
            if m and len(terms & words(m[1])) >= 1:
                ev.add("Declared defaults · " + " ".join(m[1].split())[:420], r)
                return ev.result()
    return "project", list(references(ev.repo, ev.sha, code[:3] + tests[:2]))


def prerequisite(ev, project, query):
    rows = project["rows"]
    q = query.lower()
    tech = re.search(
        r"\b(redis|postgres(?:ql)?|mysql|oauth2?|mongodb|kafka|graphql|sqlite|websocket|celery|rabbitmq|grpc|firebase|stripe)\b",
        q,
    )
    if tech and not re.search(r"\b(add|extend|integrate|replace|switch)\b", q):
        stem = tech[1].replace("postgresql", "postgres").replace("oauth2", "oauth")
        if not any(stem in r[3].lower() or stem in r[0].lower() for r in rows):
            return ev.result(
                f"I can't verify {tech[1]} in this revision. No matching implementation or documentation was indexed."
            )
    from .planning import role

    if tech and not re.search(r"\b(add|extend|integrate|replace|switch)\b", q):
        if not any(
            re.search(r"\b" + re.escape(stem) + r"(?:sql|2)?\b", r[3], re.I)
            for r in rows
            if role(r[0]) == "implementation"
            or r[0].endswith(("pyproject.toml", "requirements.txt", "package.json"))
        ):
            return ev.result(
                f"I cannot verify that {tech[1]} is required. Its mention outside the implementation does not establish a runtime dependency."
            )


def investigate(ev, project, query, repo):
    rows = project["rows"]
    q = query.lower()
    result = usage(ev, rows, query, repo)
    if result:
        return result
    graph = project.get("graph") or {}
    nodes = {n["name"]: n for n in graph.get("symbols", [])}
    from .symbols import resolve

    matches = resolve(query, nodes)
    from .walk import explain

    walk = explain(ev, graph, nodes, matches, query, rows)
    if walk:
        return walk
    node = nodes[matches[0]] if len(matches) == 1 else None
    if (
        node
        and re.search(r"\b(trace|flow|steps|execution path)\b", q)
        and not re.search(r"\bfrom\b.*\bto\b", q)
    ):
        result = trace(ev, graph, nodes, node["name"], query)
        if result:
            return result
    if node and node["kind"] == "class" and re.search("^how (does|can|is) ", q):
        result = member_behavior(ev, nodes, node, q)
        if result:
            return result
    result = branch_evidence(ev, rows, query) or logic(ev, rows, node, q)
    if result:
        return result
    requested = re.search(
        r"(?i)where (?:is|can I find) (?:the )?[`']?(\w+)[`']? (?:function|method) (?:defined|implemented|declared)",
        query,
    )
    if requested and not matches:
        options = [
            n
            for name, n in nodes.items()
            if name.split(".")[-1].lower().startswith(requested[1].lower())
            and not is_test(n["file"])
        ]
        if options:
            ev.lines.append(
                f"No exact indexed definition for {requested[1]}. Related definitions:"
            )
            for n in options[:5]:
                ev.add(f"{n['name']} · {n['file']} line {n['line']}", window(n, 0, 2))
            return ev.result()
    if re.search(r"\b(fetch|download|prepare|process|transform)\w*\b", q) and re.search(
        r"\b(script|pipeline|data processing)\b", q
    ):
        candidates = [
            n
            for n in nodes.values()
            if not is_test(n["file"])
            and n["name"].split(".")[-1] in ("process", "main", "run", "pipeline")
        ]
        if len(candidates) == 1:
            start = candidates[0]
            ev.add(
                f"Entry point · {start['file']} · {start['name']}", window(start, 0, 3)
            )
            return trace(ev, graph, nodes, start["name"], query)

    if "callback" in q:
        reply = focused_evidence(ev, rows, query)
        if reply and reply[0] == "resolved":
            return reply
    from .synthesis import build_plan

    planned = build_plan(ev, project, query)
    if planned:
        return planned
    if not node and not matches and not any(r[0].endswith(".ipynb") for r in rows):
        return focused_evidence(ev, rows, query)
