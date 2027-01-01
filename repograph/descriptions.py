"""Select a purpose statement and retain its verbatim source coordinates."""

from pathlib import PurePosixPath
import re


def readme(path):
    return PurePosixPath(path).name.lower() in {
        "readme",
        "readme.md",
        "readme.rst",
        "readme.txt",
        "readme.markdown",
        "readme.adoc",
        "readme.mdx",
    }


def plain(source, limit=440):
    text = " ".join(source.split()).strip("# >")
    text = re.sub(r"\[([^\]]+)\](?:\([^)]*\)|\[[^]]*\])", r"\1", text)
    text = re.sub(r"</?(?:br|em|strong|b|i|p|a|span)\b[^>]*>", " ", text, flags=re.I)
    text = re.sub(r"\[(\d+)\]", r"(\1)", text)
    text = " ".join(text.replace("**", "").replace(chr(96), "").split())
    if len(text) <= limit:
        return text
    ends = list(re.finditer(r"[.!?](?=\s)", text[:limit]))
    if ends and ends[-1].end() > 60:
        return text[: ends[-1].end()]
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


NOTICE = re.compile(
    r"(?i)^(?:(?:important|new|news|notice|warning|updates?|release[sd]?|announcement|changelog|maintenance|deprecated|note)\b|"
    r"(?:please |also )?(?:check out|see |visit |watch |subscribe|follow |thanks |install |run |use the following)|"
    r"[+*-] |\d+[.)] |\[\[|https?://)|"
    r"\b(?:no longer (?:be )?maintained|moved to|archived|has been released|recently updated|pip install|npm install|"
    r"shields\.io|pull requests?|license terms)\b"
)
PURPOSE = re.compile(
    r"(?i)^(?:(?:this|the|our) (?:project|repo(?:sitory)?|package|library|tool|codebase|module|app(?:lication)?)"
    r" (?:is|aims|focuses|contains|provides|implements|includes|helps|lets|offers|enables)|"
    r"(?:here )?we (?:provide|present|introduce|implement)|this is (?:the |an? )?(?:official |.*?implementation|codebase)|"
    r"[\w .+/-]{1,52} (?:is (?:an? |the )|aims (?:at|to)|lets you |allows you |helps |provides |implements ))"
)


def introduction(rows):
    docs = sorted(
        (r for r in rows if readme(r[0]) and r[2] <= 200),
        key=lambda r: (r[0].count("/"), r[0].lower(), r[2]),
    )
    best = None
    previous = None
    for path, name, start, body in docs:
        if path != previous:
            previous = path
            fenced = comment = False
            section = ""
        lines = body.split("\n")
        for i, line in enumerate(lines):
            raw = line.strip()
            if raw.startswith(("```", "~~~")) and not comment:
                fenced = not fenced
                continue
            if fenced:
                continue
            if comment or raw.startswith("<!--"):
                comment = "-->" not in raw
                continue
            if (
                raw.startswith((">", "...", "…"))
                or not raw
                or raw.startswith(
                    ("!", "<", "[!", ".. ", ":", "|", "---", "===", "[<", "~~~")
                )
            ):
                continue
            title = raw.startswith("#") or (
                i + 1 < len(lines) and re.fullmatch(r"[=-]{3,}", lines[i + 1].strip())
            )
            if title:
                section = plain(raw).lower()
            text = plain(raw)
            if (
                len(text.split()) < 3
                or NOTICE.search(text)
                or not re.search(r"\w", text)
                or raw.count("|") >= 2
                or (
                    raw.count("](") >= 3
                    and len(text.split()) < 10
                    and not PURPOSE.search(text)
                )
                or re.match(r"^(?:>\s*:|[\U0001F300-\U0001FAFF])", raw)
            ):
                continue
            score = 1
            if path.lower().endswith(".rst") and raw.startswith("*") and raw.endswith("*") and start+i <= 15 and re.search(r"(?i)\b(library|package|tool|framework)\b",text):
                score += 10
            if start + i <= 15:
                score += 2
            if re.match(
                r"(?i)^(?:it is a good idea|we provide a large set|the following|for example|you can|to (?:run|train|use))\b",
                text,
            ):
                score -= 6
            if re.match(
                r"(?i)^(?:the goal of|the purpose of|an? .{0,38}(?:re-?)?implementation of)",
                text,
            ):
                score += 9
            elif PURPOSE.search(text):
                score += 9
            elif re.search(
                r"(?i)\b(?:repository for|implementation of|library for|tool for|designed to|used to|for building)\b",
                text,
            ):
                score += 8
            # RST names often include parenthetical aliases before the verb.
            if re.match(r"(?i)^[^.]{1,42}\s*\([^)]{1,90}\) implements? ", text):
                score += 13
            if re.match(
                r"(?i)^(?:train|build|run) .{1,100}\b(?:then|and) (?:infer\w*|deploy|evaluate|predict)\b",
                text,
            ):
                score += 10
            if re.match(r"(?i)^this \([^)]+\) is (?:a|an|the) ", text):
                score += 12
            if title and start + i <= 5 and re.search(r"^\S+ [-–—] [Aa]n? .{8,}", text):
                score += 11
            if section in (
                "overview",
                "about",
                "introduction",
                "description",
                "what is it?",
            ):
                score += 3
            if re.search(
                r"install|usage|examples?|citation|license|getting started|contribut|quick.?start|requirements|acknowledg",
                section,
            ):
                score -= 5
            if raw.startswith("["):
                score -= 2
            if title:
                score -= 2
                if i + start <= 5 and len(text.split()) >= 3:
                    score += 3
                if (
                    i + start < 6
                    and ":" in text
                    and len(text.split()) >= 5
                    and not re.search(r"(?i)paper|arxiv|cvpr|iccv", text)
                ):
                    score += 12
            if text.endswith(":"):
                score -= 1
            if start + i > 45:
                score -= 1
            if score < 0 and not title:
                continue
            rank = (-path.count("/"), score, -start - i)
            if best and rank <= best[0]:
                continue
            end = i + 1
            if not title:
                while end < len(lines) and end - i < 5:
                    nxt = lines[end].strip()
                    if (
                        not nxt
                        or nxt.startswith(
                            (
                                "#",
                                "<",
                                "!",
                                "[!",
                                "|",
                                ".. ",
                                "---",
                                "===",
                                "```",
                                "~~~",
                                ">",
                                "* ",
                                "- ",
                            )
                        )
                        or NOTICE.search(plain(nxt))
                    ):
                        break
                    end += 1
            best = (rank, (path, name, start + i, "\n".join(lines[i:end])))
    return best[1] if best else None
