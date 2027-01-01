"""Build bounded, line-addressable evidence in the archive worker."""

import ast
from pathlib import PurePosixPath
import stat
from .artifacts import FORMATS, extract

EXTENSIONS = set(
    "md rst txt toml cfg ini json yaml yml ts tsx js jsx mjs cjs mts cts go rs java rb php c cpp h cs sql sh vue html css kt swift".split()
)


def sections(path, text, calls):
    # A section boundary prevents crossing from one method into another.
    lines = text.split("\n")
    starts = {1: path.name, len(lines) + 1: ""}
    sites = {}
    if path.suffix == ".py":
        try:
            tree = ast.parse(text)
        except (SyntaxError, RecursionError, ValueError):
            tree = None

        def definitions(body, prefix=""):
            for node in body:
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                ):
                    name = prefix + node.name
                    starts[node.lineno] = name
                    starts[node.end_lineno + 1] = path.name
                    if isinstance(node, ast.ClassDef):
                        definitions(node.body, name + ".")

        if tree:
            definitions(tree.body)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(
                    node.func, (ast.Name, ast.Attribute)
                ):
                    target = (
                        node.func.id
                        if isinstance(node.func, ast.Name)
                        else node.func.attr
                    )
                    sites.setdefault(node.lineno, set()).add(target)
    boundaries = sorted(starts)
    for start, end in zip(boundaries, boundaries[1:]):
        for first in range(start, end, 20):
            chunk = lines[first - 1 : min(first + 19, end - 1)]
            if any(s.strip() for s in chunk):
                for number in range(first, first + len(chunk)):
                    for target in sorted(sites.get(number, ())):
                        calls.setdefault(target, []).append(
                            [str(path), starts[start], number]
                        )
                yield [str(path), starts[start], first, "\n".join(chunk)]


def collect(archive, warnings, web=None, graph_only=False):
    calls = {}
    budget = [16 * 1024**2, 200, 1800000]
    manifest = []
    rows, remaining, count = [], 5 * 1024**2, 0
    for entry in archive.infolist():
        if entry.is_dir() or stat.S_ISLNK(entry.external_attr >> 16):
            continue
        path = PurePosixPath(*entry.filename.split("/")[1:])
        if any(
            p.startswith(".")
            or p in {"venv", "node_modules", "__pycache__", "vendor", "dist"}
            for p in path.parts
        ):
            continue
        manifest.append(str(path))
        if path.suffix.lower() in FORMATS:
            if not graph_only:
                extract(archive, entry, path, rows, warnings, budget)
            continue
        if (
            path.name.lower()
            not in {"readme", "readme.markdown", "readme.adoc", "readme.mdx"}
            and path.suffix.lower()[1:] not in EXTENSIONS | {"py"}
            and path.name
            not in {
                "Dockerfile",
                "Makefile",
                "README",
            }
        ):
            continue
        if path.name.endswith(("-lock.json", "-lock.yaml", ".min.js", ".min.css")):
            continue
        if path.suffix==".py" and entry.file_size>512*1024:
            continue
        if path.suffix != ".py":
            if entry.file_size > min(remaining, 512 * 1024) or count >= 500:
                warnings.append(f"{path} (outside assistant budget)")
                continue
            remaining -= entry.file_size
            count += 1
        try:
            text = (
                archive.read(entry)
                .decode("utf-8-sig")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
        except UnicodeError:
            continue
        if "\0" in text:
            continue
        if web is not None:
            web.parse(path, text, warnings)
        if graph_only:
            continue
        for row in sections(path, text, calls):
            if len(rows) >= 30000:
                warnings.append(
                    "Assistant reached 30,000 source sections. Coverage is partial."
                )
                return dict(rows=rows, calls=calls, manifest=manifest)
            rows.append(row)
    if not graph_only:
        omitted = set(manifest) - {r[0] for r in rows}
        if omitted:
            from collections import Counter

            kinds = Counter(PurePosixPath(p).suffix.lower() or "other" for p in omitted)
            warnings.append(
                f"{len(omitted)} visible files without indexed text: "
                + ", ".join(f"{ext} ({n})" for ext, n in kinds.most_common(6))
            )
    return dict(rows=rows, calls=calls, manifest=manifest)
