"""Derive repository facts from the same bounded snapshot as chat."""

from collections import Counter
import json
from pathlib import PurePosixPath
from urllib.parse import quote

from .chat import is_test
from .descriptions import introduction, plain

LANGUAGES = {
    "ipynb": "Jupyter",
    "csv": "CSV",
    "tsv": "TSV",
    "pdf": "PDF",
    "py": "Python",
    "ts": "TypeScript",
    "tsx": "TypeScript",
    "js": "JavaScript",
    "jsx": "JavaScript",
    "mts": "TypeScript",
    "cts": "TypeScript",
    "cjs": "JavaScript",
    "mjs": "JavaScript",
    "rs": "Rust",
    "go": "Go",
    "rb": "Ruby",
    "cpp": "C++",
    "java": "Java",
    "kt": "Kotlin",
    "swift": "Swift",
    "cs": "C#",
    "c": "C",
    "h": "C",
    "sh": "Shell",
    "php": "PHP",
    "vue": "Vue",
    "css": "CSS",
    "html": "HTML",
    "sql": "SQL",
}


def describe(repo, sha, rows):
    paths = sorted({p for p, *_ in rows})
    types = Counter()
    tests = 0
    for p in paths:
        ext = PurePosixPath(p).suffix[1:].lower()
        types[
            LANGUAGES.get(ext, "Docs" if ext in {"md", "rst", "txt"} else "Other")
        ] += 1
        tests += is_test(p)
    info = dict(files=paths, types=dict(types.most_common()), tests=tests)
    intro = introduction(rows)
    if intro:
        path, _, line, text = intro
        info["readme"] = dict(
            text=plain(text, 420),
            url=f"https://github.com/{repo}/blob/{sha}/{quote(path)}#L{line}-L{line+text.count(chr(10))}",
        )
    return info


def overview(snapshot):
    from .search import connect

    with connect() as db:
        stored = db.execute(
            "SELECT repo, revision, blocks FROM repograph_projects WHERE snapshot=%s",
            (snapshot,),
        ).fetchone()
    if not stored:
        return None
    return describe(stored[0], stored[1], json.loads(stored[2])["rows"])
