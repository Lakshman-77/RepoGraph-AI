"""Bounded evidence selection for workflows, examples and documented outcomes."""

import ast
from collections import defaultdict
from pathlib import PurePosixPath
import re
import textwrap

from .chat import is_test, words
from .descriptions import readme
from .objects import dotted
from .usage import guarded_call, usage


def notebook_path(ev, rows, query):
    """Join literal artifact paths only. A shared filename is not execution proof."""
    if not (
        re.search(r"\b(csv|notebooks?|ipynb)\b", query)
        and re.search(r"\b(trace|pipeline|across|become|feeds?|from .+ to)\b", query)
    ):
        return
    exports = defaultdict(list)
    reads = defaultdict(list)
    steps = defaultdict(list)
    for row in rows:
        path, label, number, source = row
        if not path.endswith(".ipynb") or not label.endswith("· code"):
            continue
        try:
            tree = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError):
            continue
        for call in ast.walk(tree):
            if not isinstance(call, ast.Call):
                continue
            method = (
                call.func.attr
                if isinstance(call.func, ast.Attribute)
                else dotted(call.func)
            )
            if method in {"fit", "train_test_split"}:
                steps[path].append((method, row))
            if method not in {"read_csv", "to_csv"} or not call.args:
                continue
            arg = call.args[0]
            if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
                continue
            name = PurePosixPath(arg.value)
            if name.suffix.lower() != ".csv" or ".." in name.parts:
                continue
            if method == "to_csv":
                exports[name].append(row)
            else:
                reads[path].append((name, row))
    paths = defaultdict(list)
    for target, inputs in reads.items():
        for name, read in inputs:
            writers = exports[name]
            if len(writers) != 1 or writers[0][0] == target:
                continue
            paths[writers[0][0], target].append((name, writers[0], read))
    if not paths:
        return
    focus = words(query) - {
        "raw",
        "csv",
        "notebook",
        "input",
        "output",
        "trace",
        "data",
        "across",
        "pipeline", "become", "feed", "dataset", "ipynb", "training", "file", "model",
    }

    def score(pair):
        return len(focus & words(PurePosixPath(pair[1]).stem))

    best = max(paths, key=score)
    if sum(score(k) == score(best) for k in paths) > 1:
        return
    origin, target = best
    if focus and not score(best):
        return
    before = min(w[2] for _, w, _ in paths[best])
    after = max(r[2] for _, _, r in paths[best])
    for name, row in reads[origin][:3]:
        if row[2] <= before:
            ev.add(f"{origin} reads {name} in cell {row[2]}.", row)
    for method, row in steps[origin]:
        if row[2] <= before and method == "train_test_split":
            ev.add(f"Cell {row[2]} splits the data with train_test_split.", row)
            break
    groups = defaultdict(list)
    for name, writer, reader in paths[best]:
        groups[writer, reader].append(str(name))
    for (writer, reader), names in list(groups.items())[:5]:
        files = ", ".join(dict.fromkeys(names))
        ev.add(
            f"{origin} writes {files} in cell {writer[2]}. "
            f"{target} reads the same {'paths' if len(names) > 1 else 'path'} in cell {reader[2]}.",
            writer,
            reader,
        )
    for method, row in steps[target]:
        if method == "fit" and row[2] >= after:
            ev.add(f"{target} calls fit in cell {row[2]}.", row)
            break
    ev.lines.append(
        "The paths match in the saved code. Working directories, cell order and the values passed to fit still need runtime verification."
    )
    return ev.result()


def source_rows(rows):
    for path, name, start, body in rows:
        if readme(path) or (path.endswith(".py") and not is_test(path)):
            for i, line in enumerate(body.splitlines()):
                yield path, name, start + i, line


def examples(ev, rows, q):
    """Pair a documented key lookup with a nearby initialization of that variable."""
    if not re.search(r"\b(?:how (?:can|do|would) i|how to|show me)\b", q):
        return
    wanted = words(q)
    assignments = {}
    for row in source_rows(rows):
        path, _, number, line = row
        if not readme(path):
            continue
        code = re.sub(r"^\s*(?:>>>|\.\.\.)\s*", "", line).strip()
        init = re.match(r"(\w+)\s*=\s*[\w.]+\(", code)
        if init:
            assignments.setdefault((path, init[1]), (code, row))
        for obj, key in re.findall(r"""(\w+)\[['"]([\w-]+)['"]\]""", code):
            found = assignments.get((path, obj))
            if (
                found
                and key.lower() in wanted
                and number - found[1][2] < 100
                and re.search(r"\b(read|get|access|extract|retrieve)\b", q)
            ):
                ev.add(f"The README creates {obj} with {found[0]}.", found[1])
                ev.add(f"Read the {key} field with {obj}[{key!r}].", row)
                return ev.result()
    if not re.search(r"\b(enable|activate|turn on)\b", q):
        return
    # Match multi-word extension names to actual list-valued configuration examples.
    for row in source_rows(rows):
        m = re.search(r"""\b(\w+)\s*=\s*\[([^\]\n]{1,200})\]""", row[3])
        if not m:
            continue
        for key in re.findall(r"""['"]([\w-]+)['"]""", m[2]):
            if len(words(key)) >= 2 and words(key) <= wanted:
                ev.add(
                    f"Include {key!r} in the {m[1]} list. The project shows {m[0]}.",
                    row,
                )
                return ev.result()


def documented_error(ev, rows, q):
    if not re.search(r"\b(twice|duplicate|again|already|repeatedly)\b", q):
        return
    terms = words(q) - {"same", "twice", "again", "already", "duplicate", "repeatedly"}
    if len(terms) < 2:
        return
    for row in source_rows(rows):
        line = row[3].strip()
        if not row[0].endswith(".py") or not re.search(
            r"(?i)\b(already|duplicate|twice)\b", line
        ):
            continue
        if not re.search(r"(?i)\braises?\b.*\w+(?:Error|Exception)", line):
            continue
        if all(re.search(r"\b" + re.escape(t) + r"\w*", line.lower()) for t in terms):
            ev.add(
                f"{row[1]} documents this behavior. "
                + re.sub(r":\w+:`([\w.]+)`", r"\1", line),
                row,
            )
            return ev.result()


def function_rows(rows):
    groups = defaultdict(list)
    for row in rows:
        if (
            row[0].endswith(".py")
            and not is_test(row[0])
            and not row[1].endswith(".py")
        ):
            groups[row[0], row[1]].append(row)
    for (path, name), parts in groups.items():
        start = parts[0][2]
        if parts[-1][2] - start > 400:
            continue
        lines = []
        for _, _, n, body in parts:
            lines.extend([""] * (n - start - len(lines)))
            lines.extend(body.split("\n"))
        yield path, name, start, lines


def branch_answer(ev, rows, q):
    if not re.search(r"\b(?:what happens|what if|how does|what does)\b", q):
        return
    identifiers = set(re.findall(r"\b[a-z]\w*_\w+\b", q))
    missing = re.search(r"\b(?:no|missing|without) ([a-z]+(?: [a-z]+)?)", q)
    if not identifiers and not missing:
        return
    matches = []
    for path, name, start, lines in function_rows(rows):
        text = "\n".join(lines)
        if identifiers and not all(i in text for i in identifiers):
            continue
        if not identifiers and missing:
            topic = missing[1].replace(" ", "")
            if topic not in re.sub(r"\W", "", text.lower()) or " is None" not in text:
                continue
        try:
            tree = ast.parse(textwrap.dedent(text))
        except (SyntaxError, ValueError, RecursionError):
            continue

        def span(a, b):
            return (path, name, start + a - 1, "\n".join(lines[a - 1 : b]))

        outcomes = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.If) or not isinstance(node.test, ast.Compare):
                continue
            test = node.test
            if len(test.ops) != 1 or not isinstance(test.ops[0], (ast.Eq, ast.Is)):
                continue
            left = dotted(test.left)
            right = test.comparators[0]
            if not isinstance(right, ast.Constant):
                continue
            if identifiers:
                if left.split(".")[-1] not in identifiers or not isinstance(
                    right.value, str
                ):
                    continue
            elif right.value is not None:
                continue
            last = node.body[-1]
            if (
                not isinstance(last, ast.Return)
                or not last.value
                or last.end_lineno - node.lineno > 14
            ):
                continue
            condition = ast.unparse(test)
            value = ast.unparse(last.value)
            details = []
            for stmt in node.body[:-1]:
                if (
                    isinstance(stmt, ast.Assign)
                    and isinstance(stmt.value, ast.List)
                    and len(stmt.value.elts) <= 5
                ):
                    details.append(ast.unparse(stmt))
            sentence = f"In {name}, when {condition}, this branch returns {value}."
            if details:
                sentence += " The branch defines " + ", ".join(details) + "."
            outcomes.append((sentence, span(node.lineno, last.end_lineno)))
        if identifiers and len(outcomes) >= 2:
            matches.append(outcomes)
        elif not identifiers and len(outcomes) == 1:
            # Verify both the detection result and the fallback in this function.
            condition_row = outcomes[0][1]
            offset = condition_row[2] - start
            guard = re.search(r"if (\w+) is None:", condition_row[3])
            if not guard:
                continue
            prefix = "\n".join(lines[max(0, offset - 6) : offset])
            if not re.search(
                r"\b" + re.escape(guard[1]) + r"\s*=.*detect_\w+\(", prefix
            ):
                continue
            sentence = f"If detection finds no {guard[1]}, {name} returns {value}."
            if (
                "defaults.copy()" in prefix
                and "metadata" in condition_row[3]
                and "metadata = defaults.copy()" in prefix
            ):
                sentence += " The metadata starts with the supplied defaults."
            matches.append(
                [
                    (
                        sentence,
                        span(
                            max(1, offset - 5),
                            offset + len(condition_row[3].splitlines()),
                        ),
                    )
                ]
            )
    if len(matches) == 1:
        for sentence, row in matches[0][:5]:
            ev.add(sentence, row)
        return ev.result()


def returned_calls(ev, project, query):
    """Follow direct return expressions and top-level assignments, not arbitrary descendants."""
    from .walk import complete_nodes

    match = re.search(r"(?i)\b(?:how does|trace|walk through) ([\w.]+)\(\)", query)
    if not match or re.search(
        r"(?i)\b(?:why|failure|error|raises?|except|if|when|instead)\b", query
    ):
        return
    graph = project.get("graph") or {}
    nodes = {
        s["name"]: s
        for s in graph.get("symbols", [])
        if s["file"].endswith(".py") and not is_test(s["file"])
    }
    roots = [
        k
        for k, v in nodes.items()
        if v["kind"] == "function" and (k == match[1] or k.endswith("." + match[1]))
    ]
    if len(roots) != 1:
        return
    edges = defaultdict(list)
    for e in graph["calls"]:
        if e["callee"] in nodes:
            edges[e["caller"], e["line"]].append(e["callee"])

    def inspect(key):
        node = complete_nodes(nodes, [key], project["rows"])[key]
        lines = node["code"]
        try:
            fn = ast.parse(textwrap.dedent("\n".join(lines))).body[0]
        except (SyntaxError, ValueError, IndexError, RecursionError):
            return
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return
        steps = []
        for stmt in fn.body:
            if not isinstance(
                stmt, (ast.Return, ast.Assign, ast.Expr)
            ) or not isinstance(stmt.value, ast.Call):
                continue
            call = stmt.value
            label = getattr(call.func, "attr", None) or dotted(call.func)
            line = node["line"] + call.lineno - 1
            targets = [k for k in edges[key, line] if k.split(".")[-1] == label]
            if len(targets) != 1 or stmt.end_lineno - stmt.lineno > 12:
                continue
            row = (
                node["file"],
                key,
                node["line"] + stmt.lineno - 1,
                "\n".join(lines[stmt.lineno - 1 : stmt.end_lineno]),
            )
            dest = targets[0]
            expression = ast.unparse(call)
            if len(expression) > 150:
                expression = f"{dest}(…)"
            if isinstance(stmt, ast.Return):
                sentence = f"{key} returns {expression}."
            elif isinstance(stmt, ast.Assign):
                result = ast.unparse(stmt.targets[0])
                sentence = f"{key} assigns {expression} to {result}."
            else:
                sentence = f"{key} calls {label}."
            steps.append((dest, sentence, row, isinstance(stmt, ast.Return)))
        return steps

    root = roots[0]
    start = inspect(root)
    if not start or not start[-1][-1] or start[-1][0] == root:
        return
    target = start[-1][0]
    tail = inspect(target)
    if not tail:
        return
    ev.add(start[-1][1], start[-1][2])
    for _, sentence, row, _ in tail[:10]:
        ev.add(sentence, row)
    ev.lines.append(
        "These are direct calls in source order. Conditional steps and callbacks may change the runtime path."
    )
    return ev.result()


def documented_fact(ev, rows, query):
    """Surface a README passage only when it covers the specific terms of a question."""
    if not re.match(r"(?i)^(is|can|does|what|how|which)\b", query):
        return
    wanted = words(query) - {"default", "enable", "support", "supported", "python"}
    if len(wanted) < 2 or len(wanted) > 6:
        return
    candidates = []
    for path, name, start, body in rows:
        if not readme(path):
            continue
        for m in re.finditer(r"(?ms)^[^\s\x60#|<>*!].*?(?=\n\s*\n|\Z)", body):
            raw = m[0].rstrip()
            if not 30 < len(raw) < 520 or not wanted <= words(raw):
                continue
            if "default" in query.lower() and "default" not in raw.lower():
                continue
            if not re.search(
                r"(?i)\b(?:is|are|can|will|returns?|raises?|when|if)\b", raw
            ):
                continue
            row = (path, name, start + body[: m.start()].count("\n"), raw)
            candidates.append(row)
    if len(candidates) == 1:
        row = candidates[0]
        ev.add("The README says “" + " ".join(row[3].split()).rstrip(":") + "”", row)
        return ev.result()


def explain(ev, project, query):
    rows = project["rows"]
    q = query.lower()
    return (
        notebook_path(ev, rows, q)
        or documented_error(ev, rows, q)
        or guarded_call(ev, function_rows(rows), q)
        or usage(ev, rows, q)
        or examples(ev, rows, q)
        or branch_answer(ev, rows, q)
        or returned_calls(ev, project, query)
    )
