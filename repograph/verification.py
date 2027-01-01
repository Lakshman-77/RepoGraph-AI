"""Independent source checks for each generated sentence, separate from the model."""

import ast
import textwrap
import re
from .claims import supported_claim


def supported_sentence(sentence, hits):
    evidence = "\n".join(
        h["snippet"]
        for h in sorted(hits, key=lambda h: (h["file"], h.get("first_line", 0)))
    )
    if not supported_claim(sentence, evidence):
        return False
    lower = sentence.lower()
    if any(h["file"].endswith(".py") for h in hits) and not check_python(
        sentence, hits
    ):
        return False
    # Changelogs often describe opt-in features, migrations or an earlier release.
    if all(re.search(r"(?i)(changelog|history|release[-_.])", h["file"]) for h in hits):
        return False
    for scope in re.findall(r"(?im)\b(\w+) mode only\b", evidence):
        if scope.lower() not in lower:
            return False
    if re.search(r"(?i)\b(?:by default|defaults? to)\b", sentence) and not re.search(
        r"(?i)\bdefault\w*\b|\w+\s*=\s*[^=]", evidence
    ):
        return False
    # A test of another HTTP method cannot establish behavior for this one.
    for method in re.findall(
        r"\b(?:POST|GET|PATCH|PUT|HEAD|CONNECT|DELETE|OPTIONS)\b", sentence
    ):
        if not re.search(r"\b" + method + r"\b", evidence, re.I):
            if not re.search(r"(?:method|verb)\s*!==?", evidence, re.I):
                return False
    for literal in re.findall(r"\b(?:true|false|null|undefined)\b", lower):
        if literal == "undefined" and implicit_undefined(sentence, hits):
            continue
        if not re.search(r"\b" + literal + r"\b", evidence, re.I) and not guard_literal(
            sentence, evidence, literal
        ):
            return False
    if re.search(r"\b(first|before|after|then|followed by|subsequently)\b", lower):
        # Require actual evidence for order, not just both method declarations.
        if (
            not re.search(
                r"(?i)\b(first|before|after|then|followed by|subsequently)\b", evidence
            )
            and len(re.findall(r"\w+\s*\(", evidence)) < 2
        ):
            return False
        terms = re.findall(r"\b[a-z]+[A-Z]\w*\b", sentence)
        calls = [
            re.search(r"\b" + re.escape(term) + r"\s*\(", evidence)
            for term in dict.fromkeys(terms)
        ]
        calls = [m.start() for m in calls if m]
        if len(calls) > 1 and len({h["file"] for h in hits}) == 1:
            if " after " in lower:
                calls.reverse()
            if calls != sorted(calls):
                return False
    if re.search(r"\b(?:type.matched|named|specific)\b", lower) and "wildcard" in lower:
        # An explicit contract about dispatch order outranks the model draft.
        if re.search(
            r"(?i)(?:wildcard|['\"]\*['\"]).{0,65}\bafter\b.{0,40}(?:type|named|specific)",
            evidence,
        ):
            if re.search(
                r"wildcard.{0,30}(?:first|before)|(?:named|specific).{0,30}after", lower
            ):
                return False
    if re.search(r"\b(?:test case|test shows|test expects)\b", lower):
        if not any(
            re.search(r"(?i)(?:^|[./_-])(?:tests?|spec)(?:[./_-]|$)", h["file"])
            for h in hits
        ):
            return False
    # Keep concrete examples only if the invocation is present with those arguments.
    for call in re.findall(r'\b\w+\((?:["\'][^"\'\n]{1,90}["\']|\d+)\)', sentence):
        if re.sub(r'[\s"\']', "", call) not in re.sub(r'[\s"\']', "", evidence):
            return False
    return True


def guard_literal(sentence, evidence, literal):
    """Only accept an implicit boolean in a flag condition, never as an output."""
    if literal not in ("true", "false"):
        return False
    mentions = list(re.finditer(r"\b" + literal + r"\b", sentence, re.I))
    for mention in mentions:
        before = sentence[: mention.start()]
        flag = re.search(
            r"\b([a-zA-Z_$][\w$]*)`?\s*(?:=+|\bis\b|\bto\b)?\s*`?$", before
        )
        if not flag or flag[1].lower() in ("return", "returns", "is", "to", "default"):
            return False
        name = re.escape(flag[1])
        guard = re.search(r"\bif\s*\(?\s*" + name + r"\s*(?:\)|:)", evidence)
        if not guard:
            return False
        # A boolean controlling an early return cannot also enable what follows.
        block = re.match(
            r"\s*\{?\s*return\s+([\w$.]+)\s*\([^)]*\)\s*;?\s*\}?",
            evidence[guard.end() :],
        )
        if block:
            fn = re.escape(block[1])
            rest = sentence[mention.end() :]
            invokes = re.search(
                r"\b(?:calls?|invokes?|returns?)\s+`?" + fn + r"\b", rest, re.I
            )
            skips = re.search(r"\b(?:skips?|bypasses?|without|does not)\b", rest, re.I)
            if literal == "false" and invokes and not skips:
                return False
            if literal == "true" and (
                skips or re.search(r"\b(?:statusCode|status code)\b", rest, re.I)
            ):
                return False
    return True


def normalize_subscripts(text, hits):
    """Keep real numeric code subscripts distinct from model-generated citations."""

    def convert(m):
        if any(m[0] in h["snippet"] for h in hits):
            return m[1] + "[ " + m[2] + " ]"
        return m[0]

    return re.sub(r"\b([\w.]+)\[(\d+)\]", convert, text)


def implicit_undefined(sentence, hits):
    """A bare JS return immediately after the named call, not an arbitrary fallthrough."""
    if not re.search(r"\breturns? undefined\b", sentence):
        return False
    for call in re.findall(r"\b[\w$.]+\(\)", sentence):
        if any(
            h["file"].endswith((".js", ".ts", ".mjs", ".cjs"))
            and re.search(
                re.escape(call) + r"[;\s]+return[ \t]*(?:;|\n|\})", h["snippet"]
            )
            for h in hits
        ):
            return True
    return False


def immediate_exits(question, hits):
    """Locate direct exits for an already-set property before a later callback."""
    match = re.search(r"\balready\s+(\w+)\b", question, re.I)
    if not match:
        return {}
    from .ecma import EXTS, field, parser, text

    exits = {}
    for hit in hits:
        path = hit["file"]
        if not path.endswith(EXTS) or "first_line" not in hit:
            continue
        kind = (
            "tsx"
            if path.endswith(".tsx")
            else ("ts" if path.endswith((".ts", ".cts", ".mts")) else "js")
        )
        stack = [parser(kind).parse(hit["snippet"].encode()).root_node]
        while stack:
            node = stack.pop()
            if node.type != "if_statement" or node.has_error:
                stack.extend(node.named_children)
                continue
            condition = field(node, "condition")
            # Only a positive property test, including a TypeScript cast.
            prop = condition.named_children[0] if condition.named_children else None
            if not prop or prop.type != "member_expression":
                stack.extend(node.named_children)
                continue
            if text(field(prop, "property")).lower() != match[1].lower():
                stack.extend(node.named_children)
                continue
            block = field(node, "consequence")
            statements = (
                block.named_children if block.type == "statement_block" else [block]
            )
            ops = [s for s in statements if s.type != "comment"]
            if len(ops) == 1 and ops[0].type in ("return_statement", "throw_statement"):
                line = hit["first_line"] + ops[0].start_point.row
                exits[path, line] = text(ops[0])
    return exits


def later_callback(sentence, hits, exits):
    """A callback installed after a direct exit cannot support extra work on that path."""
    if not exits:
        return False
    for hit in hits:
        if "first_line" not in hit:
            continue
        lines = hit["snippet"].splitlines()
        for (path, line), op in exits.items():
            offset = line - hit["first_line"]
            if path != hit["file"] or not 0 <= offset < len(lines):
                continue
            if op not in lines[offset]:
                continue
            suffix = "\n".join(lines[offset + 1 :]).lstrip()
            if not re.match(r"^}\s*[\w$.]+\s*=\s*(?:async\s*)?\([^)]*\)\s*=>", suffix):
                continue
            # Keep a direct explanation of the exit, but require separate evidence
            # for any action attributed to the deferred handler.
            action = r"throws?|raises?" if op.startswith("throw") else r"returns?"
            if "reject(" in op:
                action += r"|rejects?"
            if not re.search(r"\b(?:" + action + r")\b", sentence, re.I):
                return True
            if re.search(r"\b(?:then|also|and|before|after)\b", sentence, re.I):
                return True
    return False


def check_python(sentence, hits):
    """Check explicit exception and literal default claims on production syntax."""
    errors = set(
        re.findall(
            r"(?i:\b(?:raises?|throws?)\s+(?:an? )?)([A-Z]\w*(?:Error|Exception))\b",
            sentence,
        )
    )
    defaults = set(re.findall(r"\b(\w+) defaults? to [`'\"]?([\w./-]+)\b", sentence))
    if not errors and not defaults and "Error" not in sentence:
        return True
    for hit in hits:
        path = hit["file"]
        if not path.endswith(".py") or re.search(
            r"(?:^|/)(?:tests?/|test_|[^/]+_test\.py)", path
        ):
            continue
        try:
            tree = ast.parse(textwrap.dedent(hit["snippet"]))
        except (SyntaxError, ValueError, RecursionError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise):
                name = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
                if isinstance(name, (ast.Name, ast.Attribute)):
                    errors.discard(name.id if isinstance(name, ast.Name) else name.attr)
            if isinstance(node, ast.arguments):
                args = node.posonlyargs + node.args
                pairs = list(zip(args[len(args) - len(node.defaults) :], node.defaults))
                for arg, value in pairs + list(zip(node.kwonlyargs, node.kw_defaults)):
                    if isinstance(value, ast.Constant):
                        defaults.discard((arg.arg, str(value.value)))
            if isinstance(node, ast.ExceptHandler) and isinstance(node.type, ast.Name):
                if (
                    node.type.id in sentence
                    and sum(isinstance(x, ast.Return) for x in ast.walk(node)) > 1
                    and not re.search(
                        r"\b(?:unless|except when|otherwise|empty)\b", sentence, re.I
                    )
                ):
                    return False
    return not errors and not defaults
