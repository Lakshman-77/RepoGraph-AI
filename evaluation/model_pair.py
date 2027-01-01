"""Evaluate one active local model on the same six pinned evidence packets."""

import io
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen
import zipfile

# Separate from the blind set. These are controlled evidence inputs, not retrieval scores.
PACKETS = [
    (8, "slugify/slugify.py", [(218, 222), (259, 268), (274, 277)]),
    (13, "index.js", [(70, 84)]),
    (19, "src/index.ts", [(94, 121)]),
    (29, "index.js", [(207, 228)]),
]

WORKER = """
import json,os,time,sys
from repograph.chat import generate,render
for c in json.load(sys.stdin):
    start=time.monotonic()
    try:
        draft=generate(os.environ['REPOGRAPH_LLM_URL'],c['q'],'',c['evidence'])
        lines,_=render(draft,c['evidence'])
        result=dict(q=c['q'],draft=draft,checked=lines)
    except Exception as error:
        result=dict(q=c['q'],error=str(error))
    print(json.dumps(dict(result,seconds=round(time.monotonic()-start,1))),flush=True)
"""


def packets():
    plan = json.loads(Path(__file__).with_name("0.14-held-out.json").read_text())
    questions = [
        (repo, spec["sha"], q) for repo, spec in plan.items() for q, _ in spec["cases"]
    ]
    recent = json.loads(Path(__file__).with_name("0.17-held-out.json").read_text())
    extra = [
        (
            "more-itertools/more-itertools",
            "more_itertools/more.py",
            [(395, 409), (444, 448)],
        ),
        ("sindresorhus/p-throttle", "index.js", [(223, 233), (246, 255), (279, 294)]),
    ]
    jobs = [
        (*questions[index - 1], path, sections) for index, path, sections in PACKETS
    ]
    jobs.extend(
        (repo, recent[repo]["sha"], recent[repo]["cases"][3][0], path, sections)
        for repo, path, sections in extra
    )
    for repo, sha, query, path, sections in jobs:
        with urlopen(
            f"https://codeload.github.com/{repo}/zip/{sha}", timeout=60
        ) as response:
            data = response.read(10 * 1024**2 + 1)
        if len(data) > 10 * 1024**2:
            raise ValueError("Archive exceeds 10 MiB.")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            name = next(k for k in archive.namelist() if k.split("/", 1)[-1] == path)
            if (
                sha not in name.split("/")[0]
                or archive.getinfo(name).file_size > 1024**2
            ):
                raise ValueError("Unexpected archive layout or file size.")
            lines = archive.read(name).decode("utf-8-sig").splitlines()
        yield dict(
            q=query,
            evidence=[
                dict(
                    name=path,
                    file=path,
                    first_line=a,
                    last_line=b,
                    snippet="\n".join(lines[a - 1 : b]),
                )
                for a, b in sections
            ],
        )


if __name__ == "__main__":
    subprocess.run(
        ["docker", "compose", "exec", "-T", "app", "python", "-c", WORKER],
        input=json.dumps(list(packets())).encode(),
        check=True,
    )
