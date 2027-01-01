"""Read only the selected local revision. No archive downloads or model calls."""

import json
from .overview import describe
from .search import connect


def read_project(snapshot):
    with connect() as db:
        row = db.execute(
            "SELECT repo, revision, blocks FROM repograph_projects WHERE snapshot=%s",
            (snapshot,),
        ).fetchone()
    if row:
        return row[0], row[1], json.loads(row[2])


def reopen(snapshot):
    record = read_project(snapshot)
    if not record:
        return
    repo, sha, project = record
    if "workspace" not in project or project.get("graph", {}).get("version") not in (
        2,
        3,
        4,
    ):
        return
    inventory = describe(repo, sha, project["rows"])
    return dict(
        repository=repo,
        commit=sha,
        snapshot=snapshot,
        graph=project["graph"],
        inventory=inventory,
        assistant_files=len(inventory["files"]),
        **project["workspace"],
    )


def source(snapshot, path):
    record = read_project(snapshot)
    if not record:
        return
    # Use indexed text only. The path is never interpreted as a filesystem location.
    return source_lines(record[2], path)


def source_lines(project, path):
    from .artifacts import FORMATS

    if "." + path.lower().split(".")[-1] in FORMATS:
        parts = [
            f"── {name} ──\n{body}"
            for file, name, _, body in project["rows"]
            if file == path
        ]
        if parts:
            return dict(path=path, lines="\n\n".join(parts).splitlines())
        return
    lines = {}
    for file, _, start, body in project["rows"]:
        if file == path:
            lines.update(enumerate(body.split("\n"), start))
    if lines:
        return dict(
            path=path, lines=[lines.get(i, "") for i in range(1, max(lines) + 1)]
        )
