"""Bounded, lexical value and callback observations. No execution of target code."""

import ast
from dataclasses import dataclass, field
import re
import textwrap


@dataclass
class Flow:
    params: list = field(default_factory=list)
    named: set = field(default_factory=set)
    keywords: dict = field(default_factory=dict)
    calls: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    header_end: int = 1

    def note(self, line, end, label):
        if len(self.notes) < 80 and len(label) < 320 and end - line < 16:
            self.notes.append((line, end, label))


def short(s):
    return " ".join(s.split())[:125]


def pyflow(source):
    root = ast.parse(source)
    flow = Flow()
    functions = (ast.FunctionDef, ast.AsyncFunctionDef)
    if not root.body or not isinstance(root.body[0], functions):
        return flow
    fn = root.body[0]
    flow.header_end = min(fn.body[0].lineno, 12)
    flow.params = [a.arg for a in fn.args.posonlyargs + fn.args.args]
    flow.named = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
    if flow.params and flow.params[0] in ("self", "cls"):
        flow.named.discard(flow.params.pop(0))
    parent = {c: p for p in ast.walk(fn) for c in ast.iter_child_nodes(p)}
    local = {n.name for n in fn.body if isinstance(n, functions)}
    for n in ast.walk(fn):
        if isinstance(n, (ast.For, ast.AsyncFor)) and parent.get(n) is fn:
            flow.note(
                n.lineno,
                n.iter.end_lineno,
                f"for each {ast.unparse(n.target)} in {short(ast.unparse(n.iter))}",
            )
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            # Keep input preparation and indexed lookups that feed later calls.
            if parent.get(n) is fn and isinstance(
                n.value, (ast.IfExp, ast.BoolOp, ast.Subscript)
            ):
                flow.note(n.lineno, n.end_lineno, short(ast.unparse(n)))
        if not isinstance(n, (ast.Call, ast.Return)):
            continue
        p = parent.get(n)
        scope = p
        while scope and not isinstance(scope, functions + (ast.Lambda, ast.ClassDef)):
            scope = parent.get(scope)
        if not scope:
            continue
        nested = scope != fn
        if isinstance(n, ast.Return):
            if nested or isinstance(n.value, ast.Name) and n.value.id in local:
                flow.note(
                    n.lineno,
                    n.end_lineno,
                    f"{getattr(scope,'name','callback')} · {short(ast.unparse(n))}",
                )
            continue
        if n.end_lineno - n.lineno > 14:
            continue
        callee = ast.unparse(n.func)
        argnames = [ast.unparse(a) for a in n.args]
        if isinstance(p, ast.Await):
            p = parent.get(p)
        usage = ""
        if isinstance(p, ast.Return):
            usage = "returned by caller"
        elif isinstance(p, ast.Assign):
            usage = "assigned to " + short(ast.unparse(p.targets[0]))
        elif isinstance(p, ast.Call):
            usage = "passed to " + short(ast.unparse(p.func))
        elif isinstance(p, ast.For) and p.iter == n:
            usage = "iterated as " + short(ast.unparse(p.target))
        if not nested and not any(isinstance(a, ast.Starred) for a in n.args):
            flow.calls.append((n.lineno, n.end_lineno, callee, argnames, usage))
            if n.keywords and all(k.arg for k in n.keywords):
                flow.keywords[n.lineno, callee] = [
                    (k.arg, ast.unparse(k.value)) for k in n.keywords
                ]
        cb = [
            s
            for s in argnames
            if s in local
            or s in flow.params
            and re.search(
                r"callback|hook|handler|listen|subscribe|register|\.on$", callee, re.I
            )
        ]
        if cb:
            flow.note(
                n.lineno,
                n.end_lineno,
                f"{callee} receives {', '.join(cb)} · {short(ast.unparse(n))}",
            )
        if (
            nested
            or isinstance(n.func, ast.Call)
            or callee in flow.params
            or callee in local
            or re.search(
                r"\.(append|extend|emit|send|publish|connect|subscribe|on)$", callee
            )
            or re.search(r"callback|handler|receiver|listener", callee, re.I)
        ):
            stmt = p if isinstance(p, ast.Assign) else n
            flow.note(
                n.lineno,
                n.end_lineno,
                f"in {getattr(scope,'name','lambda')} · {short(ast.unparse(stmt))}",
            )
    return flow


def jsflow(source, node):
    from .ecma import parser, field as child, text, FUNCTIONS

    flow = Flow()
    ext = node["file"].rsplit(".", 1)[-1]
    if node.get("owner"):
        source = "class Scope {" + source + "\n}"
    root = (
        parser("tsx" if ext == "tsx" else "ts" if ext in {"ts", "cts", "mts"} else "js")
        .parse(source.encode())
        .root_node
    )
    if root.has_error:
        return flow
    stack = [(root, None)]
    outer = None
    callbacks = {}
    while stack:
        n, scope = stack.pop()
        if n.type in FUNCTIONS:
            if outer is None:
                outer = n
                params = child(n, "parameters")
                args = params.named_children if params else [child(n, "parameter")]
                for a in args:
                    if a is None or a.type == "comment":
                        continue
                    m = re.match(r"^([\w$]+)\s*(?:[?:=]|$)", text(a))
                    if not m:
                        break
                    flow.params.append(m[1])
                flow.header_end = child(n, "body").start_point.row + 1
            else:
                p = n.parent
                if p.type == "arguments":
                    callbacks[n.id] = short(text(child(p.parent, "function")))
                    label = "callback passed to " + callbacks[n.id]
                    if p.named_children and p.named_children[0].type == "string":
                        label += " for " + text(p.named_children[0])
                elif p.type == "return_statement":
                    label = "returns a closure"
                else:
                    label = "local function"
                flow.note(
                    n.start_point.row + 1,
                    n.start_point.row + 1,
                    label + " · " + short(text(n).split("{", 1)[0]),
                )
            scope = n
        stack.extend((c, scope) for c in reversed(n.named_children))
        if not scope:
            continue
        a, b = n.start_point.row + 1, n.end_point.row + 1
        nested = scope != outer
        if n.type == "call_expression":
            callee = text(child(n, "function"))
            args = child(n, "arguments")
            if not args:
                continue
            values = [text(t) for t in args.named_children if t.type != "comment"]
            p = n.parent
            if p.type == "await_expression":
                p = p.parent
            use = ""
            if p.type == "return_statement":
                use = "returned by caller"
            elif p.type == "variable_declarator":
                use = "assigned to " + text(child(p, "name"))
            elif p.type == "assignment_expression":
                use = "assigned to " + text(child(p, "left"))
            elif p.type == "arguments":
                use = "passed to " + text(child(p.parent, "function"))
            if not nested and not any(x.startswith("...") for x in values):
                flow.calls.append((a, b, callee, values, use))
            if (
                nested
                or callee in flow.params
                or re.search(
                    r"\.(on|once|emit|push|then|catch|addEventListener)$", callee
                )
            ):
                owner = text(child(scope, "name")) or (
                    text(child(scope.parent, "name"))
                    if scope.parent.type == "variable_declarator"
                    else ""
                )
                label = owner or ("callback" if nested else "function")
                if scope.id in callbacks:
                    label += " for " + callbacks[scope.id]
                if b - a < 5 and not (
                    nested
                    and p.type
                    in (
                        "assignment_expression",
                        "variable_declarator",
                        "return_statement",
                    )
                    and b - a < 3
                ):
                    flow.note(
                        a,
                        b,
                        f"in {label} · {short(text(n))}" + (f" · {use}" if use else ""),
                    )
        elif (
            nested
            and n.type
            in ("return_statement", "assignment_expression", "variable_declarator")
            and b - a < 3
        ):
            if n.type == "variable_declarator" and not child(n, "value"):
                continue
            name = text(child(scope, "name")) or (
                text(child(scope.parent, "name"))
                if scope.parent.type == "variable_declarator"
                else ""
            )
            if scope.id in callbacks:
                name = (name or "callback") + " for " + callbacks[scope.id]
            flow.note(a, b, "in " + (name or "callback") + " · " + short(text(n)))
    return flow


def inspect_flow(node):
    source = textwrap.dedent("\n".join(node["code"]))
    if len(source) > 32000 or node.get("end", 0) - node["line"] >= len(node["code"]):
        return Flow()
    try:
        return pyflow(source) if node["file"].endswith(".py") else jsflow(source, node)
    except (RecursionError, SyntaxError, ValueError, TypeError, AttributeError):
        return Flow()


def binding(caller, callee, line, target):
    matches = [
        c
        for c in caller.calls
        if c[0] == line and c[2].split(".")[-1] == target.split(".")[-1]
    ]
    if len(matches) != 1:
        return "", line
    a, b, name, args, usage = matches[0]
    if b - a > 8:
        return "", line
    parts = [
        f"{name} ← {short(value)}"
        for name, value in zip(callee.params, args)
        if len(value) < 100
    ]
    for key, value in caller.keywords.get((line, name), []):
        if (
            key in callee.named
            and key not in callee.params[: len(args)]
            and len(value) < 100
        ):
            parts.append(f"{key} ← {short(value)}")
    if usage:
        parts.append(usage)
    return " · ".join(parts), b
