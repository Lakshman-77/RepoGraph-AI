"""Bounded Python evidence for a named entry point and its direct dependencies."""

import ast
import re
import textwrap

from .planning import role
from .walk import complete_nodes, span, visible


def target(question, nodes):
    match = re.search(
        r"(?i)\b(?:trace(?: how)?|how (?:does|do)|what does|what happens (?:if|when)|which \w+ does) "
        r"(?:the )?(?:(module[- ]level|top[- ]level) )?`?([a-z_]\w*(?:\.\w+)*)",
        question,
    )
    if not match or match[2].lower() in {"from", "a", "an", "this", "it"}:
        return
    found = [
        key
        for key, node in nodes.items()
        if (key == match[2] or key.endswith("." + match[2]))
        and (not match[1] or not node.get("owner"))
    ]
    if not found and not match[1]:
        found = [k for k in nodes if k.endswith("." + match[2] + ".__call__")]
    if len(found) > 1:
        # Only prefer a namesake when the question distinguishes it.
        terms = set(re.findall(r"[a-z]{4,}", question.lower())) - {
            "what",
            "when",
            "does",
            "trace",
            "from",
            "without",
            "class",
            "return",
            "called",
            match[2].lower(),
        }
        # A named free function and a method often share a leaf. Prefer a
        # unique module function only when the question provides evidence.
        ranks = []
        for key in found:
            text = " ".join(nodes[key]["code"]).lower()
            tokens = set(re.findall(r"[a-z]{4,}", text))
            signature = nodes[key]["code"][0] if nodes[key]["code"] else ""
            bonus = int(
                not nodes[key].get("owner")
                and "self" not in signature
                and "method" not in question.lower()
            )
            ranks.append((2 * len(terms & tokens) + bonus, key))
        ranks.sort(reverse=True)
        if ranks[0][0] >= 3 and ranks[0][0] > ranks[1][0]:
            return ranks[0][1]
    if len(found) == 1:
        return found[0]


def body(node):
    if node.get("end", 0) >= node["line"] + len(node["code"]):
        return
    source = textwrap.dedent("\n".join(node["code"]))
    if len(source) > 32000:
        return
    try:
        fn = ast.parse(source).body[0]
    except (IndexError, SyntaxError, RecursionError, ValueError):
        return
    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return fn


def defaults(ev, node, fn, query):
    args = fn.args
    params = args.posonlyargs + args.args
    pairs = list(zip(params[len(params) - len(args.defaults) :], args.defaults))
    pairs.extend(zip(args.kwonlyargs, args.kw_defaults))
    options = [(p.arg, v, 1) for p, v in pairs if v is not None]
    # Only an unconditional top-level read of **kwargs establishes this fallback.
    if args.kwarg:
        for stmt in fn.body:
            if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
                continue
            call = stmt.value
            if not (
                isinstance(call, ast.Call)
                and isinstance(call.func, ast.Attribute)
                and call.func.attr in {"pop", "get"}
                and len(call.args) == 2
                and isinstance(call.func.value, ast.Name)
                and call.func.value.id == args.kwarg.arg
                and isinstance(call.args[0], ast.Constant)
                and isinstance(call.args[0].value, str)
            ):
                continue
            options.append((call.args[0].value, call.args[1], stmt.lineno))
    for name, val, line in options:
        if not name or not re.search(r"\b" + re.escape(name) + r"\b", query, re.I):
            continue
        offset = node["line"] - 1
        value = ast.get_source_segment(textwrap.dedent("\n".join(node["code"])), val)
        if value and len(value) <= 120:
            ev.add(
                visible(f"In {node['name']}, {name} initially defaults to {value}."),
                span(node, offset + line, offset + val.end_lineno),
            )
            for stmt in fn.body:
                if not isinstance(stmt, ast.If) or not any(
                    isinstance(x, ast.Name) and x.id == name
                    for x in ast.walk(stmt.test)
                ):
                    continue
                # Keep the actual guard. The initial value can be replaced before use.
                for assign in stmt.body:
                    if isinstance(assign, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == name for t in assign.targets
                    ):
                        ev.add(
                            visible(
                                f"If {ast.unparse(stmt.test)}, it sets {name} to {ast.unparse(assign.value)}."
                            ),
                            span(
                                node, offset + stmt.lineno, offset + assign.end_lineno
                            ),
                        )
                        break
            for stmt in fn.body:
                if (
                    isinstance(stmt, ast.Assign)
                    and any(
                        isinstance(t, ast.Name) and t.id == name for t in stmt.targets
                    )
                    and isinstance(stmt.value, (ast.BoolOp, ast.IfExp))
                ):
                    ev.add(
                        visible(
                            f"The assignment to {name} uses {ast.unparse(stmt.value)}."
                        ),
                        span(node, offset + stmt.lineno, offset + stmt.end_lineno),
                    )
                    break
    if ev.hits:
        return ev.result()


def focused(ev, graph, rows, question):
    q = question.lower()
    trace = q.startswith("trace ") and not re.search(
        r"\b(?:via|through)\b|^trace from\b", q
    )
    default = re.search(
        r"\b(defaults?|omitted|missing|not (?:provided|given|supplied|specified|set))\b",
        q,
    )
    condition = re.search(
        r"\b(skip|skips|unmatched|directly|equals|if|when|unless|without)\b", q
    )
    behavior = re.search(r"^what does [\w.]+ (?:do|return)\b", q)
    if not (trace or default or condition or behavior) or re.search(
        r"\b(compare|versus|callers|impact|tests?)\b", q
    ):
        return
    nodes = {
        n["name"]: n
        for n in graph.get("symbols", [])
        if n["file"].endswith(".py")
        and n["kind"] != "class"
        and role(n["file"]) == "implementation"
    }
    root = target(question, nodes)
    if not root:
        return
    nodes = complete_nodes(nodes, [root], rows)
    fn = body(nodes[root])
    if not fn:
        return
    if default and not trace:
        result = defaults(ev, nodes[root], fn, question)
        if result:
            return result
    edges = {}
    for edge in graph.get("calls", []):
        if edge["callee"] in nodes:
            edges.setdefault(edge["caller"], []).append((edge["line"], edge["callee"]))
    queue = [(root, None, None)]
    seen = {root}
    # A second explicitly requested method is a separate observation, not an inferred edge.
    if trace:
        for token in re.findall(r"\band (?:how )?([A-Za-z_]\w*\.\w+)", question):
            more = [k for k in nodes if k.endswith("." + token)]
            if len(more) == 1 and more[0] not in seen:
                seen.add(more[0])
                queue.append((more[0], None, None))
    callbacks = set()
    terms = set(re.findall(r"[a-z]{4,}", q))
    budget = 2050
    while queue and len(ev.hits) < 10:
        key, parent, line = queue.pop(0)
        nodes = complete_nodes(nodes, [key], rows)
        node = nodes[key]
        fn = body(node)
        if not fn:
            continue
        statements = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
        if not statements:
            continue
        first = node["line"] + statements[0].lineno - 1
        last = node["line"] + fn.end_lineno - 1
        row = span(node, first, last)
        doc = ast.get_docstring(fn)
        intro = ""
        if (
            doc
            and not doc.startswith((":", ".."))
            and doc.splitlines()[0].rstrip().endswith((".", "!", "?"))
            and len(doc.splitlines()[0]) <= 165
        ):
            intro = doc.splitlines()[0].strip()
            if intro and not intro.endswith((".", "?", "!")):
                intro += "."
            if intro:
                first = node["line"]
                row = span(node, first, last)
        code = concise(outline(fn), question)
        if not code:
            continue
        if intro:
            code = f"Documented purpose: {intro}\n" + code
        if len(code) > budget:
            if key == root:
                return
            continue
        budget -= len(code)
        title = key if not parent else f"{parent} → {key} at line {line}"
        if (parent, key, line) in callbacks:
            title = f"{parent} passes {key} as an argument at line {line}"
        refs = [span(nodes[parent], line, line)] if parent else []
        ev.add(visible(f"{title} · {node['file']} L{first}–{last}\n{code}"), *refs, row)
        if not trace:
            break

        def relevance(pair):
            words = re.findall(r"[a-z]{4,}", pair[1].lower().split(".")[-1])
            return (-sum(w[:4] == t[:4] for w in words for t in terms), pair[0])

        for at, child in handlers(fn, node, nodes):
            if child not in seen and len(seen) < 16:
                queue.append((child, key, at))
                callbacks.add((key, child, at))
                seen.add(child)
        for at, child in sorted(edges.get(key, []), key=relevance):
            if first <= at <= last and child not in seen and len(seen) < 16:
                queue.append((child, key, at))
                seen.add(child)
    if ev.hits:
        ev.lines.append(
            "Selected static source. Branches and callbacks may change execution order."
        )
        return ev.result()


def outline(fn):
    """Describe source in order, keeping nested guards, wrappers and exits together."""
    lines = []

    def value(x):
        return ast.unparse(x) if x is not None else "None"

    def emit(items, depth, subject):
        prefix = "  " * depth
        for stmt in items:

            def say(sentence):
                lines.append(prefix + sentence)

            if isinstance(stmt, ast.If):
                guard = value(stmt.test)
                if len(stmt.body) == 1 and isinstance(stmt.body[0], ast.Return):
                    say(f"If {guard}, {subject} returns {value(stmt.body[0].value)}.")
                elif (
                    len(stmt.body) == 1
                    and isinstance(stmt.body[0], ast.Raise)
                    and stmt.body[0].exc
                ):
                    say(f"If {guard}, {subject} raises {value(stmt.body[0].exc)}.")
                elif (
                    len(stmt.body) == 1
                    and isinstance(stmt.body[0], ast.Assign)
                    and len(stmt.body[0].targets) == 1
                ):
                    action = stmt.body[0]
                    say(
                        f"If {guard}, {subject} sets {value(action.targets[0])} to {value(action.value)}."
                    )
                else:
                    say(f"If {guard}, the following branch applies.")
                    emit(stmt.body, depth + 1, subject)
                if stmt.orelse:
                    say("Otherwise it takes this branch.")
                    emit(stmt.orelse, depth + 1, subject)
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                say(
                    f"{subject} defines {stmt.name} inside it. When called, {stmt.name} works as follows."
                )
                emit(
                    stmt.body[1:] if ast.get_docstring(stmt) is not None else stmt.body,
                    depth + 1,
                    stmt.name,
                )
            elif isinstance(stmt, ast.ClassDef):
                say(f"{subject} defines the local class {stmt.name}.")
            elif isinstance(stmt, (ast.For, ast.While)) and not stmt.orelse:
                if isinstance(stmt, ast.For):
                    say(
                        f"{subject} processes each {value(stmt.target)} in {value(stmt.iter)}."
                    )
                else:
                    say(f"{subject} repeats these steps while {value(stmt.test)}.")
                emit(stmt.body, depth + 1, subject)
            elif isinstance(stmt, ast.Try):
                say(f"{subject} attempts the following.")
                emit(stmt.body, depth + 1, subject)
                for h in stmt.handlers:
                    label = value(h.type) if h.type else "any exception"
                    say(
                        f"It catches {label}"
                        + (f" as {h.name}" if h.name else "")
                        + "."
                    )
                    emit(h.body, depth + 1, subject)
                if stmt.orelse:
                    say("If the try block completes normally, it continues here.")
                    emit(stmt.orelse, depth + 1, subject)
                if stmt.finalbody:
                    say("The following cleanup runs on exit.")
                    emit(stmt.finalbody, depth + 1, subject)
            elif isinstance(stmt, ast.Return):
                x = stmt.value
                if isinstance(x, ast.Call):
                    say(f"{subject} calls {value(x)} and returns its result.")
                else:
                    say(f"{subject} returns {value(x)}.")
            elif isinstance(stmt, ast.Raise):
                if stmt.exc:
                    say(f"{subject} raises {value(stmt.exc)}.")
                else:
                    say(f"{subject} re-raises the current exception.")
            elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                name = value(stmt.targets[0])
                if isinstance(stmt.value, ast.Call):
                    say(
                        f"{subject} stores the result of {value(stmt.value)} in {name}."
                    )
                else:
                    say(f"{subject} sets {name} to {value(stmt.value)}.")
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
                say(f"{subject} calls {value(stmt.value)}.")
            elif isinstance(stmt, ast.Assert):
                detail = f" with {value(stmt.msg)}" if stmt.msg else ""
                say(
                    f"With assertions enabled, {subject} raises AssertionError{detail} if {value(stmt.test)} is false."
                )
            elif isinstance(stmt, ast.Pass):
                say("This branch takes no action.")
            elif isinstance(stmt, (ast.Nonlocal, ast.Global)):
                continue
            elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Yield):
                say(f"{subject} yields {value(stmt.value.value)}.")
            else:
                say(textwrap.indent(value(stmt), prefix).lstrip())

    try:
        emit(fn.body[1:] if ast.get_docstring(fn) is not None else fn.body, 0, fn.name)
    except (RecursionError, ValueError):
        return ""
    return "\n".join(lines)


def handlers(fn, node, nodes):
    """Method references passed to calls, never assumed to execute immediately."""
    owner = node.get("owner")
    if not owner or not fn.args.args or fn.args.args[0].arg != "self":
        return
    for stmt in fn.body:
        if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
            continue
        for arg in stmt.value.args:
            if (
                isinstance(arg, ast.Attribute)
                and isinstance(arg.value, ast.Name)
                and arg.value.id == "self"
            ):
                key = owner + "." + arg.attr
                if key in nodes and nodes[key]["file"] == node["file"]:
                    yield node["line"] + arg.lineno - 1, key


def concise(text, question):
    """Keep condition blocks intact. Select whole steps, never orphan an outcome."""
    blocks = []
    for line in text.splitlines():
        if blocks and (
            line.startswith(
                (
                    " ",
                    "Otherwise",
                    "It catches",
                    "If the try block",
                    "The following cleanup",
                )
            )
        ):
            blocks[-1] += "\n" + line
        elif (
            blocks
            and ".setdefault(" in line
            and ".setdefault(" in blocks[-1]
            and line.split(".setdefault(")[0] == blocks[-1].split(".setdefault(")[0]
        ):
            blocks[-1] += "\n" + line
        else:
            blocks.append(line)
    for i, block in enumerate(blocks):
        if block.count(".setdefault(") >= 3 and all(
            ".setdefault(" in x for x in block.splitlines()
        ):
            keys = re.findall(r"\.setdefault\(['\"]([\w.-]+)['\"]", block)
            if len(keys) >= 3 and not any(k.lower() in question.lower() for k in keys):
                blocks[i] = (
                    f"It sets defaults for {len(keys)} keys, including {', '.join(keys[:3])}."
                )
    if len("\n".join(blocks)) <= 950 and len(blocks) <= 9:
        return "\n".join(blocks)
    terms = set(re.findall(r"[a-z]{4,}", question.lower())) - {
        "does",
        "when",
        "what",
        "trace",
        "that",
        "from",
    }

    def priority(i):
        b = blocks[i].lower()
        return (sum(t in b for t in terms), "returns " in b or "raises " in b, i == 0)

    keep = set()
    size = 0
    for i in sorted(range(len(blocks)), key=priority, reverse=True):
        if len(keep) < 7 and size + len(blocks[i]) <= 1050:
            keep.add(i)
            size += len(blocks[i])
    if not keep:
        return text
    return "Selected steps in source order\n" + "\n".join(
        blocks[i] for i in sorted(keep)
    )
