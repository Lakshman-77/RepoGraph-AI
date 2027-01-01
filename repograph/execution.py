"""Bounded syntax analysis on source text only. Never import or execute a target."""

import ast
from collections import defaultdict
from dataclasses import dataclass
import re
from pathlib import PurePosixPath
from .planning import CODE, role
from .chat import words


@dataclass(frozen=True)
class Fact:
    kind: str
    line: int
    end: int
    text: str
    condition: str = ""


def guard_text(conditions):
    """Never present only the tail of a branch condition as sufficient."""
    if len(conditions) > 12 or any(len(c) > 300 for c in conditions):
        return None
    guard = " and ".join(conditions)
    return guard if len(guard) <= 480 else None


def python_facts(source):
    try:
        tree = ast.parse(source)
    except (ValueError, RecursionError, SyntaxError):
        return

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.conditions = []
            self.items = []

        def record(self, node, kind):
            guard = guard_text(self.conditions)
            if guard is None:
                return
            text = " ".join(ast.unparse(node).split())[:220]
            self.items.append(
                Fact(
                    kind,
                    node.lineno,
                    node.end_lineno,
                    text,
                    guard,
                )
            )

        def visit_If(self, n):
            cond = ast.unparse(n.test)
            if isinstance(n.test, ast.BoolOp) and (
                self.conditions or isinstance(n.test.op, ast.Or)
            ):
                cond = "(" + cond + ")"
            self.visit(n.test)
            for label, body in ((cond, n.body), ("not (" + cond + ")", n.orelse)):
                self.conditions.append(label)
                for stmt in body:
                    self.visit(stmt)
                self.conditions.pop()

        def visit_ExceptHandler(self, n):
            self.conditions.append(
                "caught " + (ast.unparse(n.type) if n.type else "exception")
            )
            for stmt in n.body:
                self.visit(stmt)
            self.conditions.pop()

        def visit_Return(self, n):
            self.generic_visit(n)
            self.record(n, "return")

        def visit_Raise(self, n):
            self.record(n, "raise")

        def visit_Call(self, n):
            self.generic_visit(n)
            self.record(n, "call")

        def visit_Assign(self, n):
            self.generic_visit(n)
            if self.conditions:
                self.record(n, "assign")

        visit_AnnAssign = visit_Assign

        def visit_FunctionDef(self, n):
            previous = self.conditions
            self.conditions = []
            for stmt in n.body:
                self.visit(stmt)
            self.conditions = previous

        visit_AsyncFunctionDef = visit_FunctionDef

    visitor = Visitor()
    try:
        visitor.visit(tree)
    except (RecursionError, ValueError):
        return
    yield from visitor.items


def web_facts(path, source):
    from .ecma import parser, field, text

    ext = PurePosixPath(path).suffix
    kind = "tsx" if ext == ".tsx" else "ts" if ext in (".ts", ".cts", ".mts") else "js"
    tree = parser(kind).parse(source.encode())
    kinds = {
        "throw_statement": "raise",
        "return_statement": "return",
        "call_expression": "call",
        "assignment_expression": "assign",
    }
    stack = [(tree.root_node, ())]
    while stack:
        n, conditions = stack.pop()
        if n.type in kinds and not n.has_error and n.end_byte - n.start_byte <= 1500:
            guard = guard_text(conditions)
            if guard is not None:
                yield Fact(
                    kinds[n.type],
                    n.start_point.row + 1,
                    n.end_point.row + 1,
                    " ".join(text(n).split())[:220],
                    guard,
                )
        if n.type in (
            "function_declaration",
            "method_definition",
            "arrow_function",
            "function_expression",
        ):
            conditions = ()
        if n.type == "if_statement":
            condition = text(field(n, "condition"))[:301]
            for key, label in [
                ("alternative", "not " + condition),
                ("consequence", condition),
            ]:
                child = field(n, key)
                if child:
                    stack.append((child, conditions + (label,)))
        else:
            stack.extend((c, conditions) for c in reversed(n.named_children))


def index_files(rows, paths):
    """Preserve line offsets, including blanks dropped by chunking."""
    files = defaultdict(list)
    skipped = set()
    for path, name, first, text in rows:
        if path not in paths or path in skipped:
            continue
        lines = text.split("\n")
        if first < 1 or first + len(lines) > 18000:
            skipped.add(path)
            files.pop(path, None)
            continue
        body = files[path]
        body.extend([""] * (first + len(lines) - 1 - len(body)))
        body[first - 1 : first - 1 + len(lines)] = lines
    return files


def analyze(plan, rows, selected):
    paths = list(
        dict.fromkeys(r[0] for r in selected if role(r[0]) == "implementation")
    )[:3]
    files = index_files(rows, paths)
    terms = plan.terms
    candidates = []
    for path, lines in files.items():
        source = "\n".join(lines)
        if len(source) > 300000:
            continue
        facts = (
            python_facts(source) if path.endswith(".py") else web_facts(path, source)
        )
        for fact in facts:
            if fact.end - fact.line > 7:
                continue
            content = fact.text + " " + fact.condition
            anchors = [
                a
                for a in plan.anchors
                if re.search(
                    r"(?<!\w)" + re.escape(a.split(".")[-1]) + r"(?!\w)", content
                )
            ]
            score = 6 * len(anchors) + len(words(content) & terms) * 2
            near = any(
                p == path and first <= fact.line <= first + body.count("\n")
                for p, _, first, body in selected
            )
            if not near and not anchors:
                continue
            if "errors" in plan.tasks and fact.kind == "raise":
                score += 3
            if "branches" in plan.tasks and fact.condition:
                score += 3
            if "return" in plan.tasks and fact.kind == "return":
                score += 2
            if score < 3:
                continue
            # Cite the condition as well as the outcome, never only the effect.
            start = max(1, fact.line - 6 if fact.condition else fact.line - 2)
            ref = (path, path, start, "\n".join(lines[start - 1 : fact.end + 4]))
            candidates.append((score, fact, ref))
    return sorted(candidates, key=lambda item: -item[0])[:12]


def detail_windows(candidates, selected):
    """Give complete control-flow snippets precedence over arbitrary chunk boundaries."""
    ordered = []
    for score, fact, ref in candidates:
        if score < 6 or len(ordered) >= 2:
            break
        if any(a[0] == ref[0] and abs(a[2] - ref[2]) < 5 for a in ordered):
            continue
        ordered.append(ref)
    for row in selected:
        if any(
            r[0] == row[0]
            and r[2] <= row[2]
            and r[2] + r[3].count("\n") >= row[2] + row[3].count("\n")
            for r in ordered
        ):
            continue
        ordered.append(row)
    return ordered[:7]
