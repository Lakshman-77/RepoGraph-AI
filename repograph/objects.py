"""Resolve Python call targets without importing the indexed project."""

import ast
from collections import Counter
from .index import bindings
from .framework import python_routes

DEF = (ast.FunctionDef, ast.AsyncFunctionDef)


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        if base:
            return base + "." + node.attr
    return ""


def retry_loop(node):
    """Recognize a final loop that returns on success and rethrows the saved exception."""
    if len(node.body) < 2:
        return
    loop, failure = node.body[-2:]
    if (
        not isinstance(loop, ast.For)
        or loop.orelse
        or len(loop.body) != 1
        or not isinstance(failure, ast.Raise)
    ):
        return
    attempt = loop.body[0]
    if (
        not isinstance(attempt, ast.Try)
        or attempt.finalbody
        or attempt.orelse
        or len(attempt.handlers) != 1
        or len(attempt.body) != 1
        or not isinstance(attempt.body[0], ast.Return)
    ):
        return
    handler = attempt.handlers[0]
    if not handler.name or not dotted(handler.type) or len(handler.body) != 1:
        return
    save = handler.body[0]
    if (
        not isinstance(save, ast.Assign)
        or len(save.targets) != 1
        or not isinstance(save.targets[0], ast.Name)
        or dotted(save.value) != handler.name
    ):
        return
    raised = failure.exc
    if (
        isinstance(raised, ast.Call)
        and dotted(raised.func) in {"cast", "t.cast", "typing.cast"}
        and len(raised.args) == 2
    ):
        raised = raised.args[1]
    if dotted(raised) == save.targets[0].id and attempt.body[0].value:
        return dict(
            start=loop.lineno,
            exception=dotted(handler.type),
            items=ast.unparse(loop.iter)[:140],
            value=ast.unparse(attempt.body[0].value)[:180],
        )


class Body(ast.NodeVisitor):
    """Inspect one callable. Nested functions have independent bindings."""

    def __init__(self):
        self.calls = []
        self.writes = Counter()

    def visit_Call(self, node):
        self.calls.append(node)
        self.generic_visit(node)

    def visit_Name(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.writes[node.id] += 1

    def visit_FunctionDef(self, node):
        self.writes[node.name] += 1

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def visit_Lambda(self, node):
        pass

    def visit_Import(self, node):
        for item in node.names:
            self.writes[item.asname or item.name.split(".")[0]] += 1

    visit_ImportFrom = visit_Import


class PythonGraph:
    def __init__(self):
        self.nodes = {}
        self.pending = []
        self.bases = {}
        self.ambiguous = set()
        self.contexts = []
        self.identity = set()
        self.routes = []

    def module(self, path, module, package, tree, lines):
        imports = bindings(tree, package)

        def qualify(value):
            head, sep, tail = value.partition(".")
            return imports.get(head, module + "." + head) + sep + tail if value else ""

        self.routes.extend(python_routes(path, module, tree, qualify))

        def register(node, owner=None):
            name = (owner or module) + "." + node.name
            cls = isinstance(node, ast.ClassDef)
            if not cls and any(
                qualify(dotted(d)) in {"typing.overload", "typing_extensions.overload"}
                for d in node.decorator_list
            ):
                return
            if name in self.nodes:
                self.ambiguous.add(name)
                return
            # Class previews end before the first method. Method bodies are separate nodes.
            end = node.end_lineno
            if cls:
                first = next((s for s in node.body if isinstance(s, DEF)), None)
                if first:
                    end = max(
                        node.lineno,
                        min(d.lineno for d in [first, *first.decorator_list]) - 1,
                    )
            kind = "class" if cls else "method" if owner else "function"
            data = dict(
                name=name,
                file=str(path),
                line=node.lineno,
                end=node.end_lineno,
                kind=kind,
                code=lines[node.lineno - 1 : min(end, node.lineno + 79)],
            )
            self.nodes[name] = data
            if cls:
                self.bases[name] = [
                    qualify(dotted(b.value if isinstance(b, ast.Subscript) else b))
                    for b in node.bases
                ]
                for child in node.body:
                    if isinstance(child, DEF):
                        register(child, name)
                return
            if owner:
                data["owner"] = owner
            if retry := retry_loop(node):
                data["retry"] = retry
            body = Body()
            for stmt in node.body:
                body.visit(stmt)
            args = node.args
            params = [
                *args.posonlyargs,
                *args.args,
                *args.kwonlyargs,
                args.vararg,
                args.kwarg,
            ]
            locals_ = {p.arg for p in params if p} | set(body.writes)
            # A method's first positional parameter denotes its receiver unless static.
            receiver = {}
            if (
                owner
                and (args.posonlyargs or args.args)
                and not any(
                    dotted(d).split(".")[-1] == "staticmethod"
                    for d in node.decorator_list
                )
            ):
                first = (args.posonlyargs or args.args)[0].arg
                if not body.writes[first]:
                    receiver[first] = (owner, 0)
                    if (
                        node.name in {"__enter__", "__aenter__"}
                        and not node.decorator_list
                        and len(node.body) == 1
                        and isinstance(node.body[0], ast.Return)
                        and dotted(node.body[0].value) == first
                    ):
                        self.identity.add(name)
            for p in params:
                if (
                    p
                    and p.annotation
                    and not body.writes[p.arg]
                    and p.arg not in receiver
                ):
                    ann = p.annotation
                    value = (
                        ann.value
                        if isinstance(ann, ast.Constant) and isinstance(ann.value, str)
                        else dotted(ann)
                    )
                    if value:
                        receiver[p.arg] = (qualify(value), 0)

            def external(node):
                value = dotted(node)
                return qualify(value) if value.split(".")[0] not in locals_ else ""

            for s in node.body:
                if isinstance(s, (ast.Assign, ast.AnnAssign)) and isinstance(
                    s.value, ast.Call
                ):
                    target = s.target if isinstance(s, ast.AnnAssign) else s.targets[0]
                    if isinstance(target, ast.Name) and body.writes[target.id] == 1:
                        receiver[target.id] = (external(s.value.func), s.end_lineno)
            # Only link a with-binding when the resolved entry method returns self.
            for stmt in node.body:
                if not isinstance(stmt, (ast.With, ast.AsyncWith)):
                    continue
                entry = ".__enter__" if isinstance(stmt, ast.With) else ".__aenter__"
                for item in stmt.items:
                    var, expr = item.optional_vars, item.context_expr
                    if (
                        not isinstance(var, ast.Name)
                        or body.writes[var.id] != 1
                        or not isinstance(expr, ast.Call)
                    ):
                        continue
                    base = external(expr.func)
                    for call in body.calls:
                        if (
                            stmt.body[0].lineno <= call.lineno <= stmt.end_lineno
                            and isinstance(call.func, ast.Attribute)
                            and dotted(call.func.value) == var.id
                        ):
                            self.contexts.append(
                                (
                                    base + entry,
                                    (name, base, call.func.attr, call.lineno),
                                )
                            )
            for call in body.calls:
                func = call.func
                name_ref = external(func)
                if name_ref:
                    self.pending.append((name, name_ref, "", call.lineno))
                if not isinstance(func, ast.Attribute):
                    continue
                obj = func.value
                if isinstance(obj, ast.Name) and obj.id in receiver:
                    base, defined = receiver[obj.id]
                    if base and defined < call.lineno:
                        self.pending.append((name, base, func.attr, call.lineno))
                elif isinstance(obj, ast.Call):
                    if (
                        owner
                        and dotted(obj.func) == "super"
                        and not obj.args
                        and "super" not in locals_
                    ):
                        bases = self.bases[owner]
                        if len(bases) == 1:
                            self.pending.append(
                                (name, bases[0], func.attr, call.lineno)
                            )
                    elif external(obj.func):
                        self.pending.append(
                            (name, external(obj.func), func.attr, call.lineno)
                        )

        for node in tree.body:
            if isinstance(node, (*DEF, ast.ClassDef)):
                register(node)

    def finish(self):
        for name, bases in self.bases.items():
            self.nodes[name]["bases"] = [
                b for b in bases if b in self.bases and b not in self.ambiguous
            ]
        calls = set()
        self.pending.extend(
            edge
            for key, edge in self.contexts
            if key in self.identity and key not in self.ambiguous
        )
        for caller, target, member, line in self.pending:
            if caller in self.ambiguous or target in self.ambiguous:
                continue
            if not member and target not in self.nodes:
                target, _, member = target.rpartition(".")
            if member:
                # Ambiguous multiple inheritance and unresolved receivers stay unlinked.
                seen = set()
                while target in self.bases and target not in seen:
                    seen.add(target)
                    method = target + "." + member
                    if method in self.nodes:
                        target = method
                        break
                    bases = self.bases[target]
                    target = bases[0] if len(bases) == 1 else ""
                else:
                    continue
            if target in self.nodes and target not in self.ambiguous:
                calls.add((caller, target, line))
        return dict(
            version=4,
            routes=self.routes,
            symbols=list(self.nodes.values()),
            calls=[dict(caller=a, callee=b, line=n) for a, b, n in sorted(calls)],
        )
