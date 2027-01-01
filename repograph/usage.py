"""Read bounded Python examples and observed outcomes without running repository code."""

import ast
from collections import defaultdict
import re
import textwrap

from .chat import words
from .descriptions import readme


def documents(rows):
    """Rejoin adjacent search chunks before looking for examples crossing a boundary."""
    pages = defaultdict(dict)
    for path, _, start, body in rows:
        if readme(path) or (
            path.startswith("docs/") and path.endswith((".md", ".rst"))
        ):
            pages[path].update(enumerate(body.splitlines(), start))
    for path, page in sorted(pages.items(), key=lambda item: not readme(item[0])):
        if page and max(page) <= 50000:
            yield path, [page.get(i, "") for i in range(1, max(page) + 1)]


def examples(lines):
    """Yield zero-based start, executable-looking text and interactive prompt status."""
    end = 0
    for i, line in enumerate(lines):
        if i < end:
            continue
        if line.lstrip().startswith(">>> "):
            end = i
            commands = []
            while end < min(i + 40, len(lines)) and lines[end].strip():
                text = lines[end].lstrip()
                commands.append(text[4:] if text.startswith((">>> ", "... ")) else "")
                end += 1
            yield i, "\n".join(commands), True
            continue
        fence = re.fullmatch(r"```(?:py|python|python3)", line.strip(), re.I)
        if not fence and not re.fullmatch(
            r"\.\. code(?:-block)?:: (?:py|python|python3)", line.strip(), re.I
        ):
            continue
        end = i + 1
        for raw in lines[end : end + 40]:
            if fence and raw.strip().startswith("```"):
                break
            if (
                not fence
                and raw.strip()
                and len(raw) - len(raw.lstrip()) <= len(line) - len(line.lstrip())
            ):
                break
            end += 1
        block = lines[i + 1 : end]
        if any(raw.lstrip().startswith(">>> ") for raw in block):
            # Let the prompt parser handle transcripts inside code directives.
            end = i + 1
            continue
        yield i + 1, textwrap.dedent("\n".join(block)), False


def terms(text):
    # The search tokenizer strips a trailing s, including on verbs like "compress".
    tokens = words(text)
    if re.search(r"\bcompress(?:ion)?\b", text, re.I):
        tokens -= {"compres", "compression"}
        tokens.add("compress")
    return tokens


def action_matches(verb, requested):
    """Match a method name against the base verb or its present participle."""
    return bool({verb, verb.removesuffix("e") + "ing", verb + "ing"} & requested)


def command_slice(statements, index):
    """Include only local bindings used by the call, in their original order."""
    chosen = []
    needed = set()
    for stmt in reversed(statements[: index + 1]):
        bound = {
            n.id
            for n in ast.walk(stmt)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
        }
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            bound = {n.asname or n.name.split(".")[0] for n in stmt.names}
        if stmt is not statements[index] and not bound & needed:
            continue
        if not isinstance(stmt, (ast.Import, ast.ImportFrom, ast.Assign, ast.Expr)):
            return []
        needed -= bound
        needed.update(
            n.id
            for n in ast.walk(stmt)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
        )
        chosen.append(stmt)
    if needed - {
        "print",
        "str",
        "bytes",
        "list",
        "dict",
        "tuple",
        "len",
        "range",
        "repr",
    }:
        return []
    return chosen[::-1]


def observed_error(lines, offset, call, before, after):
    """Require the same receiver, ordered calls and a traceback immediately after the second."""
    if not isinstance(call.func, ast.Attribute) or not isinstance(
        call.func.value, ast.Name
    ):
        return
    receiver = call.func.value.id
    pos = offset + call.end_lineno
    if pos >= len(lines) or not lines[pos].strip().startswith("Traceback ("):
        return
    for end in range(pos + 1, min(pos + 17, len(lines))):
        error = lines[end].strip()
        if error.startswith(">>>"):
            return
        if re.match(r"^[\w.]+(?:Error|Exception):", error):
            break
    else:
        return
    for start in range(pos - 2, max(offset - 1, pos - 16), -1):
        text = lines[start].strip()
        if not text.startswith(">>>"):
            continue
        prior = re.fullmatch(
            r">>> " + re.escape(receiver) + r"\.(\w+)\(([^()]*)\)", text
        )
        if (
            prior
            and action_matches(prior[1], before)
            and action_matches(call.func.attr, after)
            and len(before) == len(after) == 1
        ):
            return (
                start,
                end,
                f"After {text[4:]}, the documented call {ast.unparse(call)} raises {error}",
            )
        if re.search(r"\b" + re.escape(receiver) + r"\s*(?:=|\.\w+\()", text):
            return


def usage(ev, rows, query):
    query = query.lower()
    behavior = re.search(r"\b(?:what happens|what if|can i)\b.*\bafter\b", query)
    if not behavior and not re.search(
        r"\b(?:how (?:do i|can i|to|would i)|show (?:me )?(?:an? )?example)\b", query
    ):
        return
    wanted = terms(query) - {"python", "usage", "example", "item", "after"}
    if not wanted or len(wanted) > 7:
        return
    if behavior:
        operation, state = re.split(r"\bafter\b", query, 1)
        before, after = wanted & terms(state), wanted & terms(operation)
    best = None
    for path, lines in documents(rows):
        setup = None
        for offset, source, interactive in examples(lines):
            if len(source) > 4000:
                continue
            try:
                statements = ast.parse(source).body
            except (SyntaxError, RecursionError, ValueError):
                continue
            # A REPL tutorial may introduce a single instance in a separate setup block.
            if (
                interactive
                and len(statements) == 2
                and isinstance(statements[0], (ast.Import, ast.ImportFrom))
                and isinstance(statements[1], ast.Assign)
                and isinstance(statements[1].value, ast.Call)
                and not statements[1].value.args
                and not statements[1].value.keywords
            ):
                setup = (statements, offset)
            for i, stmt in enumerate(statements):
                if not isinstance(stmt, (ast.Expr, ast.Assign)) or not isinstance(
                    stmt.value, ast.Call
                ):
                    continue
                call = stmt.value
                if behavior:
                    error = interactive and observed_error(
                        lines, offset, call, before, after
                    )
                    if error:
                        a, b, description = error
                        ev.add(
                            description,
                            (path, path, a + 1, "\n".join(lines[a : b + 1])),
                        )
                        return ev.result()
                    continue
                if (
                    interactive
                    and offset + stmt.end_lineno < len(lines)
                    and lines[offset + stmt.end_lineno].strip().startswith("Traceback")
                ):
                    continue
                action = terms(ast.unparse(call.func).lower()) | terms(
                    ast.unparse(call.func)
                )
                match = wanted
                constructor = wanted & {"create", "construct", "instantiate"}
                if constructor:
                    match = wanted - constructor
                    requested = re.search(
                        r"\b(?:create|construct|instantiate) (?:an? )?([a-z][\w]*)",
                        query,
                    )
                    if (
                        requested
                        and requested[1] in match
                        and requested[1]
                        != ast.unparse(call.func).split(".")[-1].lower()
                    ):
                        continue
                if "pluralize" in match:
                    match = match - {"pluralize"} | {"plural"}
                # Only interpret encoding as compression when the documentation establishes that context.
                if (
                    "compress" in wanted
                    and "encode" in action
                    and re.search(
                        r"(?i)\bcompression\b",
                        "\n".join(lines[max(0, offset - 25) : offset]),
                    )
                ):
                    match = wanted - {"compress"} | {"encode"}
                if not action & match:
                    continue
                selected = command_slice(statements, i)
                extra = []
                prefix = []
                if (
                    not selected
                    and interactive
                    and setup
                    and 0 < offset - setup[1] <= 180
                    and isinstance(call.func, ast.Attribute)
                    and isinstance(call.func.value, ast.Name)
                ):
                    prior, base = setup
                    receiver = call.func.value.id
                    block_start = base + prior[1].end_lineno
                    if not any(
                        re.search(r"\b" + re.escape(receiver) + r"\s*=", line)
                        for line in lines[block_start : offset + stmt.lineno - 1]
                    ):
                        combined = command_slice(prior + statements, i + len(prior))
                        if combined[:2] == prior:
                            extra = [
                                (
                                    path,
                                    path,
                                    base + prior[0].lineno,
                                    "\n".join(
                                        lines[base + prior[0].lineno - 1 : block_start]
                                    ),
                                )
                            ]
                            selected = combined[2:]
                            prefix = prior
                code = "\n".join(ast.unparse(s) for s in prefix + selected)
                if (
                    not selected
                    or len(code) > 520
                    or not match <= (terms(code) | terms(code.lower()))
                ):
                    continue
                a, b = offset + selected[0].lineno - 1, offset + stmt.end_lineno
                if interactive and any("Traceback (" in line for line in lines[a:b]):
                    continue
                imported = isinstance(selected[0], (ast.Import, ast.ImportFrom))
                score = (len(action & match), imported, readme(path), -len(selected))
                if best is None or score > best[0]:
                    best = (
                        score,
                        code,
                        (path, path, a + 1, "\n".join(lines[a:b])),
                        ast.unparse(call),
                        extra,
                    )
    if best:
        _, code, row, call, extra = best
        ev.add(
            f"{row[0]} uses {call}. These statements are extracted from that example.",
            *extra,
            row,
        )
        ev.lines.append("Python example")
        ev.lines.extend("    " + line for line in code.splitlines())
        return ev.result()


def guarded_call(ev, functions, query):
    """Explain a uniquely named function's state check or explicit early exit."""
    query = query.lower()
    repeated = re.search(r"\b(twice|again|multiple times|repeatedly)\b", query)
    locator = re.search(
        r"^where is ([a-z_]\w*\.[a-z_]\w*) (?:implemented|defined)\b", query
    )
    if (
        not locator
        and not repeated
        and not re.search(r"\b(what happens|what if|when does|what does|does)\b", query)
    ):
        return
    candidates = [
        (p, n, s, ls)
        for p, n, s, ls in functions
        if len(n.split(".")[-1]) > 1
        and any(line.lstrip().startswith("def ") for line in ls[:4])
        and (
            n.lower() == locator[1]
            if locator
            else re.search(r"\b" + re.escape(n.split(".")[-1]) + r"\b", query, re.I)
        )
    ]
    if len(candidates) != 1:
        return
    path, name, start, lines = candidates[0]
    try:
        definitions = ast.parse(textwrap.dedent("\n".join(lines))).body
    except (ValueError, SyntaxError, IndexError, RecursionError):
        return
    concrete = [
        node
        for node in definitions
        if isinstance(node, ast.FunctionDef)
        and node.name == name.split(".")[-1]
        and not (
            len(node.body) == 1
            and isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)
            and node.body[0].value.value is Ellipsis
        )
    ]
    if len(concrete) != 1:
        return
    fn = concrete[0]
    if locator:
        if len(definitions) < 2:
            return
        line = start + fn.lineno - 1
        ev.add(
            f"{name} is implemented in {path} at line {line}.",
            (path, name, line, lines[fn.lineno - 1]),
        )
        return ev.result()

    def span(node):
        return (
            path,
            name,
            start + node.lineno - 1,
            "\n".join(lines[node.lineno - 1 : node.end_lineno]),
        )

    if not repeated:
        documented = documented_exit(ev, fn, name, query, path, start, lines)
        if documented or query.startswith(("what does ", "does ")):
            return documented
        return early_exit(ev, fn, name, query, span)

    globals_ = {
        key for stmt in fn.body if isinstance(stmt, ast.Global) for key in stmt.names
    }
    for i, guard in enumerate(fn.body):
        if (
            not isinstance(guard, ast.If)
            or len(guard.body) != 1
            or not isinstance(guard.body[0], (ast.Return, ast.Raise))
            or guard.orelse
        ):
            continue
        key = ast.unparse(guard.test)
        if key not in globals_ and not re.fullmatch(r"self\.\w+", key):
            continue
        for stmt in fn.body[i + 1 :]:
            if (
                isinstance(stmt, ast.Assign)
                and isinstance(stmt.value, ast.Constant)
                and stmt.value.value is True
                and any(ast.unparse(t) == key for t in stmt.targets)
            ):

                exit_stmt = guard.body[0]
                if isinstance(exit_stmt, ast.Raise):
                    if exit_stmt.exc is None:
                        continue
                    outcome = "raises " + ast.unparse(exit_stmt.exc)
                elif exit_stmt.value is None:
                    outcome = "returns immediately"
                else:
                    outcome = "returns " + ast.unparse(exit_stmt.value)
                ev.add(
                    f"{name} sets {key} to True. If that flag is still set when the next call reaches the check, it {outcome} and skips the remaining work.",
                    span(guard),
                    span(stmt),
                )
                return ev.result()


def early_exit(ev, fn, name, query, span):
    """Report a direct guard, never infer behavior from a nested conditional."""
    candidates = []
    for stmt in fn.body:
        if not isinstance(stmt, ast.If) or len(stmt.body) != 1:
            continue
        exit_stmt = stmt.body[0]
        if isinstance(exit_stmt, ast.Raise) and exit_stmt.exc:
            outcome = "raises " + ast.unparse(exit_stmt.exc)
        elif isinstance(exit_stmt, ast.Return):
            outcome = "returns " + (
                ast.unparse(exit_stmt.value) if exit_stmt.value else "None"
            )
        else:
            continue
        condition = ast.unparse(stmt.test)
        if (
            len(condition) + len(outcome) > 240
            or exit_stmt.end_lineno - stmt.lineno > 10
        ):
            continue
        specific = (
            terms(query)
            - terms(name)
            - {
                "call",
                "return",
                "raise",
                "error",
                "when",
                "input",
                "argument",
                "has",
                "get",
                "gets",
            }
        )
        concepts = terms(condition + " " + outcome)
        if isinstance(stmt.test, ast.UnaryOp) and isinstance(stmt.test.op, ast.Not):
            concepts.add("empty")
        if not specific or not specific <= concepts:
            continue
        row = span(stmt)
        body = "\n".join(row[3].splitlines()[: exit_stmt.end_lineno - stmt.lineno + 1])
        candidates.append(
            (f"In {name}, if {condition}, the function {outcome}.", (*row[:3], body))
        )
    if len(candidates) == 1:
        ev.add(*candidates[0])
        return ev.result()


def documented_exit(ev, fn, name, query, path, start, lines):
    """Match a condition and outcome from the named callable's own docstring."""
    if not ast.get_docstring(fn):
        return
    doc = fn.body[0]
    body = "\n".join(lines[doc.lineno - 1 : doc.end_lineno])
    question = re.sub(r"\b" + re.escape(fn.name.lower()) + r"\b", "", query)
    required = terms(question) - {
        "pass",
        "passed",
        "already",
        "word",
        "return",
        "argument",
        "input",
    }
    if not required:
        return
    matches = []
    for m in re.finditer(r"(?m)^[^\n]+(?:\n[^\n]+)*", body):
        paragraph = m[0].strip().strip(chr(34) + chr(39))
        text = " ".join(paragraph.split())
        if not text or len(text) > 340 or ">>>" in text:
            continue
        if re.search(r"\b(if|when)\b", query) and not re.search(
            r"(?i)\b(if|when|unless)\b", text
        ):
            continue
        if (
            "already" in question
            and "when" not in text.lower()
            and "already" not in text.lower()
        ):
            continue
        tokens = terms(text)
        replace = re.search(r"(?i)returns? a new (\w+)", text)
        if replace and required & {"modify", "mutate", "original"}:
            tokens |= {"modify", "mutate", "original"}
        if "not a member" in text or "not in " in text:
            tokens.add("missing")
        if required <= tokens and re.search(
            r"(?i)\b(returns?|raises?|clear|fail|ignore|remove)\b", text
        ):
            row = (
                path,
                name,
                start + doc.lineno - 1 + body[: m.start()].count("\n"),
                m[0],
            )
            matches.append((f"{name} documents this behavior. {text}", row))
    if len(matches) == 1:
        ev.add(*matches[0])
        return ev.result()
