"""Rank distinct definitions within a single snapshot, with one-hop graph support."""

import re
from collections import defaultdict
from .planning import role
from .discovery import concepts

STOP = set(
    "which how when does what called happen happens explain trace implementation implement implemented return returns using used user given where handles handle help find look looking up get will would should can into code library project file method class please show without provided default".split()
)


def terms(text):
    text = re.sub(r"(?i)\b(log|sign)(?:ging|ing)? (in|out)\b", r"log\2", text)
    tokens = concepts(text) - STOP
    # Split common compound search words to match snake_case names.
    if "worksheet" in tokens:
        tokens.add("sheet")
    return tokens


def rank(query, hits, graph, limit):
    wanted = terms(query)
    denominator = max(1, len(wanted))
    query_lower = query.lower()
    examples = bool(
        re.search(r"\b(tests?|examples?|fixtures?|benchmarks?)\b", query_lower)
    )
    best = {}
    for h in hits:
        name = h["name"]
        leaf = name.split(".")[-1]
        direct = terms(leaf)
        lexical = len(wanted & direct) / denominator
        owner = len(wanted & terms(" ".join(name.split(".")[-3:-1]))) / denominator
        body = len(wanted & terms(h["snippet"])) / denominator
        exact = any(
            token.lower() == name.lower() or name.lower().endswith("." + token.lower())
            for token in re.findall(r"\w+(?:\.\w+)+", query)
        )
        named = (
            len(leaf) > 2
            and leaf.lower() not in STOP
            and re.search(r"\b" + re.escape(leaf.lower()) + r"\b", query_lower)
        )
        production = role(h["file"]) == "implementation"
        score = (
            0.65 * h["score"]
            + 0.45 * lexical
            + 0.22 * body
            + 0.1 * owner
            + 0.7 * int(exact)
            + 0.16 * bool(named)
            - (0.62 if not examples and not production else 0)
        )
        if " by " in query_lower and "_by_" in leaf.lower() and lexical:
            score += 0.21
        if name not in best or score > best[name][0]:
            best[name] = (score, h)
    # Propagate only positive evidence from real callers and callees.
    neighbors = defaultdict(set)
    for edge in graph.get("calls", []):
        a, b = edge["caller"], edge["callee"]
        if (
            a in best
            and b in best
            and a != b
            and all(role(best[k][1]["file"]) == "implementation" for k in (a, b))
        ):
            neighbors[a].add(b)
            neighbors[b].add(a)
    results = []
    for name, (score, hit) in best.items():
        support = max((best[n][0] for n in neighbors[name]), default=0)
        total = score + 0.12 * min(1, max(0, support))
        results.append(dict(hit, similarity=hit["score"], score=round(total, 6)))
    return sorted(results, key=lambda h: (-h["score"], h["name"]))[:limit]
