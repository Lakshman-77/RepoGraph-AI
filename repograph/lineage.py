"""Bounded abstract interpretation for Python prediction inputs. No code execution."""

import ast
from collections import defaultdict
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Value:
    steps: tuple = ()
    literal: object = None
    parts: tuple = ()
    uncertain: bool = False

    def via(self, step):
        if step in self.steps:
            return self
        return replace(self, steps=(self.steps + (step,))[-32:])


UNKNOWN = Value()
AMBIGUOUS = Value(uncertain=True)


def merge(a, b):
    if a == b:
        return a
    if a.parts and len(a.parts) == len(b.parts):
        return Value(parts=tuple(merge(x, y) for x, y in zip(a.parts, b.parts)))
    if not a.steps or not b.steps:
        return Value(steps=a.steps or b.steps, uncertain=True)
    common = tuple(step for step in a.steps if step in b.steps)
    return Value(steps=common, uncertain=True)


def combine(values):
    steps = []
    uncertain = False
    for v in values:
        uncertain |= v.uncertain
        steps.extend(s for s in v.steps if s not in steps)
    return Value(tuple(steps[-32:]), uncertain=uncertain)


def select(value, index):
    if value.parts and -len(value.parts) <= index < len(value.parts):
        part = value.parts[index]
        return replace(part, steps=(part.steps + value.steps)[-32:])
    return AMBIGUOUS if value.parts else value


def assign(env, target, value):
    if isinstance(target, ast.Name):
        env[target.id] = value
    elif isinstance(target, (ast.Tuple, ast.List)):
        for i, item in enumerate(target.elts):
            assign(env, item, select(value, i))


class Analysis:
    def __init__(self, nodes, contents, edges, sites):
        self.nodes = nodes
        self.contents = contents
        self.files = {}
        self.edges = defaultdict(set)
        for owner, children in edges.items():
            for line, child in children:
                self.edges[owner, line].add(child)
        self.sites = defaultdict(list)
        for site in sites:
            self.sites[site.owner, site.row[2]].append(site)
        self.sinks = []
        self.budget = 25000

    def function(self, owner):
        path = self.nodes.get(owner, {}).get("file", owner)
        if path not in self.contents:
            return
        if path not in self.files:
            tree = ast.parse("\n".join(self.contents[path]))
            self.files[path] = {
                n.lineno: n
                for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            }
            self.files[path][0] = tree
        return self.files[path].get(self.nodes.get(owner, {}).get("line", 0))

    def step(self, owner, node, text):
        path = self.nodes.get(owner, {}).get("file", owner)
        code = self.contents[path][node.lineno - 1]
        return (text, (path, owner, node.lineno, code))

    def visit(self, owner, args, kwargs, stack):
        if owner in stack or len(stack) > 6:
            return AMBIGUOUS
        fn = self.function(owner)
        if not fn:
            return UNKNOWN
        stack = stack + (owner,)
        env = {}
        if not isinstance(fn, ast.Module):
            params = fn.args.posonlyargs + fn.args.args
            if params and params[0].arg in ("self", "cls"):
                params = params[1:]
            for p, default in zip(reversed(params), reversed(fn.args.defaults)):
                if isinstance(default, ast.Constant):
                    env[p.arg] = Value(literal=default.value)
            for p, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
                if isinstance(default, ast.Constant):
                    env[p.arg] = Value(literal=default.value)
            env.update({p.arg: v for p, v in zip(params, args)})
            env.update(kwargs)
        returns = []
        self.block(fn.body, env, stack, returns)
        if not returns:
            return UNKNOWN
        result = returns[0]
        for other in returns[1:]:
            result = merge(result, other)
        return result

    def block(self, body, env, stack, returns):
        for stmt in body:
            self.tick()
            if isinstance(stmt, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                value = self.expr(stmt.value, env, stack)
                for target in (
                    stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
                ):
                    assign(env, target, value)
            elif isinstance(stmt, ast.Expr):
                self.expr(stmt.value, env, stack)
            elif isinstance(stmt, ast.Raise):
                return True
            elif isinstance(stmt, ast.Return):
                returns.append(self.expr(stmt.value, env, stack))
                return True
            elif isinstance(stmt, ast.If):
                test = self.expr(stmt.test, env, stack).literal
                if test is not None:
                    if self.block(
                        stmt.body if test else stmt.orelse, env, stack, returns
                    ):
                        return True
                else:
                    left, right = env.copy(), env.copy()
                    l = self.block(stmt.body, left, stack, returns)
                    r = self.block(stmt.orelse, right, stack, returns)
                    if l and r:
                        return True
                    if l or r:
                        env.update(right if l else left)
                    else:
                        for key in left.keys() | right.keys():
                            env[key] = merge(
                                left.get(key, UNKNOWN), right.get(key, UNKNOWN)
                            )
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                inner = env.copy()
                assign(inner, stmt.target, self.expr(stmt.iter, env, stack))
                self.block(stmt.body, inner, stack, returns)
                for k, v in inner.items():
                    env[k] = merge(env.get(k, UNKNOWN), v)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                if self.block(stmt.body, env, stack, returns):
                    return True
            elif isinstance(stmt, ast.Try):
                branches = []
                for branch in [stmt.body] + [h.body for h in stmt.handlers]:
                    local = env.copy()
                    if not self.block(branch, local, stack, returns):
                        branches.append(local)
                if branches:
                    for k in set().union(*(b.keys() for b in branches)):
                        val = branches[0].get(k, UNKNOWN)
                        for b in branches[1:]:
                            val = merge(val, b.get(k, UNKNOWN))
                        env[k] = val
                self.block(stmt.finalbody, env, stack, returns)
        return False

    def tick(self):
        self.budget -= 1
        if self.budget < 0:
            raise OverflowError

    def expr(self, n, env, stack):
        self.tick()

        def read(child):
            return self.expr(child, env, stack)

        if isinstance(n, ast.Name):
            return env.get(n.id, UNKNOWN)
        if isinstance(n, ast.Constant):
            return Value(literal=n.value)
        if isinstance(n, ast.Attribute):
            return read(n.value)
        if isinstance(n, ast.Subscript):
            base = read(n.value)
            index = read(n.slice).literal
            return select(base, index) if isinstance(index, int) else base
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            v = read(n.operand).literal
            return UNKNOWN if v is None else Value(literal=not v)
        if isinstance(n, ast.BoolOp):
            values = [read(v).literal for v in n.values]
            if isinstance(n.op, ast.And):
                if any(v is False for v in values):
                    return Value(literal=False)
                if all(v is True for v in values):
                    return Value(literal=True)
            else:
                if any(v is True for v in values):
                    return Value(literal=True)
                if all(v is False for v in values):
                    return Value(literal=False)
            return UNKNOWN
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            a, b = read(n.left).literal, read(n.comparators[0]).literal
            if (
                a is not None
                and b is not None
                and isinstance(n.ops[0], (ast.Eq, ast.NotEq))
            ):
                return Value(literal=(a == b) != isinstance(n.ops[0], ast.NotEq))
        if isinstance(n, ast.IfExp):
            test = read(n.test).literal
            if test is None:
                return merge(read(n.body), read(n.orelse))
            return read(n.body if test else n.orelse)
        if isinstance(n, (ast.Tuple, ast.List)):
            return Value(parts=tuple(read(item) for item in n.elts[:64]))
        if isinstance(n, ast.Dict):
            return combine(read(v) for v in n.values)
        if isinstance(n, ast.BinOp):
            return combine([read(n.left), read(n.right)])
        if not isinstance(n, ast.Call):
            return UNKNOWN
        owner = stack[-1]
        args = [read(a) for a in n.args]
        kw = {k.arg: read(k.value) for k in n.keywords if k.arg}
        base = read(n.func.value) if isinstance(n.func, ast.Attribute) else UNKNOWN
        name = getattr(n.func, "attr", getattr(n.func, "id", ""))
        inputs = args + list(kw.values())
        value = combine([base] + inputs)
        if name == "DataLoader":
            value = args[0] if args else kw.get("dataset", UNKNOWN)
        if name in ("log_every", "next", "iter", "tqdm") and args:
            return args[0]
        if name in (
            "to",
            "cuda",
            "float",
            "half",
            "cpu",
            "reshape",
            "astype",
            "view",
            "unsqueeze",
        ):
            value = base
        if name == "enumerate" and args:
            return Value(parts=(UNKNOWN, args[0]))
        if name == "zip":
            return Value(parts=tuple(args))
        targets = self.edges[owner, n.lineno]
        matching = [t for t in targets if t.rsplit(".", 1)[-1] == name]
        # An aliased import can differ from its graph name, but a second call
        # on the same line must not inherit the first call's edge.
        alias = False
        if len(targets) == 1 and isinstance(n.func, ast.Name):
            tree = self.files[self.nodes.get(owner, {}).get("file", owner)][0]
            alias = any(
                a.asname == name and a.name == next(iter(targets)).split(".")[-1]
                for stmt in tree.body
                if isinstance(stmt, ast.ImportFrom)
                for a in stmt.names
            )
        if len(matching) == 1 or alias:
            child = matching[0] if matching else next(iter(targets))
            if child in self.nodes and self.nodes[child]["kind"] != "class":
                line = self.contents[self.nodes.get(owner, {}).get("file", owner)][
                    n.lineno - 1
                ].strip()
                step = self.step(owner, n, f"{owner} calls {child} · {line[:130]}")
                result = self.visit(
                    child,
                    [a.via(step) for a in args],
                    {k: v.via(step) for k, v in kw.items()},
                    stack,
                )
                if result != UNKNOWN:
                    value = result.via(step)
                elif not any(
                    s.stage in ("Input", "Prepare") for s in self.sites[owner, n.lineno]
                ):
                    return UNKNOWN
        for site in self.sites[owner, n.lineno]:
            if site.column != n.col_offset:
                continue
            if site.stage == "Predict":
                data = args[0] if args and name != "run" else combine(inputs)
                self.sinks.append((data, site, stack))
            if site.stage in ("Prepare", "Input"):
                label = site.detail
                if site.target:
                    label = site.target + " · " + label
                value = value.via((label, site.row))
        return value


def trace(root, sites, nodes, contents, edges, candidates):
    """Return input provenance for the most informative reachable prediction."""
    if root not in nodes and root not in contents:
        return
    try:
        analysis = Analysis(nodes, contents, edges, sites)
        analysis.visit(root, [], {}, ())
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return
    allowed = {site for site, _ in candidates if site.stage == "Predict"}
    analysis.sinks = [
        x
        for x in analysis.sinks
        if x[1] in allowed and not any("warmup" in name.lower() for name in x[2])
    ]
    if analysis.sinks:
        from .ml import EVAL, TRAIN

        def priority(sink):
            value, site, stack = sink
            labels = " ".join(label for label, _ in value.steps)
            return (
                any(EVAL.search(owner) for owner in stack),
                not TRAIN.search(labels),
                bool(value.steps),
                not value.uncertain,
                len(value.steps),
            )

        return max(analysis.sinks, key=priority)
