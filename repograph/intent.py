"""Route workspace chat using the indexed revision. Never execute project code."""

import ast
from functools import lru_cache
from pathlib import PurePosixPath
import re

from .chat import is_test, words
from .evidence import Evidence
from .descriptions import introduction, plain, readme

PYTHON = (".py", ".ipynb")
DOCUMENTS = (".pdf", ".csv", ".tsv")
FOREIGN = re.compile(
    r"\b(?:javascript|typescript|java|rust|golang|ruby|php|swift|kotlin|jsx|tsx|js|ts|scala|react|vue|node\.js|csharp)\b"
    r"|\b(?:go|c) (?:code|implementation|source|files?|functions?|package)\b"
    r"|\bc(?:\+\+|#)|\.(?:go|rs|rb|cpp|cs|cjs|mjs|mts|cts|kt|c|h|sql)\b",
    re.I,
)
SCOPE = (
    "I can explain implementations in Python files and Jupyter notebooks. "
    "For other languages I can summarize the README and answer questions about indexed documents."
)
SUBJECT = r"(?:repo(?:sitory)?|project|code\s?base|package|library|application|app|tool|software)"
SUMMARY = re.compile(
    r"\b(?:summari[sz]e|summary|overview|gist|tldr|tl dr|high level|big picture|purpose|intro(?:duction)?|elevator pitch|in a nutshell|quick tour|rundown)\b"
)
DETAIL = re.compile(
    r"\b(?:where|implement\w*|function|method|symbol|class|tests?|dependencies|install\w*|config\w*|run|train\w*|dataset|columns?|rows?|example|accuracy|license|features?|architecture|flow|file|endpoint|why does|trace|fix|compare)\b"
)
LOCATE = re.compile(
    r"\b(?:where|which (?:file|module|notebook|cell|function|class)|locate|find|point me to|show me (?:the )?(?:code|implementation))\b",
    re.I,
)
# Only discard style and audience qualifiers in an overview candidate.
STYLE = set(
    """briefly brief short quick simply simple plain english nutshell easy language
overview summarize summarise summary gist tl dr tldr high level sentence line word beginner
new introduction intro purpose goal application app tool software package library overall
idea built doing solve problem useful meant designed exactly understand help get want need
know say us one two three few just really basically all whole entire big picture concise
readme basic elevator pitch friendly term orient myself start make sense general rundown
2 3 4 5""".split()
)


def normalized(q):
    return " ".join(re.findall(r"[a-z0-9]+", q.lower().replace("what's", "what is")))


def asks_summary(q):
    text = normalized(q)
    if DETAIL.search(text) or re.search(r"\b(?:csv|pdf|ipynb|notebook|tsv)\b", text):
        return False
    if not (
        re.search(r"\b" + SUBJECT + r"\b", text)
        or SUMMARY.search(text)
        or re.search(r"\breadme\b", text)
        or text
        in {
            "explain this",
            "what does this do",
            "what is this about",
            "get me oriented",
        }
    ):
        return False
    return not (words(text) - STYLE) or bool(
        re.search(
            r"^(?:can you |could you |please )?(?:what (?:problem does (?:this|the) "
            + SUBJECT
            + r" solve|is (?:this|the) "
            + SUBJECT
            + r" (?:all )?about)|give me (?:the )?gist of this)(?: please)?$",
            text,
        )
    )


# Language examples describe intents, never facts about a repository.
EXAMPLES = (
    "Give me a quick explanation of what this repository does",
    "What problem is this project trying to solve?",
    "What is the purpose of this software?",
    "I am new here, give me the big picture",
    "Summarize the entire codebase in plain English",
    "Where is a feature implemented?",
    "Explain how the function works",
    "How do I install and run this repository?",
    "What files and dependencies are in the project?",
    "How does authentication work in this app?",
    "What are the model results and dataset statistics?",
    "Show an example of using the library",
)


@lru_cache(maxsize=1)
def prototypes():
    from .search import encoder

    return encoder().encode(
        list(EXAMPLES), normalize_embeddings=True, show_progress_bar=False
    )


def semantic_summary(q):
    """A frozen local encoder can rescue unfamiliar overview phrasing."""
    from .search import encoder

    if DETAIL.search(q.lower()) or len(q) > 180 or re.search(r"\w[._/]\w", q):
        return False
    try:
        scores = prototypes() @ encoder().encode(
            q, normalize_embeddings=True, show_progress_bar=False
        )
        return max(scores[:5]) >= 0.5 and max(scores[:5]) > max(scores[5:]) + 0.08
    except (ImportError, OSError, RuntimeError, ValueError):
        return False


def summary(ev, rows):
    intro = introduction(rows)
    if intro:
        ev.add(plain(intro[3]), intro)
    if not intro:
        for r in rows:
            if r[1].endswith("· markdown") or (
                r[0].endswith(".py")
                and r[2] == 1
                and not is_test(r[0])
                and r[3].lstrip().startswith((chr(34) * 3, chr(39) * 3))
            ):
                ev.add(f"{r[0]} · " + " ".join(r[3].split())[:250], r)
                break
    books = {}
    for r in rows:
        if r[0].lower().endswith(".ipynb") and r[1].endswith("· code"):
            books.setdefault(r[0], r)
    if books:
        chosen = list(books.values())[:5]
        ev.add(
            "Notebook code appears in "
            + ", ".join(PurePosixPath(r[0]).name for r in chosen)
            + ".",
            *chosen,
        )
    if not ev.hits:
        for r in rows:
            if (
                r[1].endswith("· markdown")
                or r[1] == "Table summary"
                or r[0].lower().endswith(".pdf")
            ):
                ev.add(f"{r[0]} · {r[1]} — " + " ".join(r[3].split())[:300], r)
                break
    if ev.hits:
        return ev.result()


def python_view(project):
    """Prevent unrelated implementations from leaking through symbol matching."""
    graph = project.get("graph") or {}
    nodes = [n for n in graph.get("symbols", []) if n["file"].lower().endswith(".py")]
    keys = {n["name"] for n in nodes}
    rows = [
        r
        for r in project["rows"]
        if r[0]
        .lower()
        .endswith(
            PYTHON
            + DOCUMENTS
            + (".md", ".rst", ".txt", ".toml", ".cfg", ".ini", ".yaml", ".yml", ".json")
        )
        or readme(r[0])
    ]
    scoped = dict(graph)
    if "framework" in graph:
        scoped["routes"] = [
            r for r in graph.get("routes", []) if r.get("handler") in keys
        ]
        for key in ("requests", "framework"):
            scoped[key] = [
                r
                for r in graph.get(key, [])
                if r.get("source") in keys and r.get("target") in keys
            ]
    return dict(
        project,
        rows=rows,
        graph=dict(
            scoped,
            symbols=nodes,
            calls=[
                e
                for e in graph.get("calls", [])
                if e["caller"] in keys and e["callee"] in keys
            ],
        ),
    )


def python_target(q):
    # A language mentioned as a peer of Python is not necessarily the target.
    return bool(
        re.search(
            r"\b(?:on (?:the )?python side|python[- ](?:side|implementation|backend|handler)|implemented in python)\b",
            q,
            re.I,
        )
    ) and not re.search(
        r"\b(?:javascript|typescript|js|ts|java|rust|go) (?:implementation|source|code|side|client)\b",
        q,
        re.I,
    )


def scope(ev, project, q):
    text = q.lower()
    rows = project["rows"]
    docs = bool(
        re.search(
            r"\b(?:readme|csv|tsv|pdf|report|dataset|columns?|rows?|notebooks?|ipynb)\b",
            text,
        )
    )
    py = any(r[0].lower().endswith(PYTHON) for r in rows)
    if (
        FOREIGN.search(text)
        and not python_target(q)
        and not re.search(r"\b(?:readme|pdf|report|csv|tsv)\b", text)
    ):
        if asks_summary(FOREIGN.sub("", text)):
            return summary(ev, rows) or ev.result(SCOPE)
        return ev.result(SCOPE)
    if not py and not docs and not rows:
        return ev.result(SCOPE)
    if asks_summary(q) or (
        not DETAIL.search(text)
        and not docs
        and (
            re.search(r"\b" + SUBJECT + r"\b", text)
            or re.search(
                r"\b(?:gist|oriented|pitch|nutshell|big picture|rundown|new here|tl;dr)\b",
                text,
            )
        )
        and len(words(q) - STYLE) <= 4
        and semantic_summary(q)
    ):
        # Leave the full Python walkthrough to the existing generation pipeline.
        if re.search(r"\bhow (?:does|do)\b.*\bwork\b", text) and any(
            r[0].endswith(".py") for r in rows
        ):
            return
        result = summary(ev, rows)
        if result:
            return result
        # No introduction was indexed. Give generation a source-grounded context.
        from .chat import rank, references

        selected = rank(
            rows, "How does this repository work?", calls=project.get("calls", {})
        )
        if selected:
            return "project", list(references(ev.repo, ev.sha, selected[:8]))
    if (
        not py
        and not docs
        and not re.search(r"\b(?:index(?:ed)?|files|inventory)\b", text)
    ):
        if LOCATE.search(text) or re.search(
            r"\b(?:implementation|function|class|method|code|trace|calls?|defined|implemented|algorithm)\b",
            text,
        ):
            return ev.result(SCOPE)
    return None


def code_symbols(row):
    """Avoid treating comments, strings or pasted example output as invocations."""
    import textwrap

    source = textwrap.dedent(row[3])
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        # A module excerpt can end halfway through a function.
        if row[0].endswith(".py"):
            m = re.match(r"(?:async )?(?:def|class)\s+(\w+)", source)
            if m and m[1] == row[1].split(".")[-1]:
                yield 0, m[1], True
        return
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node.lineno - 1, node.name, True
        elif isinstance(node, ast.Call) and isinstance(
            node.func, (ast.Name, ast.Attribute)
        ):
            yield node.lineno - 1, (
                node.func.id if isinstance(node.func, ast.Name) else node.func.attr
            ), False


def locate(ev, rows, query, graph=None, search=None):
    """Distinguish a definition from a use. Preserve cells and exact source lines."""
    if not LOCATE.search(query) or re.search(
        r"\b(?:calls?|caller|impact|tests?|docs?|readme|pdf|report|csv|tsv|dataset|columns?|rows?|route|endpoint|api)\b|\.[a-z_]\w*\b",
        query,
        re.I,
    ):
        return
    terms = words(query) - set(
        "which implemented implementation defined located feature find locate point part notebook cell python module live happen logic responsible contain happen perform performed take place".split()
    )
    if not terms:
        return
    from .planning import role

    candidates = []
    for row in rows:
        path, name, first, body = row
        book = path.lower().endswith(".ipynb")
        if not path.lower().endswith(PYTHON) or book and not name.endswith("· code"):
            continue
        if not terms.issubset(words(body)):
            continue
        lines = body.splitlines()
        for i, symbol, definition in code_symbols(row):
            line = lines[i]
            token = words(symbol)
            if not token or not terms.issubset(token):
                continue
            score = (
                role(path) == "implementation" or book,
                bool(definition),
                len(terms) / len(token),
            )
            hit = row if book else (path, name, first + i, line)
            place = f"cell {first}" if book else f"line {first+i}"
            label = "defines" if definition else "calls"
            candidates.append((score, hit, f"{path} · {place} {label} {symbol}"))
    if graph and not any(c[0][0] and c[0][1] for c in candidates):
        from .discovery import documented, ranked

        result = documented(ev, graph, query) or ranked(
            ev, graph, query, None if any(c[0][0] for c in candidates) else search
        )
        if result:
            return result
    if not candidates:
        return
    best = sorted(candidates, key=lambda c: c[0], reverse=True)
    for score, row, label in best:
        if score != best[0][0] or len(ev.hits) >= 4:
            break
        if label not in {s.rsplit(" [", 1)[0] for s in ev.lines}:
            ev.add(label, row)
    return ev.result()


def related(rows, query):
    """Bounded semantic fallback for cells and prose with no keyword match."""
    from .search import encoder

    candidates = [
        r for r in rows if readme(r[0]) or r[0].lower().endswith(PYTHON + DOCUMENTS)
    ]
    if not candidates or not words(query):
        return []
    # Sample across files instead of sending an entire archive through the model.
    if len(candidates) > 96:
        candidates = [candidates[i * len(candidates) // 96] for i in range(96)]
    try:
        vectors = encoder().encode(
            [query] + [r[0] + " " + r[1] + " " + r[3][:600] for r in candidates],
            normalize_embeddings=True,
            show_progress_bar=False,
            batch_size=16,
        )
        scores = vectors[1:] @ vectors[0]
    except (ImportError, OSError, RuntimeError, ValueError):
        return []
    return [candidates[i] for i in scores.argsort()[::-1][:4] if scores[i] >= 0.46]


def prepare(repo, sha, project, query, search=None):
    ev = Evidence(repo, sha)
    scoped = python_view(project)
    direct = scope(ev, scoped, query)
    if direct:
        return scoped, direct
    rows = scoped["rows"]
    # A named feature present only in another language cannot establish Python behavior.
    from .symbols import resolve

    graph = project.get("graph") or {}
    if graph.get("symbols") and len(graph["symbols"]) != len(
        scoped["graph"]["symbols"]
    ):
        all_nodes = {n["name"]: n for n in graph["symbols"]}
        matches = resolve(query, all_nodes)
        if (
            matches
            and not python_target(query)
            and all(not all_nodes[n]["file"].lower().endswith(".py") for n in matches)
            and not re.search(r"\b(?:readme|pdf|csv|notebook)\b", query, re.I)
        ):
            return scoped, ev.result(SCOPE)
    if re.search(r"\breadme\b", query, re.I) and not re.search(
        r"\b(?:compare|versus|differ|match|notebook|csv|pdf)\b", query, re.I
    ):
        selected = [r for r in rows if readme(r[0])]
        if not selected:
            return scoped, ev.result(
                "I could not find an indexed README in this revision."
            )
        scoped = dict(scoped, rows=selected, graph={}, calls={})
        rows = selected
    if not any(r[0].lower().endswith(PYTHON) for r in rows) and not re.search(
        r"\b(?:csv|tsv|pdf|dataset|report|rows?|columns?|inventory|indexed)\b",
        query,
        re.I,
    ):
        docs = [r for r in rows if readme(r[0])]
        if docs:
            scoped = dict(scoped, rows=docs, graph={}, calls={})
    if re.search(r"\b(?:notebooks?|ipynb)\b", query, re.I) and re.search(
        r"(?i)\b(?:summari[zs]e|overview|list notebooks|what do the notebooks do|explain the notebooks)\b",
        query,
    ):
        books = {}
        for row in rows:
            if not row[0].lower().endswith(".ipynb") or not row[1].endswith("· code"):
                continue
            label = PurePosixPath(row[0]).name
            if ".ipynb" in query.lower() and label.lower() not in query.lower():
                continue
            calls = [symbol for _, symbol, decl in code_symbols(row) if not decl]
            ops = [
                c
                for c in dict.fromkeys(calls)
                if c
                not in {"len", "print", "range", "str", "int", "float", "list", "dict"}
            ]
            priority = sum(
                bool(
                    re.search(
                        r"(?:Classifier|Regression|Scaler|train_test_split|fit|predict|SVC|read_csv)",
                        op,
                    )
                )
                for op in ops
            )
            if row[0] not in books or priority > books[row[0]][0]:
                books[row[0]] = (priority, row, ops)
        for _, row, ops in list(books.values())[:8]:
            ev.add(
                f"{row[0]} · cell {row[2]}"
                + (" mentions " + ", ".join(ops[:6]) if ops else " contains code"),
                row,
            )
        if ev.hits:
            return scoped, ev.result()
    if python_target(query):
        query = FOREIGN.sub(
            "",
            re.sub(r"\b(?:on the python side|python[- ]side)\b", "", query, flags=re.I),
        )
    if not re.search(r"(?i)\.(?:py|ipynb)\b|\b(?:readme|pdf|report)\b|\?\s+\w", query):
        from .evidence import model_inventory

        direct = model_inventory(
            ev,
            [r for r in rows if r[0].endswith(".py") or r[1].endswith("· code")],
            query,
            scoped.get("graph"),
        )
        if direct:
            return scoped, direct
    # Check common preprocessing operations before ranking generic data loaders.
    if (
        LOCATE.search(query)
        and re.search(r"(?i)\b(?:preprocess\w*|one.hot encoding)\b", query)
        and not re.search(
            r"(?i)\.(?:py|ipynb)\b|\b(?:report|pdf|readme|compare|accuracy)\b", query
        )
    ):
        from .evidence import preprocessing

        sources = [r for r in rows if r[0].endswith(".py") or r[1].endswith("· code")]
        steps = preprocessing(ev, sources, query.lower())
        if steps:
            return scoped, steps
    from .focus import focused

    match = focused(ev, scoped.get("graph") or {}, rows, query)
    if not match:
        match = locate(ev, rows, query, scoped.get("graph"), search)
    return scoped, match
