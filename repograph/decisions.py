"""Resolve narrowly specified guards against indexed implementation facts."""

import re


def branch_answer(ev, question, facts):
    """Show the matching source branch only when both guard and action are present."""
    match = re.search(
        r"\b(?:when|if|with)\s+(?:the\s+)?`?([a-zA-Z_]\w*)`?\s*(?:is(?: set to)?|={1,3}|set to)\s*`?(true|false|null|none|undefined)\b",
        question,
        re.I,
    )
    if not match or re.search(
        r"\b(?:versus|compare|instead|and|or|why|before|after)\b", question, re.I
    ):
        return
    name, value = match.groups()
    if len(question.split("?")) > 2:
        return
    options = []
    for _, fact, ref in facts:
        if fact.kind not in ("return", "raise", "call") or len(fact.text) >= 220:
            continue
        cond = fact.condition
        if not re.search(
            r"(?<!\w)" + re.escape(name) + r"\s*(?:===?|is)\s*(?i:" + value + r")\b",
            cond,
        ):
            continue
        if (
            re.search(r"\bnot\s+\([^)]*\b" + re.escape(name) + r"\b", cond)
            or "||" in cond
            or " or " in cond
        ):
            continue
        # A clipped window may omit the surrounding predicate.
        if not re.search(
            r"\b" + re.escape(name) + r"\s*(?:===?|is)\s*(?i:" + value + r")\b", ref[3]
        ):
            continue
        if fact.kind == "call" and not re.match(r"(?:resolve|reject)\(", fact.text):
            continue
        options.append((fact, ref))
    if len(options) != 1:
        return
    fact, ref = options[0]
    action = fact.text.rstrip(";")
    if action.startswith("return "):
        action = "returns " + action[7:]
    elif fact.kind == "raise":
        action = "raises " + re.sub(r"^(?:raise|throw) ", "", action)
    ev.add(
        f"At {ref[0]} line {fact.line}, the branch guarded by {fact.condition} contains the following step — {action}.",
        ref,
    )
    return ev.result()
