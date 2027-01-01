"""Rank implementation candidates using symbol names and their own documentation."""

import ast
import re
import textwrap

from .planning import role

FILLER = set(
    """a an the is are this that what how where which do does i can could you
please me my to of for in on it from by with and or be find locate point show file code
part feature project package repo repository python function method class module notebook
cell implementation implemented implements implement definition defined located lives
logic responsible happens handled handling handles performed perform take place""".split()
)


def concepts(phrase):
    phrase = re.sub(r"([a-z])([A-Z])", r"\1 \2", phrase).lower()
    tokens = set(re.findall(r"[a-z0-9]+", phrase)) - FILLER
    # Stems are a ranking signal only. Keep the actual identifier in the answer.
    tokens = {
        (
            re.sub(r"(?<=[a-z]{4})ing$", "e", t)
            if t.endswith(("sing", "ving", "zing", "ting"))
            else t
        )
        for t in tokens
    }
    return {
        re.sub(r"(?<=[a-z]{4})(?:ations?|ating|ated|ate|ings?|ers?|ed|s)$", "", t)
        for t in tokens
    }


def documented(ev, graph, question):
    """Only surface candidates covering every requested concept. Never infer behavior."""
    terms = concepts(question)
    if not terms or len(terms) > 8:
        return
    found = []
    for n in graph.get("symbols", []):
        if role(n["file"]) != "implementation" or not n["file"].endswith(".py"):
            continue
        code = n["code"]
        if not code:
            continue
        leaf = concepts(n["name"].split(".")[-1])
        owner = concepts(n.get("owner", "").split(".")[-1])
        if not terms <= leaf | owner | concepts(" ".join(code[:12])[:1800]):
            continue
        summary = ""
        end = 1
        try:
            stmt = ast.parse(textwrap.dedent("\n".join(code))).body[0]
            doc = ast.get_docstring(stmt)
            if doc and stmt.body[0].end_lineno <= 12:
                summary = doc.splitlines()[0][:180]
                end = stmt.body[0].end_lineno
        except (SyntaxError, ValueError, IndexError, TypeError, RecursionError):
            pass
        if not terms <= leaf | owner | concepts(summary) or not terms & (
            leaf | concepts(summary)
        ):
            continue
        score = (
            terms <= leaf,
            len(terms & leaf),
            len(terms & concepts(summary)),
            -len(leaf),
        )
        found.append((score, n, summary, end))
    if not found:
        return
    best = max(f[0] for f in found)
    for score, n, summary, end in found:
        if score != best or len(ev.hits) >= 3:
            continue
        title = f"Possible match · {n['name']} in {n['file']} at line {n['line']}"
        if summary:
            title += " — " + re.sub(r"\[(\d+)\]", r"(\1)", summary)
        ev.add(title, (n["file"], n["name"], n["line"], "\n".join(n["code"][:end])))
    return ev.result()


def property_reads(node, nodes, rows):
    """Resolve direct self.property reads with an explicit same-class decorator."""
    owner = node.get("owner")
    if not owner or not node["file"].endswith(".py"):
        return
    try:
        fn = ast.parse(textwrap.dedent("\n".join(node["code"]))).body[0]
    except (IndexError, ValueError, SyntaxError, RecursionError):
        return
    if (
        not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
        or not fn.args.args
        or fn.args.args[0].arg != "self"
    ):
        return
    stack = list(fn.body)
    seen = set()
    while stack:
        x = stack.pop()
        if isinstance(
            x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
        ):
            continue
        stack.extend(ast.iter_child_nodes(x))
        if not (
            isinstance(x, ast.Attribute)
            and isinstance(x.ctx, ast.Load)
            and isinstance(x.value, ast.Name)
            and x.value.id == "self"
        ):
            continue
        key = owner + "." + x.attr
        prop = nodes.get(key)
        if (
            not prop
            or key in seen
            or key == node["name"]
            or prop["file"] != node["file"]
        ):
            continue
        seen.add(key)
        decorator = prop["line"] - 1
        for path, _, line, body in rows:
            if path != prop["file"] or not line <= decorator < line + 20:
                continue
            lines = body.split("\n")
            if (
                decorator - line >= len(lines)
                or lines[decorator - line].strip() != "@property"
            ):
                continue
            yield node["line"] + x.lineno - 1, key, (
                path,
                key,
                decorator,
                lines[decorator - line] + "\n" + prop["code"][0],
            )
            break


def ranked(ev, graph, question, search=None):
    """Rerank indexed Python definitions. A vector hit alone is not proof."""
    from .walk import visible

    phrase = re.sub(r"(?i)\b(log|sign)(?:ging|ing)? (in|out)\b", r"log\2", question)
    terms = concepts(phrase) - {
        "can",
        "get",
        "check",
        "does",
        "use",
        "used",
        "some",
        "into",
        "support",
    }
    if not terms or len(terms) > 8:
        return
    scores = {}
    if search and graph.get("symbols"):
        try:
            for hit in search(phrase):
                scores.setdefault((hit["file"], hit["name"]), hit["score"])
        except (ImportError, OSError, ValueError, RuntimeError):
            pass
    candidates = []
    for n in graph.get("symbols", []):
        path, key = n["file"], n["name"]
        if not path.endswith(".py") or role(path) != "implementation" or not n["code"]:
            continue
        leaf = concepts(key.split(".")[-1])
        owner = concepts(n.get("owner", "").split(".")[-1])
        text = "\n".join(n["code"][:32])[:3800]
        overlap = terms & (leaf | owner | concepts(text))
        vector = scores.get((path, key), 0)
        if overlap and vector >= 0.39:
            candidates.append((vector + 0.08 * len(leaf & terms) / len(terms), n))
            continue
        if not overlap or (len(overlap) < len(terms) and vector < 0.38):
            continue
        if not terms & (leaf | owner) and vector < 0.43:
            continue
        if len(overlap) * 2 < len(terms):
            continue
        score = 0.23 + 0.08 * len(leaf & terms) / len(terms) + vector
        if leaf and leaf <= terms:
            score += 0.1
        if n["kind"] == "class":
            score -= 0.45
        candidates.append((score, n))
    if not candidates:
        return
    candidates.sort(key=lambda x: -x[0])
    best = candidates[0][0]
    close = [n for score, n in candidates if best - score < 0.09]
    if len(close) > 3:
        return
    for node in close:
        first = node["line"]
        title = f"A possible implementation is {node['name']} in {node['file']} at line {first}."
        try:
            fn = ast.parse(textwrap.dedent("\n".join(node["code"]))).body[0]
            doc = ast.get_docstring(fn)
            if doc and fn.body[0].lineno <= 32 and len(doc.splitlines()[0]) < 170:
                title += " Its documentation says “" + doc.splitlines()[0] + "”"
        except (SyntaxError, ValueError, IndexError, RecursionError, TypeError):
            pass
        ev.add(
            visible(title),
            (node["file"], node["name"], first, "\n".join(node["code"][:32])),
        )
    return ev.result()
