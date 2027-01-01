"""Resolve plan steps from code and documentation before falling back to generation."""

import re
from .chat import words, references
from .planning import plan_query, retrieve_plan, role
from .execution import analyze, detail_windows


def locations(ev, plan, nodes):
    selected = [nodes[k] for k in plan.symbols]
    if "locate" in plan.tasks and len(selected) > 1:
        if not all(
            n["name"].split(".")[-1] == selected[0]["name"].split(".")[-1]
            for n in selected
        ):
            return
        for n in sorted(selected, key=lambda x: ("/_" in x["file"], x["file"])):
            ev.add(
                f"{n['name']} is defined in {n['file']} at line {n['line']}.",
                (n["file"], n["name"], n["line"], "\n".join(n["code"][:3])),
            )
        return ev.result()
    if "compare" not in plan.tasks or len(selected) < 2:
        return
    if len({n["name"].split(".")[-1] for n in selected}) != len(selected):
        return
    for n in selected[:4]:
        name = n["name"]
        summary = next(
            (
                s.strip().strip('"').strip("'")
                for s in n["code"][:7]
                if '"""' in s and s.count('"""') >= 2
            ),
            "",
        )
        ev.add(
            f"{name} · " + (summary or n["code"][0].strip()),
            (n["file"], name, n["line"], "\n".join(n["code"][:7])),
        )
        methods = [m for m in nodes.values() if m.get("owner") == name]

        def weight(m):
            return len((plan.terms - words(name)) & words(" ".join(m["code"]))) + int(
                '"""' in " ".join(m["code"][:4])
            )

        if methods:
            method = max(methods, key=weight)
            doc = next(
                (
                    s.strip().strip('"')
                    for s in method["code"][:5]
                    if s.count('"""') >= 2
                ),
                "",
            )
            if doc and weight(method) > 1:
                ev.add(
                    f"{method['name']} · {doc}",
                    (
                        method["file"],
                        method["name"],
                        method["line"],
                        "\n".join(method["code"][:5]),
                    ),
                )
    return ev.result()


def order_claim(ev, plan, rows):
    if "order" not in plan.tasks:
        return
    for path, name, first, body in rows:
        if role(path) != "implementation":
            continue
        for i, line in enumerate(body.splitlines()):
            if not re.search(r"\b(?:before|after|first|last)\b", line, re.I):
                continue
            if (
                not line.lstrip().startswith(("*", "#", "//", '"""'))
                and role(path) != "documentation"
            ):
                continue
            if len(words(line) & plan.terms) < 1:
                continue
            if (
                not any(a.lower() in body.lower() for a in plan.anchors)
                and len(words(line) & plan.terms) < 2
                and not ("wildcard" in plan.terms and "'*'" in line)
            ):
                continue
            if not re.search(
                r"\b(?:call\w*|invok\w*|run\w*|execut\w*|process\w*|dispatch\w*|handl\w*)\b",
                line,
                re.I,
            ):
                continue
            ev.add(
                "Documented order · " + line.strip().lstrip("/*# ").strip(),
                (path, name, first + i, line),
            )
            for v in rows:
                if v[0] == path and v[2] > first + i and v[2] - first <= 21:
                    calls = [
                        s.strip()
                        for s in v[3].splitlines()
                        if re.search(r"\b\w+\([^)]*\);$", s.strip())
                        and not s.strip().startswith(("//", "*"))
                    ]
                    if calls:
                        ev.add(
                            "Implementation in source order · " + " → ".join(calls[:5]),
                            v,
                        )
                    break
            return True


def resolve_plan(ev, plan, project):
    nodes = {n["name"]: n for n in project.get("graph", {}).get("symbols", [])}
    if not plan.tasks:
        return
    direct = locations(ev, plan, nodes)
    if direct:
        return direct
    if "locate" in plan.tasks or "example" in plan.tasks:
        return
    if not set(plan.tasks) & {"branches", "errors", "return", "order", "trace"}:
        return
    if re.search(
        r"(?i)\b(callers|callees|impact|endpoint|routes?|render|tests? for|trace from)\b",
        plan.question,
    ):
        return
    if any(r[0].endswith(".ipynb") for r in project["rows"]) and not plan.symbols:
        return
    selected, groups = retrieve_plan(plan, project)
    if not selected or not groups["implementation"]:
        return
    facts = analyze(plan, project["rows"], selected)
    from .decisions import branch_answer

    direct = branch_answer(ev, plan.question, facts)
    if direct:
        return direct
    snippets = detail_windows(facts, selected)
    if order_claim(ev, plan, selected):
        return ev.result()
    if len(plan.anchors) >= 2 and "order" in plan.tasks:
        # Establish lexical ordering only. A guarded or asynchronous call can be skipped.
        pairs = []
        for anchor in plan.anchors:
            matched = [
                (f, r)
                for _, f, r in facts
                if f.kind == "call"
                and re.search(r"\b" + re.escape(anchor) + r"\s*\(", f.text)
            ]
            if len(matched) == 1:
                pairs.append(matched[0])
        if (
            len(pairs) >= 2
            and len({r[0] for _, r in pairs}) == 1
            and max(f.line for f, _ in pairs) - min(f.line for f, _ in pairs) < 35
        ):
            for f, r in sorted(pairs, key=lambda p: p[0].line):
                ev.add(f"Line {f.line} · {f.text}", r)
                for _, guard, ref in facts:
                    if (
                        guard.kind in ("raise", "return")
                        and guard.condition
                        and ref[0] == r[0]
                        and f.line < guard.line <= f.line + 13
                    ):
                        ev.add(f"If {guard.condition} · {guard.text}", ref)
            ev.lines.append(
                "This is source order. Intervening guards can skip later calls."
            )
            return ev.result()
    return ("planned", list(references(ev.repo, ev.sha, snippets)), plan)


def build_plan(ev, project, query):
    plan = plan_query(query, project.get("graph", {}))
    return resolve_plan(ev, plan, project)
