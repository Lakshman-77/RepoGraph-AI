"""Static analysis of module-level Python functions. Never import the input."""
import ast
from collections import defaultdict, deque
from pathlib import Path


def bindings(tree, package):
    names = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for item in node.names:
                root = item.name.split('.')[0]
                names[item.asname or root] = item.name if item.asname else root
        elif isinstance(node, ast.ImportFrom):
            prefix = []
            if node.level:
                if node.level > len(package):
                    continue
                prefix = package[:len(package) - node.level + 1]
            if node.module:
                prefix.append(node.module)
            for item in node.names:
                names[item.asname or item.name] = '.'.join([*prefix, item.name])
    return names


class Calls(ast.NodeVisitor):
    def __init__(self):
        self.sites = []
        self.locals = set()

    def visit_Call(self, node):
        if isinstance(node.func, (ast.Name, ast.Attribute)):
            self.sites.append((ast.unparse(node.func), node.lineno))
        self.generic_visit(node)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            self.locals.add(node.id)

    def visit_FunctionDef(self, node):
        self.locals.add(node.name)  # Skip bodies that execute in another scope.

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def visit_Lambda(self, node):
        pass


def included(rel):
    return rel.suffix == ".py" and not any(
        part.startswith(".") or part in {"venv", "node_modules", "__pycache__"}
        for part in rel.parts
    )


def build(root: Path):
    files = ((path.relative_to(root), path.read_bytes)
             for path in sorted(root.rglob("*.py"))
             if path.is_file() and not any(p.is_symlink() for p in [path, *path.parents]))
    return analyze(files)[:3]


def analyze(files, graph=None):
    """Consume (relative path, byte reader) pairs from disk or a GitHub snapshot."""
    symbols, pending, warnings = {}, [], []
    stats = {"python_files": 0, "indexed_files": 0, "classes": 0}
    for rel, read in files:
        if not included(rel):
            continue
        stats["python_files"] += 1
        try:
            source = read().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
            tree = ast.parse(source)
        except (OSError, UnicodeError, SyntaxError, RecursionError) as exc:
            warnings.append(f"{rel} ({type(exc).__name__})")
            continue
        stats["indexed_files"] += 1
        stats["classes"] += sum(isinstance(n, ast.ClassDef) for n in tree.body)
        parts = list(rel.with_suffix('').parts)
        if len(parts) > 1 and parts[0] == "src":
            parts.pop(0)
        package = parts[:-1]
        if parts[-1] == "__init__" and package:
            parts.pop()
        module = '.'.join(parts)
        imports = bindings(tree, package)
        lines = source.split('\n')
        if graph is not None:
            graph.module(rel,module,package,tree,lines)
        for fn in tree.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            # Type overload stubs carry signatures, not the runtime implementation.
            decorators = [ast.unparse(d).split(".") for d in fn.decorator_list
                          if isinstance(d, (ast.Name, ast.Attribute))]
            if any(".".join([imports.get(head, head), *rest]) in
                   {"typing.overload", "typing_extensions.overload"}
                   for head, *rest in decorators):
                continue
            key = f"{module}.{fn.name}"
            if key in symbols:
                warnings.append(f"{rel} (duplicate symbol {key}, first definition kept)")
                continue
            symbols[key] = dict(file=rel.as_posix(), line=fn.lineno,
                                code=lines[fn.lineno - 1:fn.end_lineno])
            calls = Calls()
            calls.visit(fn.args)
            calls.locals.update(a.arg for a in ast.walk(fn.args) if isinstance(a, ast.arg))
            calls.sites.clear()  # Defaults execute at definition time.
            for statement in fn.body:
                calls.visit(statement)
            for name, line in calls.sites:
                head, dot, tail = name.partition('.')
                if head in calls.locals:
                    continue
                if head in imports:
                    name = imports[head] + dot + tail
                elif not dot:
                    name = f"{module}.{head}"
                else:
                    continue
                pending.append((key, name, line))
    return symbols, sorted(edge for edge in pending if edge[1] in symbols), warnings, stats


def impact(edges, target):
    """Reverse breadth-first search. Keep one shortest evidence path per caller."""
    incoming = defaultdict(list)
    for caller, callee, line in edges:
        incoming[callee].append((caller, line))
    paths = {target: []}
    queue = deque([target])
    while queue:
        callee = queue.popleft()
        for caller, line in incoming[callee]:
            if caller not in paths:
                paths[caller] = [(caller, line)] + paths[callee]
                queue.append(caller)
    del paths[target]
    return paths
