"""Parse a bounded ZIP in a disposable process. No checkout or execution."""

import io
import json
from pathlib import PurePosixPath
import stat
import sys
from zipfile import BadZipFile, ZipFile

from .project import collect
from .objects import PythonGraph
from .index import analyze, included


def sources(archive, skipped=None):
    if len(archive.infolist()) > 10000:
        raise ValueError("Too many archive entries")
    total = count = 0
    seen = set()
    for info in archive.infolist():
        if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16):
            continue
        parts = info.filename.split("/")
        if len(parts) < 2 or any(x in ("", ".", "..") or "\\" in x for x in parts):
            raise ValueError("Invalid archive path")
        rel = PurePosixPath(*parts[1:])
        if not included(rel):
            continue
        if rel in seen:
            raise ValueError("Duplicate archive path")
        seen.add(rel)
        if skipped is not None and info.file_size > 512 * 1024:
            skipped.append(f"{rel} exceeds 512 KiB and was excluded from the browser index.")
            continue
        total += info.file_size
        count += 1
        if count > 500 or info.file_size > 512 * 1024 or total > 5 * 1024**2:
            raise ValueError("Python source exceeds the demo limits")
        yield rel, lambda entry=info: archive.read(entry)


def inspect(data, include_source=False, *, python_only=False):
    with ZipFile(io.BytesIO(data)) as archive:
        graph = PythonGraph()
        skipped = []
        symbols, edges, warnings, stats = analyze(sources(archive, skipped if python_only else None), graph)
        warnings.extend(skipped)
        structure = graph.finish()
        web = None
        if not python_only:
            from .ecma import WebGraph
            web = WebGraph()
        content = collect(archive, warnings, web, graph_only=not include_source)
        project = content if include_source else None
        count = web.merge(structure) if web else 0
        if count:
            stats["web_files"] = count
            for node in structure["symbols"]:
                if node.get("language") and node["kind"] == "function":
                    symbols[node["name"]] = dict(node)
            extra = [
                (e["caller"], e["callee"], e["line"])
                for e in structure["calls"]
                if e["caller"] in web.symbols
                and e["caller"] in symbols
                and e["callee"] in symbols
            ]
            edges = sorted(set(edges) | set(extra))
    if project is not None:
        project["graph"] = structure
    else:
        for node in structure["symbols"]:
            node.pop("code")
    stats.update(functions=len(symbols), call_sites=len(edges))
    return dict(
        **({"project": project} if include_source else {"graph": structure}),
        stats=stats,
        warnings=warnings,
        functions=[
            dict(
                name=k,
                file=v["file"],
                line=v["line"],
                **({"code": v["code"]} if include_source else {})
            )
            for k, v in sorted(symbols.items())
        ],
        calls=[dict(caller=a, callee=b, line=n) for a, b, n in edges]
    )


if __name__ == "__main__":
    try:
        print(json.dumps(inspect(sys.stdin.buffer.read(), "--source" in sys.argv)))
    except (BadZipFile, RuntimeError, ValueError, OverflowError):
        print(
            json.dumps(
                {"error": "Invalid or oversized snapshot. Check the demo limits."}
            )
        )
