"""Find control-flow details worth checking in a short, single-symbol explanation."""

import ast
from dataclasses import dataclass
import re
from textwrap import dedent


@dataclass(frozen=True)
class Detail:
    note: str
    # Each pattern represents a source identifier or value to mention.
    terms: tuple[str, ...]
    expression: bool = False
    direct_input: bool = False

    def coverage(self, text):
        return sum(bool(re.search(t, text, re.I)) for t in self.terms)


def python_details(source):
    try:
        tree = ast.parse(dedent(source))
    except (ValueError, SyntaxError, RecursionError):
        return
    if len(tree.body) != 1 or not isinstance(
        tree.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)
    ):
        return
    function = tree.body[0]
    statements = function.body
    if ast.get_docstring(function) is not None:
        statements = statements[1:]
    params = {a.arg for a in function.args.args + function.args.posonlyargs}
    for block in statements:
        if not isinstance(block, ast.Try) or len(block.body) != 1 or block.finalbody:
            continue
        op = block.body[0]
        if not isinstance(op, (ast.Expr, ast.Return)) or not isinstance(
            op.value, ast.Call
        ):
            continue
        fn = op.value.func
        if not isinstance(fn, ast.Name) and not (
            isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name)
        ):
            continue
        callee = ast.unparse(fn)
        for handler in block.handlers:
            if not handler.type or len(handler.body) != 1:
                continue
            errors = (
                handler.type.elts
                if isinstance(handler.type, ast.Tuple)
                else [handler.type]
            )
            if not errors or not all(
                isinstance(e, (ast.Name, ast.Attribute)) for e in errors
            ):
                continue
            names = [ast.unparse(e) for e in errors]
            action = handler.body[0]
            if (
                isinstance(action, ast.Return)
                and isinstance(action.value, ast.Constant)
                and type(action.value.value) in (bool, int, type(None))
            ):
                value = ast.unparse(action.value)
                outcome = "returns " + value
            elif (
                isinstance(action, ast.Raise)
                and isinstance(action.exc, ast.Call)
                and isinstance(action.exc.func, (ast.Name, ast.Attribute))
            ):
                value = ast.unparse(action.exc.func)
                outcome = "raises " + value
            else:
                continue
            note = f"Call {callee}. On {' or '.join(names)}, the handler {outcome}."
            if isinstance(op, ast.Expr):
                note += " The call result is discarded. Do not assume its type or describe a conversion."
            direct = (
                block is statements[0]
                and len(op.value.args) == 1
                and not op.value.keywords
                and isinstance(op.value.args[0], ast.Name)
                and op.value.args[0].id in params
            )
            if direct:
                note += f" Argument {op.value.args[0].id} is passed directly to {callee} without preparation."
            yield Detail(
                note,
                tuple(re.escape(x.split(".")[-1]) for x in [callee, *names, value]),
                direct_input=direct,
            )


def web_details(source, path):
    from .ecma import parser, field, text, walk

    kind = "tsx" if path.endswith(".tsx") else "ts" if path.endswith("ts") else "js"
    tree = parser(kind).parse(source.encode())
    root = tree.root_node
    if root.has_error or len(root.named_children) != 1:
        return
    node = root.named_children[0]
    node = field(node, "declaration") or node
    if node.type not in (
        "function_declaration",
        "function_expression",
        "arrow_function",
        "method_definition",
    ):
        return
    body = field(node, "body")
    if not body or body.type != "statement_block":
        return
    statements = body.named_children
    for stmt in statements:
        if stmt.type == "throw_statement" and len(statements) == 1:
            for part in walk(stmt):
                if part.type == "template_string":
                    expr = text(part)
                    names = [
                        text(field(n, "function"))
                        for n in walk(part)
                        if n.type == "call_expression"
                    ]
                    literal = expr[1:].split("$")[0].strip().rstrip(":")
                    if literal and len(expr) <= 140 and names:
                        yield Detail(
                            "Give the exact error template "
                            + expr
                            + " and name the function used for interpolation.",
                            tuple(map(re.escape, [literal, *names])),
                            expression=True,
                        )
        if stmt.type == "if_statement" and len(statements) == 1:
            cond = field(stmt, "condition")
            branch = field(stmt, "consequence")
            if not cond or not branch:
                continue
            if branch.type == "statement_block" and len(branch.named_children) == 1:
                branch = branch.named_children[0]
            if branch.type != "throw_statement" or not branch.named_children:
                continue
            constructor = field(branch.named_children[0], "constructor")
            if not constructor or constructor.type != "identifier":
                continue
            error = text(constructor)
            check = text(cond)
            if len(check) > 190 or "/*" in check or "//" in check:
                continue
            for child in walk(branch):
                if child.type == "ternary_expression":
                    invocation = field(child, "consequence")
                    if invocation and invocation.type == "call_expression":
                        fn = text(field(invocation, "function"))
                        if fn.isidentifier() and len(text(child)) <= 120:
                            yield Detail(
                                "Explain when the callback is invoked. Name the exact call in "
                                + text(child),
                                (re.escape(fn) + r"\(",),
                                expression=True,
                            )
            terms = [re.escape(error)]
            if "Number.isInteger(" in check:
                terms.append("integer")
            if "INFINITY" in check.upper():
                terms.append("infinity")
            if re.search(r">\s*0\b", check):
                terms.append(r"positive|greater than (?:zero|0)|>\s*0")
            yield Detail(
                f"Guard {check} throws {error} when true. Explain the entire accepted range together, including sign, type and special values.",
                tuple(terms),
            )
        if stmt.type != "expression_statement" or not stmt.named_children:
            continue
        expr = stmt.named_children[0]
        if (
            expr.type != "call_expression"
            or text(field(expr, "function")) != "Object.defineProperty"
        ):
            continue
        args = field(expr, "arguments").named_children
        if len(args) != 3 or args[0].type != "identifier" or args[1].type != "string":
            continue
        target = text(args[0])
        prop = text(args[1])[1:-1]
        if not prop.isidentifier():
            continue
        if any(
            s.type == "return_statement"
            and s.named_children
            and text(s.named_children[0]) == target
            for s in statements
        ):
            yield Detail(
                f"Object.defineProperty attaches {prop} to {target}. The return expression is {target}. Give its exact name and the property value.",
                (re.escape(target), re.escape(prop), "defineProperty"),
            )


def details(hits):
    if len(hits) != 1:
        return []
    row = hits[0]
    source = row["snippet"]
    if len(source) > 1100:
        return []
    path = row["file"]
    if path.endswith(".py"):
        return list(python_details(source))[:3]
    if re.search(r"\.[cm]?[jt]sx?$", path):
        return list(web_details(source, path))[:3]
    return []


def score(review, lines):
    """Prefer complete, co-located branch descriptions over scattered mentions."""
    joined = " ".join(lines)
    complete = sum(
        any(item.coverage(line) == len(item.terms) for line in lines) for item in review
    )
    return sum(item.coverage(joined) for item in review), complete


def needs_revision(review, lines):
    if not review or not lines:
        return False
    covered, _ = score(review, lines)
    return covered < sum(len(d.terms) for d in review)
