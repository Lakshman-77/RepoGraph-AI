"""Framework evidence kept separate from statically resolved calls."""

import ast
from collections import defaultdict
import re

VERBS = {"GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"}


def valid_path(value):
    return (
        isinstance(value, str)
        and value.startswith("/")
        and not value.startswith("//")
        and not re.search(r"[\\\s$*()\[\]]", value)
    )


def literal(node):
    if (
        node
        and node.type in ("string", "template_string")
        and not any(
            c.type in ("template_substitution", "escape_sequence")
            for c in node.named_children
        )
    ):
        return node.text.decode()[1:-1]
    return ""


def field(n, key):
    return n.child_by_field_name(key) if n else None


def text(n):
    return n.text.decode() if n else ""


def python_routes(path, module, tree, qualify):
    apps = {}
    routes = []
    for n in tree.body:
        if (
            isinstance(n, ast.Assign)
            and len(n.targets) == 1
            and isinstance(n.targets[0], ast.Name)
            and isinstance(n.value, ast.Call)
        ):
            f = n.value.func
            if isinstance(f, (ast.Name, ast.Attribute)):
                framework = {"fastapi.FastAPI": "FastAPI", "flask.Flask": "Flask"}.get(
                    qualify(ast.unparse(f))
                )
                if framework:
                    apps[n.targets[0].id] = framework
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in n.decorator_list:
            if (
                not isinstance(dec, ast.Call)
                or not isinstance(dec.func, ast.Attribute)
                or not isinstance(dec.func.value, ast.Name)
            ):
                continue
            framework = apps.get(dec.func.value.id)
            if (
                not framework
                or not dec.args
                or not isinstance(dec.args[0], ast.Constant)
            ):
                continue
            url = dec.args[0].value
            methods = [dec.func.attr.upper()]
            if framework == "Flask" and dec.func.attr == "route":
                arg = next(
                    (kw.value for kw in dec.keywords if kw.arg == "methods"), None
                )
                methods = (
                    ["GET"]
                    if arg is None
                    else [
                        x.value.upper()
                        for x in getattr(arg, "elts", [])
                        if isinstance(x, ast.Constant) and isinstance(x.value, str)
                    ]
                )
            for method in methods:
                if method in VERBS and valid_path(url):
                    routes.append(
                        dict(
                            method=method,
                            path=url,
                            file=str(path),
                            line=dec.lineno,
                            handler=module + "." + n.name,
                            framework=framework,
                        )
                    )
    return routes


def matches_path(pattern, path):
    expected, actual = pattern.split("/"), path.split("/")
    return len(expected) == len(actual) and all(
        a == b
        or re.fullmatch(r"<int:\w+>", a)
        and b.isascii()
        and b.isdigit()
        or b
        and re.fullmatch(r":\w+|\{\w+\}|<\w+>", a)
        for a, b in zip(expected, actual)
    )


class Framework:
    def __init__(self):
        self.ui = []
        self.requests = []
        self.routes = []
        self.mounts = defaultdict(list)

    def component(self, name, nodes, shadow, local):
        for x in nodes:
            if x.type in ("jsx_opening_element", "jsx_self_closing_element"):
                tag = text(field(x, "name"))
                if re.fullmatch(r"[A-Z][\w$]*", tag) and tag not in shadow:
                    self.ui.append((name, tag, "renders", x.start_point.row + 1))
            elif x.type == "jsx_attribute" and len(x.named_children) == 2:
                attr, expr = x.named_children
                if (
                    re.fullmatch(r"on[A-Z]\w*", text(attr))
                    and expr.type == "jsx_expression"
                    and expr.named_children
                ):
                    handler = expr.named_children[0]
                    key = text(handler)
                    if handler.type == "identifier" and key not in shadow:
                        self.ui.append((name, key, text(attr), x.start_point.row + 1))
                    elif handler.type in (
                        "arrow_function",
                        "function_expression",
                        "identifier",
                    ):
                        target = local(handler, text(attr))
                        if target:
                            self.ui.append(
                                (name, target, text(attr), x.start_point.row + 1)
                            )
            elif x.type == "call_expression":
                func = text(field(x, "function"))
                args = field(x, "arguments")
                if not args or not args.named_children or func.split(".")[0] in shadow:
                    continue
                url = literal(args.named_children[0]).split("?")[0].split("#")[0]
                if not valid_path(url):
                    continue
                if func == "fetch":
                    method = "GET"
                    if len(args.named_children) > 1:
                        opts = args.named_children[1]
                        if opts.type != "object":
                            continue
                        for prop in opts.named_children:
                            key = field(prop, "key")
                            if (
                                prop.type != "pair"
                                or not key
                                or key.type == "computed_property_name"
                            ):
                                method = ""
                            elif (literal(key) or text(key)) == "method":
                                method = literal(field(prop, "value")).upper()
                elif func.startswith("axios."):
                    method = func.split(".")[1].upper()
                    if func.count(".") != 1:
                        continue
                else:
                    continue
                if method in VERBS:
                    self.requests.append(
                        (name, func, method, url, x.start_point.row + 1)
                    )

    def express(self, path, root, imports, register):
        apps = {}
        for stmt in root.named_children:
            decl = field(stmt, "declaration") or stmt
            if decl.type not in ("lexical_declaration", "variable_declaration"):
                continue
            for var in decl.named_children:
                value = field(var, "value")
                fn = text(field(value, "function"))
                key = text(field(var, "name"))
                base, _, member = fn.partition(".")
                spec, original = imports.get(base, ("", ""))
                if spec != "express":
                    continue
                if member == "Router" or original == "Router" and not member:
                    apps[key] = "router"
                elif not member and original in ("default", "require"):
                    apps[key] = "app"
        for stmt in root.named_children:
            if stmt.type != "expression_statement" or not stmt.named_children:
                continue
            expr = stmt.named_children[0]
            if expr.type != "call_expression":
                continue
            fn = field(expr, "function")
            receiver = text(field(fn, "object"))
            method = text(field(fn, "property")).upper()
            if receiver not in apps:
                continue
            args = [
                a
                for a in field(expr, "arguments").named_children
                if a.type != "comment"
            ]
            if len(args) < 2:
                continue
            url = literal(args[0])
            if not valid_path(url):
                continue
            line = expr.start_point.row + 1
            handler = args[-1]
            if (
                method == "USE"
                and handler.type == "identifier"
                and apps[receiver] == "app"
            ):
                self.mounts[path, text(handler)].append((url, line))
                continue
            if method not in VERBS:
                continue
            if handler.type in ("arrow_function", "function_expression"):
                key = f"handler_{method}_{line}_{handler.start_point.column}"
                register(handler, key)
            elif handler.type in ("identifier", "member_expression"):
                key = text(handler)
            else:
                continue
            self.routes.append(
                (
                    path,
                    receiver if apps[receiver] == "router" else "",
                    method,
                    url,
                    key,
                    line,
                )
            )

    def merge(self, graph, nodes, lookup, imports):
        routes = [r for r in graph.get("routes", []) if r["handler"] in nodes]
        mounts = defaultdict(list)
        for (path, key), values in self.mounts.items():
            for prefix, line in values:
                mounts[lookup(path, key)].append((prefix, path, line))
        for file, router, method, url, key, line in self.routes:
            handler = lookup(file, *key.split(".", 1))
            if handler not in nodes:
                continue
            for prefix, mount_file, mount in (
                mounts.get(lookup(file, router), []) if router else [("", None, None)]
            ):
                route = dict(
                    file=file,
                    line=line,
                    framework="Express",
                    method=method,
                    path=prefix.rstrip("/") + url,
                    handler=handler,
                )
                if mount:
                    route.update(mount=mount, mount_file=mount_file)
                routes.append(route)
        links = []
        for name, tag, label, line in self.ui:
            if name not in nodes:
                continue
            file = nodes[name]["file"]
            dest = tag if tag.startswith(name + ".") else lookup(file, tag)
            if dest in nodes:
                links.append(
                    dict(source=name, target=dest, label=label, file=file, line=line)
                )
        requests = []
        by_method = defaultdict(list)
        for i, r in enumerate(routes):
            by_method[r["method"], len(r["path"].split("/"))].append((i, r["path"]))
        for name, func, method, url, line in self.requests:
            if name not in nodes:
                continue
            file = nodes[name]["file"]
            if (
                func.startswith("axios.")
                and imports[file].get("axios", ("",))[0] != "axios"
            ):
                continue
            if func == "fetch" and (
                "fetch" in imports[file] or lookup(file, "fetch") in nodes
            ):
                continue
            parts = url.split("/")
            matches = [
                i
                for i, pattern in by_method[method, len(parts)]
                if matches_path(pattern, url)
            ]
            requests.append(
                dict(
                    source=name,
                    file=file,
                    line=line,
                    method=method,
                    path=url,
                    matches=len(matches),
                )
            )
            if len(matches) == 1:
                i = matches[0]
                links.append(
                    dict(
                        source=name,
                        target=routes[i]["handler"],
                        label=f"{method} {url}",
                        file=file,
                        line=line,
                        route=i,
                    )
                )
        graph.update(routes=routes, requests=requests, framework=links)
