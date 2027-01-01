"""Prepare pinned GitHub snapshots with the same parser and encoder as the app."""
import argparse
import json
from pathlib import Path

import httpx

from repograph.api import MAX_DOWNLOAD, download, parse_snapshot
from repograph.search import index
from evaluation.questions import DOTENV, REQUESTS, TOMLI

PROJECTS = (REQUESTS, DOTENV, TOMLI)


def prepare(project, cache):
    repo, sha = project["repository"], project["commit"]
    archive = cache / (sha + ".zip")
    if not archive.exists():
        with httpx.Client(timeout=60) as client:
            data = download(client, f"https://codeload.github.com/{repo}/zip/{sha}",
                            MAX_DOWNLOAD, "application/zip")
        archive.write_bytes(data)
    report = parse_snapshot(archive.read_bytes(), include_source=True)
    functions = {f["name"]: f for f in report["functions"]}
    for case in project["questions"]:
        for name in case["labels"]:
            if name not in functions:
                raise ValueError(f"Missing label {name} at {sha}")
    result = index(repo, sha, report["functions"], report["calls"])
    print(repo, result, flush=True)
    return dict(repository=repo, commit=sha, stats=report["stats"], **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".benchmark"))
    cache = parser.parse_args().cache
    cache.mkdir(exist_ok=True, parents=True)
    manifest = [prepare(project, cache) for project in PROJECTS]
    (cache / "manifest.json").write_text(json.dumps(manifest, indent=2))
