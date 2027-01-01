"""Exercise the real import, reopen and chat endpoints. Save responses, never private data rows."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
import re
import sys


def score_search(target, hits):
    """One labeled entry point. Deduplication is part of the search contract."""
    names = [(h["file"], h["name"]) for h in hits[:5]]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate ranked definition")
    rank = next((i for i, entry in enumerate(names, 1) if entry == tuple(target)), None)
    return dict(
        target=target,
        top5=names,
        rank=rank,
        hit1=rank == 1,
        hit5=rank is not None,
        reciprocal_rank=1 / rank if rank else 0,
    )


def run(base, plan, reuse=False):
    def fetch(route, body=None):
        req = Request(
            base.rstrip("/") + "/" + route,
            data=json.dumps(body).encode() if body else None,
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=300) as response:
            return json.load(response)

    for repository, spec in plan.items():
        if reuse and spec.get("snapshot"):
            data = fetch("workspace/" + spec["snapshot"])
        else:
            data = fetch("workspace", {"url": "https://github.com/" + repository})
        if data["commit"] != spec["sha"]:
            raise RuntimeError(
                "HEAD changed for "
                + repository
                + "; review source labels before continuing."
            )
        snapshot = data["snapshot"]
        saved = fetch("workspace/" + snapshot)
        if saved["inventory"] != data["inventory"]:
            raise RuntimeError("Reopen lost inventory")
        files = set(saved["inventory"]["files"])
        print(repository, len(files), "indexed", snapshot, file=sys.stderr, flush=True)
        for question, expected in spec["cases"]:
            # Expected facts stay on this side of the HTTP boundary.
            label = spec.get("retrieval", {}).get(question)
            retrieval = None
            if label:
                from urllib.error import URLError

                try:
                    response = fetch(
                        "search", dict(snapshot=snapshot, query=question, limit=5)
                    )
                    retrieval = score_search(label, response["results"])
                except (URLError, TimeoutError) as err:
                    retrieval = dict(score_search(label, []), error=str(err))
            result = fetch("chat", {"snapshot": snapshot, "query": question})
            hits = result["results"]
            urls = result["citations"]
            if len(hits) != len(urls):
                raise ValueError("Citation count mismatch")
            for idx, hit in enumerate(hits):
                target = f"https://github.com/{repository}/blob/{spec['sha']}/{quote(hit['file'])}"
                if "location" not in hit:
                    target += f"#L{hit['first_line']}-L{hit['last_line']}"
                if (
                    hit["file"] not in files
                    or hit["url"] != target
                    or urls[idx] != target
                ):
                    raise ValueError("Unpinned evidence")
            used = [int(n) for n in re.findall(r"\[(\d+)\]", result["answer"])]
            if any(n < 1 or n > len(hits) for n in used):
                raise ValueError("Invalid marker")
            yield dict(
                repository=repository,
                commit=data["commit"],
                snapshot=snapshot,
                files=len(files),
                warnings=data["warnings"],
                query=question,
                expected=expected,
                retrieval=retrieval,
                answer=result["answer"],
                strategy=result["strategy"],
                sources=[
                    dict(
                        file=h["file"],
                        location=h.get(
                            "location", f"L{h['first_line']}–{h['last_line']}"
                        ),
                        url=h["url"],
                    )
                    for h in hits
                ],
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8780")
    parser.add_argument(
        "--cases", type=Path, default=Path(__file__).with_name("repository-cases.json")
    )
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    for response in run(args.base, json.loads(args.cases.read_text()), args.reuse):
        print(json.dumps(response, ensure_ascii=False), flush=True)
