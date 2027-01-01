"""Compare API retrieval with fixed questions and rotating order, without a live web server."""
import argparse
import asyncio
import json
import math
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from urllib.parse import quote
from zipfile import ZipFile

import httpx

from evaluation.prepare import PROJECTS
from repograph.api import app

METHODS = ("search", "ask", "route")


def metrics(labels, names):
    relevant = set(labels)
    rank = next((i for i, name in enumerate(names[:5], 1) if name in relevant), 0)
    return dict(hit1=int(rank == 1), recall=len(relevant.intersection(names[:5])) / len(relevant),
                rr=1 / rank if rank else 0)


def summary(rows):
    result = {}
    for method in METHODS:
        records = [row[method] for row in rows]
        times = sorted(ms for item in records for ms in item["ms"])
        result[method] = dict(
            **{k: round(mean(item[k] for item in records), 4) for k in ("hit1", "recall", "rr")},
            median_ms=round(median(times), 2), p95_ms=times[math.ceil(.95 * len(times)) - 1],
        )
    return result


def verify(hit, sources, base):
    path = hit["file"]
    a, b = hit["first_line"], hit["last_line"]
    url = f"{base}{quote(path)}#L{a}-L{b}"
    lines = sources[path]
    if (not 1 <= a <= b <= len(lines) or hit["url"] != url or
            hit["snippet"] not in "\n".join(lines[a-1:b])):
        raise ValueError(f"Invalid result citation {url}")


async def request(client, payload, method):
    start = perf_counter()
    response = await client.post("/" + method, json=payload)
    ms = round((perf_counter() - start) * 1000, 3)
    if response.status_code == 422 and "Multiple matching functions" in response.text:
        return [], "ambiguous", ms
    data = response.raise_for_status().json()
    return data["results"], data.get("strategy", method), ms


async def measure(client, project, meta, cache, repeats):
    sha = project["commit"]
    base = f"https://github.com/{project['repository']}/blob/{sha}/"
    with ZipFile(cache / (sha + ".zip")) as archive:
        sources = {p.split("/", 1)[1]: archive.read(p).decode("utf-8-sig").splitlines()
                   for p in archive.namelist() if p.endswith(".py")}
    rows = []
    for case in project["questions"]:
        rows.append(dict(**case, repository=project["repository"],
                         **{m: {"ms": []} for m in METHODS}))
    for cycle in range(-1, repeats):
        for i, row in enumerate(rows):
            if cycle < 0 and i > 0:
                break
            body = dict(snapshot=meta["snapshot"], query=row["question"], limit=5)
            shift = (i + cycle) % len(METHODS)
            for method in METHODS[shift:] + METHODS[:shift]:
                hits, strategy, ms = await request(client, body, method)
                if cycle < 0:
                    continue
                record = row[method]
                names = [h["name"] for h in hits]
                if cycle == 0:
                    for hit in hits:
                        verify(hit, sources, base)
                    record.update(names=names, strategy=strategy, **metrics(row["labels"], names))
                elif record["names"] != names:
                    raise RuntimeError("Ranking changed across repeats")
                record["ms"].append(ms)
    return rows


async def run(args):
    meta = json.loads((args.cache / "manifest.json").read_text())
    selected = PROJECTS[:2] if args.development else PROJECTS
    rows, projects = [], []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://local", timeout=120) as client:
        for project in selected:
            item = next(p for p in meta if p["commit"] == project["commit"])
            measured = await measure(client, project, item, args.cache, args.repeats)
            rows += measured
            projects.append(dict(**item, summary=summary(measured)))
    report = dict(repeats=args.repeats, summary=summary(rows), projects=projects,
                  groups={g: summary([r for r in rows if r["group"] == g])
                          for g in sorted({r["group"] for r in rows})},
                  verified=sum(len(r[m]["names"]) for r in rows for m in METHODS), cases=rows)
    print(json.dumps(report["summary"], indent=2))
    args.output.write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path(".benchmark"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--repeats", type=int, choices=range(1, 21), default=3)
    asyncio.run(run(parser.parse_args()))
