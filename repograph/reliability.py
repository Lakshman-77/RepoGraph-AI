"""Conservative checks for explanations and explicit gaps in an answer."""

import ast
import re
import textwrap

DEPENDENT = re.compile(
    r"(?i)^(?:otherwise|else|instead|in that case|if so|if not|then|therefore|as a result|remaining,|or\b|and\b|which\b)"
)
NEGATED = re.compile(
    r"\b(?:does not|will not|cannot|can't|doesn't|won't|never|without)\s+(?:throw|raise|return|retry|call|invoke|run|fail|raising|throwing)\w*\b",
    re.I,
)


def consistent(sentence, hits):
    """Reject high-risk generalizations and conflicting branch outcomes."""
    claim = sentence.lower().replace("`", "")
    if not outcome_supported(claim, hits):
        return False
    source = "\n".join(h["snippet"] for h in hits).lower()
    if re.search(
        r"\b(?:all|every|any) (?:\w+ ){0,2}(responses?|requests?|inputs?|errors?|cases?|failures?|files?)\b",
        claim,
    ):
        # Example comments and a single guarded action cannot prove universality.
        if not any(
            claim.rstrip(".") in h["snippet"].lower()
            and not re.search(
                r"\b(?:unless|except|skip|only if|threshold)\b", h["snippet"], re.I
            )
            for h in hits
            if h["file"].lower().endswith((".md", ".rst"))
        ):
            return False
    skip = re.search(r"\bwithout calling (?:\w+\.)*(\w+)", claim)
    exit_before_call = False
    if skip:
        for hit in hits:
            code = hit["snippet"].lower()
            branch = re.search(
                r"\bif\s*\(([^{};]+)\)\s*\{\s*(?:throw|return)\s+([\w.]+);?\s*\}", code
            )
            if not branch:
                continue
            terms = re.findall(r"\b[a-z_$][\w$]*\b", branch[1])
            if (
                terms
                and all(t in claim for t in terms)
                and branch[2] in claim
                and re.search(
                    r"\b" + re.escape(skip[1]) + r"\s*\(", code[branch.end() :]
                )
                and not re.search(
                    r"\b" + re.escape(skip[1]) + r"\s*\(", code[: branch.start()]
                )
            ):
                exit_before_call = True
    if (
        NEGATED.search(claim)
        and claim.rstrip(".") not in source
        and not exit_before_call
    ):
        # A positive exit in a different branch cannot prove absence here.
        if not re.search(
            r"\b(?:does not|never|without|won't|cannot)\b", source
        ) or re.search(r"\b(?:throw|raise)\b", source):
            return False
    if re.search(
        r"\b(?:only if|only when|as a fallback|if no|if there are no)\b", claim
    ):
        if not re.search(
            r"\b(?:only if|only when|fallback|else|if no|unless)\b|if\s*\(?!", source
        ):
            return False
    if re.search(
        r"\b(?:retries|retry|another attempt)\b", claim
    ) and not NEGATED.search(claim):
        for exc in re.findall(r"\b\w+Error\b", sentence):
            if re.search(
                r"(?:instanceof|except)\s+"
                + re.escape(exc.lower())
                + r"\b[^{}]{0,70}\{?\s*(?:throw|raise)\b",
                source,
            ) and re.search(
                r"\b(?:triggers?|causes?|starts?|will retry|retries)\b", claim
            ):
                return False
    return True


def literal(node):
    if isinstance(node, ast.Constant) and type(node.value) in (
        bool,
        int,
        float,
        str,
        type(None),
    ):
        return repr(node.value)


def exits(hit):
    """Prove both exits of a small two-way definition, without evaluating it."""
    source = textwrap.dedent(hit["snippet"])
    if hit["file"].endswith(".py"):
        try:
            tree = ast.parse(source)
        except (SyntaxError, ValueError, RecursionError):
            return
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            return
        fn = tree.body[0]
        body = fn.body
        if fn.decorator_list or not body or not isinstance(body[0], ast.If):
            return
        gate = body[0]
        if gate.orelse and len(body) > 1:
            return
        other = gate.orelse or body[1:]
        if len(gate.body) != 1 or len(other) != 1:
            return
        if not isinstance(gate.test, ast.Name) and not (
            isinstance(gate.test, ast.UnaryOp)
            and isinstance(gate.test.op, ast.Not)
            and isinstance(gate.test.operand, ast.Name)
        ):
            return

        def outcome(n):
            if isinstance(n, ast.Return) and literal(n.value) is not None:
                return "returns " + literal(n.value)
            if (
                isinstance(n, ast.Raise)
                and isinstance(n.exc, ast.Call)
                and isinstance(n.exc.func, ast.Name)
            ):
                return "raises " + n.exc.func.id

        return fn.name, ast.unparse(gate.test), outcome(gate.body[0]), outcome(other[0])
    if not hit["file"].endswith((".ts", ".js", ".mjs", ".cjs")):
        return
    from .ecma import parser, field, text

    root = (
        parser("ts" if hit["file"].endswith(".ts") else "js")
        .parse(source.encode())
        .root_node
    )
    if root.has_error or len(root.named_children) != 1:
        return
    fn = root.named_children[0]
    if fn.type == "export_statement":
        fn = field(fn, "declaration")
    if (
        not fn
        or fn.type != "function_declaration"
        or re.search(r"\basync\b", text(fn).split("(")[0])
    ):
        return
    body = field(fn, "body").named_children
    if (
        len(body) != 2
        or body[0].type != "if_statement"
        or field(body[0], "alternative")
    ):
        return
    cond = text(field(body[0], "condition"))
    if not re.fullmatch(r"\(\s*!?\s*[a-zA-Z_$][\w$]*\s*\)", cond):
        return

    def outcome(n):
        if n.type == "statement_block" and len(n.named_children) == 1:
            n = n.named_children[0]
        if (
            n.type == "return_statement"
            and len(n.named_children) == 1
            and n.named_children[0].type
            in ("true", "false", "null", "number", "string")
        ):
            return "returns " + text(n.named_children[0])
        if n.type == "throw_statement":
            m = re.match(r"throw new (\w+Error|Error)\(", text(n))
            if m:
                return "throws " + m[1]

    return (
        text(field(fn, "name")),
        cond,
        outcome(field(body[0], "consequence")),
        outcome(body[1]),
    )


def proven_answer(question, hits):
    if not re.search(
        r"(?i)\b(return\w*|throws?|raises?|if|when|otherwise|empty)\b", question
    ):
        return
    found = {}
    from .planning import role

    for hit in hits[:8]:
        if role(hit["file"]) != "implementation":
            continue
        fact = exits(hit)
        if (
            fact
            and all(fact)
            and re.search(r"\b" + re.escape(fact[0]) + r"\b", question)
        ):
            found[(hit["file"], hit["first_line"])] = (fact, hit)
    if len(found) == 1:
        (name, condition, a, b), hit = next(iter(found.values()))
        return f"If {condition}, {name} {a}. Otherwise it {b}. [1]", hit


def gaps(query, answer):
    """Surface missing deliverables without treating word overlap as proof."""
    needs = [
        (
            r"\b(?:example|sample usage)\b",
            r"\w+\s*\(|>>>|\b(?:npm|pip|curl)\s",
            "a usage example",
        ),
        (
            r"\b(?:its result|expected output|what (?:does|will) .{1,40} return|what is returned)\b",
            r"\b(?:returns?|outputs?|results?|yields?)\b|=>|>>>|//|# ",
            "the result",
        ),
        (
            r"\b(?:which|what) (?:exception|error)\b",
            r"\b\w*(?:error|exception)\b|\b(?:raise|throw)s?\b",
            "the error",
        ),
        (
            r"\b(?:runs? first|happens first|in what order|which .{1,30} first)\b",
            r"\b(?:first|before|after|then|order)\b|→",
            "the execution order",
        ),
        (
            r"\b(?:where .{0,65}(?:defined|implemented|located)|which file)\b",
            r"\.(?:py|js|ts|tsx|jsx|mjs|md|json|ipynb)\b",
            "the source location",
        ),
    ]
    missing = [
        label
        for want, proof, label in needs
        if re.search(want, query, re.I) and not re.search(proof, answer, re.I)
    ]
    if re.search(r"(?i)\b(?:compare|difference|versus|vs)\b", query):
        pair = re.search(
            r"(?i)\b(?:between|compare)\s+`?([\w.]+)`?\s+(?:and|with|versus|vs)\s+`?([\w.]+)",
            query,
        )
        if pair and not all(
            re.search(r"\b" + re.escape(term.rstrip(".")) + r"\b", answer, re.I)
            for term in pair.groups()
        ):
            missing.append("both sides of the comparison")
    return missing


def combine(parts):
    """Merge independently resolved answers and rebase local citation indices."""
    hits = []
    lines = []
    for question, ctx in parts:
        result = ctx[2]
        local = {}
        for i, hit in enumerate(result["results"], 1):
            if hit not in hits:
                hits.append(hit)
            local[i] = hits.index(hit) + 1
        rendered = re.sub(
            r"\[(\d+)\]",
            lambda m: f"[{local[int(m[1])]}]" if int(m[1]) in local else m[0],
            result["answer"],
        )
        lines.append(rendered)
    return (
        "resolved",
        hits,
        dict(
            strategy="repository evidence" if hits else "insufficient evidence",
            tools=["Independent question checks"],
            answer="\n".join(lines),
            results=hits,
            citations=[h["url"] for h in hits],
        ),
    )


def outcome_supported(claim, hits):
    """Demand local evidence for error transfers and guarded numeric defaults."""
    returns_error = re.search(
        r"\breturn(?:s|ing)? (?:the |an? )?(?:(?:last|raised|caught|original|new) )*"
        r"(?:exception|error)\b(?! (?:message|code|status|name|type))",
        claim,
    )
    catches = re.search(r"\b(?:catching|caught|catches)\b", claim)
    rethrows = re.search(r"\bre-?throw(?:s|n|ing)?\b|\bre-?rais(?:es|ed|ing)\b", claim)
    default = re.search(
        r"\bif ([\w.]+) is (?:not set|missing|absent|undefined|unset)\b"
        r".{0,60}?\bdefaults? to (\d+)\b",
        claim,
    )
    if not (returns_error or catches or rethrows or default):
        return True
    for hit in hits:
        raw = hit["snippet"]
        if hit["file"].endswith((".md", ".rst", ".txt")):
            if claim.rstrip(".") in raw.lower():
                return True
            continue
        # An example comment or an unrelated throw in another hit is not proof.
        code = re.sub(r"(?m)^\s*(?://|#|\*).*?$", "", raw)
        if returns_error and not re.search(
            r"\breturn[ \t]+(?:new\s+)?(?:e|err|exc|exception|error|\w*(?:Error|Exception))\b",
            code,
        ):
            continue
        if catches and not re.search(r"\bcatch\s*[({]|\bexcept\b", code):
            continue
        if rethrows:
            if not re.search(r"\b(?:catch|except)\b[\s\S]*?\b(?:throw|raise)\b", code):
                continue
            if re.search(
                r"\b(?:specific|custom|new) message\b", claim
            ) and not re.search(
                r"\b(?:throw|raise)\s+(?:new )?[\w.]+\(\s*[^)\s]|\.message\s*=(?!=)",
                code,
            ):
                continue
        if default:
            key, value = re.escape(default[1]), default[2]
            guard = (
                rf"(?:\b(?:if|elif)\s*\(?\s*(?:!|not\s+){key}\b|"
                rf"\b{key}\s*(?:==?=?|is)\s*(?:null|undefined|none)\b)"
            )
            if not re.search(
                guard + rf"\s*[):{{\s]*[\w.]+\s*=\s*{value}\b|"
                rf"\b{key}\s*(?:\?\?|\|\||or\b)\s*{value}\b",
                code.lower(),
            ):
                continue
        return True
    return False
