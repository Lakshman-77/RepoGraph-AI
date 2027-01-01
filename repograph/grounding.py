"""Add independently reproducible code facts to model explanations."""

from collections import defaultdict
import re
from .chat import references, is_test


def choose_symbol(query, previous, catalog):
    """Prefer a fully qualified symbol. Never resolve a duplicate short name arbitrarily."""

    def explicit(text):
        names = set(re.findall(r"\b\w+(?:\.\w+)*\b", text))
        exact = names.intersection(catalog)
        if exact:
            return sorted(exact)
        if not re.search(
            r"(?i)\b(explain|function|definition|implemented|defined|does|call|calls|called|where|describe)\b",
            text,
        ):
            return []
        return sorted(
            name
            for name in catalog
            if name.split(".")[-1] in names
            and name.split(".")[-1]
            not in {
                "get",
                "set",
                "test",
                "run",
                "main",
                "load",
                "read",
                "request",
                "open",
                "start",
                "send",
                "do",
                "use",
                "call",
                "work",
                "is",
            }
        )

    options = explicit(query)
    if not options and re.search(
        r"\b(it|this function|that function|its|itself)\b", query, re.I
    ):
        options = explicit(previous)
    return options


def focus_blocks(rows, name, definition, query):
    path = definition["file"]
    short = definition.get("local", name.split(".")[-1])
    blocks = [
        r
        for r in rows
        if r[0] == path
        and r[1] == short
        and definition["first_line"] <= r[2] <= definition.get("end", float("inf"))
    ]
    if not blocks:
        return []
    from .chat import words

    terms = words(query) - words(name)

    def priority(row):
        text = row[3]
        return (
            row[2] == definition["first_line"],
            len(terms & words(text)),
            bool(re.search(r"\b(return|yield|raise)\b", text)),
            -row[2],
        )

    selected = sorted(blocks, key=priority, reverse=True)[:6]
    return sorted((r for r in selected if len(r[3]) <= 2400), key=lambda r: r[2])


def call_evidence(repo, sha, rows, catalog, edges, focus=None):
    """Use resolved edge lines, never model-proposed links or inferred runtime order."""
    by_file = defaultdict(list)
    for row in rows:
        by_file[row[0]].append(row)

    def test(name):
        return is_test(catalog[name]["file"])

    valid = [e for e in edges if e[0] != e[1] and e[0] in catalog and e[1] in catalog]
    if focus:
        outgoing = [e for e in valid if e[0] == focus]
        incoming = [e for e in valid if e[1] == focus]
        chosen = (
            sorted(outgoing, key=lambda e: e[2])[:6]
            + sorted(incoming, key=lambda e: (test(e[0]), e[0], e[2]))[:2]
        )
    else:
        # Real production chain, preferring an entry point or a cross-file call.
        children = defaultdict(list)
        for a, b, line in valid:
            if not test(a) and not test(b):
                children[a].append((a, b, line))
        if not children:
            return []

        def weight(e):
            a, b, _ = e
            return (
                b in children,
                catalog[a]["file"] != catalog[b]["file"],
                a.endswith((".main", ".run")),
                not a.split(".")[-1].startswith("_"),
            )

        chosen = [max((e for group in children.values() for e in group), key=weight)]
        seen = set(chosen[0][:2])
        while len(chosen) < 3:
            candidates = [e for e in children[chosen[-1][1]] if e[1] not in seen]
            if not candidates:
                break
            chosen.append(max(candidates, key=weight))
            seen.add(chosen[-1][1])
    facts = []
    for a, b, line in chosen:
        path = catalog[a]["file"]
        for _, n, start, text in by_file[path]:
            lines = text.split("\n")
            if start <= line < start + len(lines):
                snippet = lines[line - start]
                if len(snippet) > 900:
                    break
                hit = next(references(repo, sha, [(path, n, line, snippet)]))
                facts.append((f"{a} calls {b} at {path} line {line}.", hit))
                break
    return facts


def enrich(result, target, facts):
    if target:
        result["graph_target"] = target
    if not facts:
        return result
    hits = list(result["results"])
    citations = list(result["citations"])
    parts = [result["answer"]]
    parts.append(
        "Resolved calls in the code graph"
        if target
        else "One example from the call graph"
    )
    for text, hit in facts:
        if hit["url"] not in citations:
            citations.append(hit["url"])
            hits.append(hit)
        parts.append(f'{text} [{citations.index(hit["url"])+1}]')
    result.update(answer="\n".join(parts), results=hits, citations=citations)
    return result


def lead_with_readme(result, hit):
    """Keep indices consistent even when the model cited the intro out of order."""
    text = " ".join(hit["snippet"].split()).lstrip("> ").replace("**", "")
    if len(text) > 500 or re.search(r"\[\d+\]", text):
        return result
    ordered = [hit] + [h for h in result["results"] if h["url"] != hit["url"]]
    urls = [h["url"] for h in ordered]
    previous = result["citations"]

    def renumber(match):
        i = int(match[1]) - 1
        return f"[{urls.index(previous[i])+1}]" if 0 <= i < len(previous) else match[0]

    answer = re.sub(r"\[(\d+)\]", renumber, result["answer"])
    result.update(
        answer=f"From the README — {text} [1]\n" + answer,
        results=ordered,
        citations=urls,
    )
    return result
