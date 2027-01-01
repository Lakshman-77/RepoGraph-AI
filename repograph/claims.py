"""Conservative sentence checks. A valid marker alone does not support a claim."""

import re


def supported_claim(sentence, evidence):
    if sentence.endswith(":") or re.search(
        r"(?i)\b(?:example|as follows)\s*(?:is provided|below)[.!]?$", sentence
    ):
        return False
    # Named code, including symbols in prose without parentheses.
    names = set(re.findall(r"[A-Za-z_$][\w$]*", evidence))
    for identifier in re.findall(
        r"\b(?:[a-z]\w*_[a-zA-Z]\w*|[a-z]\w*[A-Z]\w*)\b", sentence
    ):
        if identifier not in names:
            return False
    for identifier in re.findall(
        r"(?i)\b(?:function|method|class)\s+`?([a-z]\w*)", sentence
    ):
        if (
            identifier.lower()
            not in {
                "is",
                "in",
                "that",
                "which",
                "to",
                "of",
                "and",
                "for",
                "can",
                "will",
                "does",
                "then",
                "has",
                "on",
            }
            and identifier not in names
            and re.search(
                r"\b"
                + re.escape(identifier)
                + r"\s+(?:returns?|calls?|takes?|reads?|checks?|is|was|will|uses?|from|in)\b",
                sentence,
            )
        ):
            return False
    text = sentence.lower()
    source = evidence.lower()
    # Do not infer ordering, termination, or extrema from a related name.
    for pattern, proof in [
        (
            r"\b(?:infinite (?:loop|recursion)|infinitely|never terminates|stack overflow|recursionerror)\b",
            r"infinite (?:loop|recursion)|never terminates|stack overflow|recursionerror",
        ),
        (
            r"\b(?:latest|most recent|maximum|largest)\b",
            r"\b(?:latest|most recent|maximum|largest|max)\b|\.sort\(",
        ),
        (
            r"\b(?:earliest|minimum|smallest)\b",
            r"\b(?:earliest|minimum|smallest|min)\b|\.sort\(",
        ),
        (
            r"\b(?:last|later) (?:occurrence|value|entry|one) (?:wins|overrides|is used)",
            r"(?:last|later) (?:occurrence|value|entry|one) (?:wins|overrides|is used)",
        ),
        (
            r"\bfirst (?:occurrence|value|entry|one) (?:wins|is used)",
            r"first (?:occurrence|value|entry|one) (?:wins|is used)|===? undefined|ignore duplicate",
        ),
        (
            r"\b(?:concatenat\w*|append\w*)\b",
            r"append|concat|\.push\(|\.extend\(|\[\s*\.\.\.|\+=",
        ),
    ]:
        if re.search(pattern, text) and not re.search(proof, source):
            return False
    if re.search(r"\b(?:always|never|guarantees?)\b", text) and not re.search(
        r"\b(?:always|never|guarantees?)\b", source
    ):
        return False
    return True
