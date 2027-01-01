"""Plan independent evidence needs and retrieve a small, diverse context."""

from dataclasses import dataclass
from collections import defaultdict
from pathlib import PurePosixPath
import re
from .chat import words, is_test

CODE = {".py", ".js", ".ts", ".tsx", ".mjs", ".jsx", ".cjs", ".mts", ".cts"}
GENERIC = set(
    "behavior implementation return output example value called result first second step error input false true default option change when happen explain difference compare between package library project argument using".split()
)


@dataclass(frozen=True)
class Plan:
    question: str
    tasks: tuple
    anchors: tuple
    terms: frozenset
    symbols: tuple


def plan_query(question, graph):
    q = question.lower()
    tasks = []
    for task, pattern in [
        ("compare", r"\b(compare|differ\w*|versus|vs|distinguish)\b"),
        ("locate", r"\b(defined|declared|located|implemented|definition of)\b"),
        ("example", r"\b(example|use case|getting started|how (?:can|do) i use)\b"),
        ("order", r"\b(first|before|after|order|sequence|interact|last|precedence)\b"),
        (
            "trace",
            r"\b(trace|follow|flow|pipeline|dispatch|interact|produced|steps?|middleware use|library use)\b",
        ),
        (
            "branches",
            r"\b(if|when|unless|without|empty|otherwise|false|true|missing|invalid|fails?|omitted)\b",
        ),
        ("errors", r"\b(?:exception|errors?|throw\w*|raise\w*|catch|failure)\b"),
        ("return", r"\b(?:returns?|receive|output|result)\b"),
    ]:
        if re.search(pattern, q):
            tasks.append(task)
    tokens = re.findall(r"[A-Za-z_$][\w$]*(?:\.[\w$]+)*", question)
    terms = words(question) - GENERIC
    aliases = defaultdict(list)
    for n in graph.get("symbols", []):
        if is_test(n["file"]) or re.search(
            r"(^|/)(examples?|fixtures?|benchmarks?|tools|scripts/test)/", n["file"]
        ):
            continue
        parts = n["name"].split(".")
        for j in range(1, min(4, len(parts)) + 1):
            aliases[".".join(parts[-j:])].append(n["name"])
    anchors = []
    symbols = []
    for token in tokens:
        if not words(token) or token.lower() in GENERIC:
            continue
        if token in aliases and (
            len(token) > 2
            or re.search(
                r"\b(?:call|method|function) " + re.escape(token) + r"\b", question
            )
        ):
            if len(aliases[token]) <= 5:
                symbols.extend(aliases[token])
                anchors.append(token)
        elif re.search(r"[_.$]|[a-z][A-Z]|^[A-Z]{2,}", token) or re.search(
            r"\b(?:call|method|function|flag|option) " + re.escape(token) + r"\b",
            question,
        ):
            anchors.append(token)
    if "compare" in tasks and len([a for a in anchors if a[:1].isupper()]) >= 2:
        symbols = [s for s in symbols if s.split(".")[-1][:1].isupper()]
    extra = re.findall(
        r"(?i)\b(?:how does|if|when|call|using|use the|does throwing) (?:the )?([a-zA-Z_]\w*)",
        question,
    )
    for token in extra:
        if words(token) and token.lower() not in GENERIC and len(token) >= 3:
            anchors.append(token)
    if "listener" in terms:
        terms.add("handler")
    return Plan(
        question,
        tuple(tasks),
        tuple(dict.fromkeys(anchors))[:6],
        frozenset(terms),
        tuple(dict.fromkeys(symbols))[:8],
    )


def role(path):
    if re.search(
        r"(?i)(?:^|/)(?:benchmarks?|bench|perf|fixtures?|examples?|__mocks__|vendor|dist|build)/",
        path,
    ):
        return "reference"
    if ".test-" in path:
        return "test"
    if path.endswith((".d.ts", ".d.mts", ".d.cts")):
        return "documentation"
    if is_test(path) or re.search(
        r"(_test\.|/tests?/|__tests__/|(?:^|/)test[-_])", path
    ):
        return "test"
    if PurePosixPath(path).suffix.lower() in CODE:
        return (
            "reference"
            if re.search(r"(^|/)(examples?|fixtures?|benchmarks?|tools)/", path)
            else "implementation"
        )
    if re.search(r"(?i)(changelog|history|release|agents\.md|contributing)", path):
        return "history"
    if path.lower().endswith((".md", ".rst", ".txt")):
        return "documentation"
    return "other"


def retrieve_plan(plan, project):
    """Rank by exact identifier, role and branch coverage, then expand resolved edges."""
    graph = project.get("graph", {})
    nodes = {s["name"]: s for s in graph.get("symbols", [])}
    targets = [nodes[k] for k in plan.symbols]
    related = {
        e["callee"] for e in graph.get("calls", []) if e["caller"] in plan.symbols
    }
    neighbours = [nodes[k] for k in sorted(related) if k in nodes][:20]
    groups = defaultdict(list)
    patterns = [
        re.compile(r"(?<![\w$])" + re.escape(a.split(".")[-1]) + r"(?![\w$])")
        for a in plan.anchors
    ]
    conditional = (
        re.compile(
            r"(?i)\b(?:if|elif)\s*\(?\s*(?:\w+\.)?(?:"
            + "|".join(re.escape(a) for a in plan.anchors)
            + r")\b"
        )
        if plan.anchors
        else None
    )
    calls = [re.compile(r"\b" + re.escape(a) + r"\s*\(") for a in plan.anchors]
    for row in project["rows"]:
        path, name, first, text = row
        kind = role(path)
        if kind not in ("test", "implementation", "documentation"):
            continue
        end = first + text.count("\n")
        exact = sum(bool(p.search(text)) for p in patterns)
        focus = any(
            n["file"] == path and first <= n["end"] and n["line"] <= end
            for n in targets
        )
        neighbor = any(
            n["file"] == path and first <= n["end"] and n["line"] <= end
            for n in neighbours
        )
        overlap = words(text) & plan.terms
        if any(
            x in plan.anchors
            for x in ("POST", "GET", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS")
        ) and re.search(r"\.method\b", text):
            exact += 1
        if (
            "order" in plan.tasks
            and "wildcard" in plan.terms
            and re.search(r"wildcard|['\"]\*['\"]", text, re.I)
        ):
            exact += 1
        if not (exact or focus or neighbor or len(overlap) >= 2):
            continue
        score = 10 * exact + 4 * focus + 3 * neighbor + 3 * len(overlap)
        if "branches" in plan.tasks and re.search(
            r"\b(if|else|switch|case|unless)\b", text
        ):
            score += 4
        if "errors" in plan.tasks and re.search(
            r"\b(raise|throw|catch|except)\b", text
        ):
            score += 5
        if "return" in plan.tasks and re.search(r"\b(return|yield)\b", text):
            score += 3
        if "order" in plan.tasks and re.search(
            r"\b(after|before|first|then|order)\b", text, re.I
        ):
            score += 3
        if conditional and conditional.search(text):
            score += 9
        if kind == "implementation" and any(c.search(text) for c in calls):
            score += 20
        if re.search(r"(^|/)(dist|build|vendor)/", path):
            continue
        groups[kind].append((score, exact, neighbor, row))
    for group in groups.values():
        group.sort(key=lambda x: -x[0])
    selected = []
    code = groups["implementation"]

    def take(row):
        if row not in selected:
            selected.append(row)

    for _, _, _, row in code[:2]:
        take(row)
    if "order" in plan.tasks:
        # Definitions and comments often end in the preceding section.
        for r in selected[:]:
            before = next(
                (
                    s
                    for s in project["rows"]
                    if s[0] == r[0] and s[2] + s[3].count("\n") + 1 == r[2]
                ),
                None,
            )
            if before and re.search(r"(?i)\b(?:before|after|first|last)\b", before[3]):
                take(before)
    for pattern in patterns:
        if len(selected) >= 4:
            break
        match = next((r for _, _, _, r in code if pattern.search(r[3])), None)
        if match:
            take(match)
    for _, _, neighbor, row in code:
        if neighbor and len(selected) < 4:
            take(row)
    if "trace" in plan.tasks and len(selected) < 4:
        for _, _, _, r in code[2:]:
            if len(selected) >= 4:
                break
            if not any(t[0] == r[0] and t[2] == r[2] for t in selected):
                take(r)
    for kind in ("test", "documentation"):
        if groups[kind]:
            take(groups[kind][0][-1])
    return selected, groups
