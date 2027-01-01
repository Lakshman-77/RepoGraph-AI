"""Static JavaScript and TypeScript declarations and direct call sites.

Only resolve imports to files in this archive. Never load a package or run a
compiler, project configuration, or user code.
"""

from collections import defaultdict
from functools import lru_cache
import posixpath
import re

from .framework import Framework
from tree_sitter import Language, Parser
import tree_sitter_javascript as js
import tree_sitter_typescript as ts

EXTS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
FUNCTIONS = {
    "function_declaration",
    "generator_function_declaration",
    "function_expression",
    "generator_function",
    "arrow_function",
    "method_definition",
}
CLASSES = {"class_declaration", "class", "abstract_class_declaration"}


@lru_cache(maxsize=3)
def parser(kind):
    grammar = {"js": js.language, "ts": ts.language_typescript, "tsx": ts.language_tsx}[
        kind
    ]
    return Parser(Language(grammar()))


def field(n, key):
    return n.child_by_field_name(key) if n else None


def text(n):
    return n.text.decode() if n else ""


def local_id(n):
    value = text(n)
    return value if re.fullmatch(r"[\w$]+", value) else ""


def walk(root):
    stack = [root] if root else []
    while stack:
        n = stack.pop()
        yield n
        if n.type not in FUNCTIONS | CLASSES:
            stack.extend(reversed(n.named_children))


def relative(path, spec, files):
    if not spec.startswith(("./", "../")):
        return
    base = posixpath.normpath(posixpath.join(posixpath.dirname(path), spec))
    if base in files:
        return base
    candidates = [base + s for s in EXTS] + [base + "/index" + s for s in EXTS]
    if base.endswith((".js", ".mjs", ".cjs", ".jsx")):
        candidates += [
            posixpath.splitext(base)[0] + s for s in (".ts", ".tsx", ".mts", ".cts")
        ]
    found = [x for x in candidates if x in files]
    return found[0] if len(found) == 1 else None


class WebGraph:
    def __init__(self):
        self.framework = Framework()
        self.symbols = {}
        self.imports = defaultdict(dict)
        self.exports = defaultdict(dict)
        self.modules = {}
        self.calls = []
        self.parents = {}
        self.duplicates = set()

    def parse(self, path, body, warnings):
        ext = path.suffix.lower()
        if ext not in EXTS or str(path).endswith((".d.ts", ".d.mts", ".d.cts")):
            return
        path = str(path)
        kind = "tsx" if ext == ".tsx" else "ts" if ext.endswith("ts") else "js"
        tree = parser(kind).parse(body.encode())
        if tree.root_node.has_error:
            warnings.append(f"{path} (syntax error, text only)")
            return
        module = (
            ext[1:]
            + "."
            + re.sub(r"[^\w$]+", ".", posixpath.splitext(path)[0]).strip(".")
        )
        self.modules[path] = module
        imports = self.imports[path]
        exports = self.exports[path]

        def register(n, label, owner=None, closure=None):
            if not label or n.type not in FUNCTIONS | CLASSES:
                return
            name = (owner or module) + "." + label
            if name in self.symbols:
                self.duplicates.add(name)
                return
            cls = n.type in CLASSES
            data = dict(
                name=name,
                file=path,
                line=n.start_point.row + 1,
                end=n.end_point.row + 1,
                kind="class" if cls else "method" if owner else "function",
                language="JavaScript" if kind == "js" else "TypeScript",
                code=text(n).split("\n")[:80],
            )
            self.symbols[name] = data
            if cls:
                data["bases"] = []
                data["code"] = text(n).split("{", 1)[0].split("\n")[:12]
                for child in n.named_children:
                    if child.type == "class_heritage":
                        match = re.match(r"extends\s+([\w$]+)\b", text(child))
                        if match:
                            self.parents[name] = match[1]
                for method in field(n, "body").named_children:
                    value = (
                        method
                        if method.type == "method_definition"
                        else field(method, "value")
                    )
                    if value:
                        register(
                            value,
                            local_id(
                                field(method, "name") or field(method, "property")
                            ),
                            name,
                        )
                return
            if owner:
                data["owner"] = owner
            nodes = list(walk(field(n, "body")))
            params = field(n, "parameters") or field(n, "parameter")
            shadow = {text(x) for x in walk(params) if x.type == "identifier"}
            if closure:
                shadow.update(closure)
            instances = {}
            for x in nodes:
                if x.type in (
                    "variable_declarator",
                    "function_declaration",
                    "class_declaration",
                    "catch_clause",
                ):
                    var = field(x, "name") or field(x, "parameter")
                    value = field(x, "value")
                    key = local_id(var)
                    if (
                        key
                        and key not in shadow
                        and value
                        and value.type == "new_expression"
                    ):
                        instances[key] = (
                            local_id(field(value, "constructor")),
                            x.end_byte,
                        )
                    else:
                        instances.pop(key, None)
                    shadow.update(
                        text(v)
                        for v in walk(var)
                        if v.type
                        in ("identifier", "shorthand_property_identifier_pattern")
                    )
                if x.type == "assignment_expression":
                    key = local_id(field(x, "left"))
                    shadow.add(key)
                    instances.pop(key, None)
            # Only expose nested functions that are explicitly bound to JSX events.
            callbacks = {}
            for child in nodes:
                if child.type not in ("variable_declarator", "function_declaration"):
                    continue
                var = local_id(field(child, "name"))
                value = (
                    field(child, "value")
                    if child.type == "variable_declarator"
                    else child
                )
                if var and value and value.type in FUNCTIONS:
                    callbacks[var] = None if var in callbacks else value

            def local(handler, event):
                if closure is not None:
                    return
                if handler.type == "identifier":
                    key = text(handler)
                    handler = callbacks.get(key)
                    if not handler:
                        return
                else:
                    key = f"{event}_{handler.start_point.row+1}_{handler.start_point.column}"
                target = name + "." + key
                if target not in self.symbols:
                    register(handler, target[len(module) + 1 :], closure=shadow)
                return target

            self.framework.component(name, nodes, shadow, local)
            for x in nodes:
                if x.type not in {"call_expression", "new_expression"}:
                    continue
                func = field(x, "function") or field(x, "constructor")
                if not func:
                    continue
                member = ""
                if func.type == "member_expression":
                    member = local_id(field(func, "property"))
                    if not member:
                        continue
                    func = field(func, "object")
                    if func.type == "new_expression":
                        func = field(func, "constructor")
                key = local_id(func)
                if not key:
                    continue
                if key in shadow:
                    if (
                        not member
                        or key not in instances
                        or instances[key][1] > x.start_byte
                    ):
                        continue
                    key = instances[key][0]
                self.calls.append((name, key, member, x.start_point.row + 1))

        for stmt in tree.root_node.named_children:
            if stmt.type == "import_statement":
                spec = text(field(stmt, "source"))[1:-1]
                for child in stmt.named_children:
                    if child.type != "import_clause":
                        continue
                    for part in child.named_children:
                        if part.type == "identifier":
                            imports[text(part)] = (spec, "default")
                        elif part.type == "namespace_import":
                            imports[text(part.named_children[-1])] = (spec, "*")
                        elif part.type == "named_imports":
                            for item in part.named_children:
                                original = text(field(item, "name"))
                                imports[text(field(item, "alias")) or original] = (
                                    spec,
                                    original,
                                )
                continue
            exported = stmt.type == "export_statement"
            default = exported and any(c.type == "default" for c in stmt.children)
            n = field(stmt, "declaration") or field(stmt, "value") if exported else stmt
            if not n:
                if exported and not field(stmt, "source"):
                    for child in stmt.named_children:
                        if child.type == "export_clause":
                            for item in child.named_children:
                                original = text(field(item, "name"))
                                exports[text(field(item, "alias")) or original] = (
                                    original
                                )
                continue
            if n.type in ("lexical_declaration", "variable_declaration"):
                for var in n.named_children:
                    key = field(var, "name")
                    label = local_id(key)
                    value = field(var, "value")
                    if not value:
                        continue
                    if (
                        value.type == "call_expression"
                        and text(field(value, "function")) == "require"
                    ):
                        args = field(value, "arguments").named_children
                        if len(args) == 1 and args[0].type == "string":
                            spec = text(args[0])[1:-1]
                            if label:
                                imports[label] = (spec, "require")
                            elif key and key.type == "object_pattern":
                                for item in key.named_children:
                                    imports[text(field(item, "value") or item)] = (
                                        spec,
                                        text(field(item, "key") or item),
                                    )
                    register(value, label)
                    if exported:
                        exports[label] = label
            elif n.type == "expression_statement" and n.named_children:
                expr = n.named_children[0]
                left = text(field(expr, "left"))
                right = field(expr, "right")
                if not right or not re.fullmatch(
                    r"(?:module\.)?exports(?:\.[\w$]+)?", left
                ):
                    continue
                if left == "module.exports" and right.type == "object":
                    for item in right.named_children:
                        key = local_id(
                            field(item, "key") or field(item, "name") or item
                        )
                        value = field(item, "value") or item
                        register(value, key)
                        exports[key] = local_id(value) or key
                elif left != "exports":
                    key = "default" if left == "module.exports" else left.split(".")[-1]
                    label = local_id(right) or local_id(field(right, "name")) or key
                    register(right, label)
                    exports[key] = label
            else:
                label = (
                    local_id(field(n, "name"))
                    or local_id(n)
                    or ("default" if default else "")
                )
                register(n, label)
                if exported and label:
                    exports["default" if default else label] = label

        self.framework.express(path, tree.root_node, imports, register)

    def merge(self, graph):
        def lookup(path, key, member=""):
            if key in self.imports[path]:
                spec, original = self.imports[path][key]
                path = relative(path, spec, self.modules)
                if not path:
                    return ""
                if original == "*" or original == "require" and member:
                    original, member = member, ""
                elif original == "require":
                    original = "default"
                key = self.exports[path].get(original)
                if not key:
                    return ""
            return self.modules[path] + "." + key + ("." + member if member else "")

        blocked = self.duplicates | (
            {s["name"] for s in graph["symbols"]} & self.symbols.keys()
        )
        nodes = {k: v for k, v in self.symbols.items() if k not in blocked}
        for cls, base in self.parents.items():
            if cls not in nodes:
                continue
            parent = lookup(nodes[cls]["file"], base)
            if parent in nodes and nodes[parent]["kind"] == "class":
                nodes[cls]["bases"] = [parent]
        edges = set()
        for name, key, member, line in self.calls:
            if name not in nodes:
                continue
            node = nodes[name]
            owner = node.get("owner")
            if key in ("this", "super"):
                if not owner or owner not in nodes:
                    continue
                bases = nodes[owner]["bases"]
                base = owner if key == "this" else bases[0] if bases else ""
                target = base + "." + member if member else base
            else:
                target = lookup(node["file"], key, member)
            seen = set()
            while member and target not in nodes and target not in seen:
                seen.add(target)
                bases = nodes.get(target.rpartition(".")[0], {}).get("bases", [])
                if not bases:
                    break
                target = bases[0] + "." + member
            if target in nodes:
                edges.add((name, target, line))
        graph["symbols"].extend(nodes.values())
        graph["calls"].extend(
            dict(caller=a, callee=b, line=n) for a, b, n in sorted(edges)
        )
        self.framework.merge(
            graph, {n["name"]: n for n in graph["symbols"]}, lookup, self.imports
        )
        return len(self.modules)
