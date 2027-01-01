"""Bounded syntax observations and cross-paragraph consistency checks."""

import re
import textwrap
from pathlib import PurePosixPath
from .execution import python_facts, web_facts
from .planning import CODE, role


def observations(hits, question):
    """Attach observations only to their own excerpt. Guards are lexical, not path proofs."""
    records = []
    terms = set(re.findall(r"\w{3,}", question.lower()))
    for i, hit in enumerate(hits[:7], 1):
        path = hit["file"]
        suffix = PurePosixPath(path).suffix
        if suffix not in CODE or role(path) != "implementation":
            continue
        snippet = hit["snippet"][:2400]
        facts = (
            python_facts(textwrap.dedent(snippet))
            if suffix == ".py"
            else web_facts(path, snippet)
        )
        for fact in facts:
            if (
                fact.kind not in ("return", "raise", "call", "assign")
                or len(fact.text) >= 220
                or len(fact.condition) >= 150
            ):
                continue
            if fact.kind == "call" and not fact.condition:
                continue
            record = dict(
                source=i,
                line=hit.get("first_line", 1) + fact.line - 1,
                guard=fact.condition or None,
                kind=fact.kind,
                operation=fact.text,
            )
            score = (
                len(
                    terms
                    & set(
                        re.findall(
                            r"\w{3,}", (fact.text + " " + fact.condition).lower()
                        )
                    )
                )
                + bool(fact.condition)
                + int(fact.kind in ("return", "raise"))
            )
            records.append((score, record))
    selected = []
    seen = set()
    for _, r in sorted(records, key=lambda x: -x[0]):
        key = (hits[r["source"] - 1]["file"], r["line"], r["operation"])
        if key in seen:
            continue
        seen.add(key)
        selected.append(r)
        if len(selected) == 4:
            break
    return sorted(selected, key=lambda r: (r["source"], r["line"]))


def conflicts(lines):
    """Find incompatible outcomes for the same normalized condition anywhere in a draft."""
    groups = {}
    for line in lines:
        for sentence in re.split(r"[.!?;]|\bbut\b", line.lower().replace("`", "")):
            sentence = re.sub(r"\[\d+\]", "", sentence).strip()
            cond = re.search(r"\b(?:if|when|unless)\s+(.+?)(?:,|$)", sentence)
            if cond:
                guard = cond[1].strip()
                if cond[0].startswith("unless"):
                    guard = "not " + guard
                action = sentence[: cond.start()] + sentence[cond.end() :]
            else:
                guard = ""
                action = sentence
            outcome = re.search(
                r"\b(resolves?|rejects?|throws?|raises?|returns?|retries|retry)\b",
                action,
            )
            if not outcome:
                continue
            subject = re.sub(
                r"\b(?:the|a|an|will|does|not|never|it|promise|function|is)\b",
                "",
                action[: outcome.start()],
            ).strip()
            if len(subject) > 45:
                continue
            neg = bool(
                re.search(r"\b(?:not|never|doesn't|won't)\b", action[: outcome.start()])
            )
            verb = outcome[1].rstrip("s")
            if verb == "raise":
                verb = "throw"
            if verb == "retrie":
                verb = "retry"
            guards = [guard]
            pair = re.fullmatch(r"(.+?\b(?:is|equals|==|===) )(.+?) or (.+)", guard)
            if pair:
                guards = [pair[1] + pair[2], pair[1] + pair[3]]
            for g in guards:
                g = re.sub(r"\s*(?:===?|\bis\b|\bequals\b)\s*", "=", g).strip()
                g = re.sub(r"^(?:the |an? )", "", g)
                prior = groups.setdefault((g, subject), set())
                if (verb, not neg) in prior:
                    return True
                for a, b in [("resolve", "reject"), ("return", "throw")]:
                    if (
                        not neg
                        and verb in (a, b)
                        and ((b if verb == a else a), False) in prior
                    ):
                        return True
                prior.add((verb, neg))
    return False
