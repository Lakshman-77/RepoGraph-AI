"""Run inside the app container. Standard output is the machine-readable report."""

import argparse
import io
import json
import re
import sys
import time
from urllib.parse import quote
from zipfile import ZipFile

import httpx
from repograph.api import parse_snapshot, download, MAX_DOWNLOAD
from repograph.symbols import symbol_context
from repograph.chat import answer

PINS = {
    "gothinkster/react-redux-realworld-example-app": "ee72eba4056392c95a27bc48d385d3f54ba38a18",
    "miguelgrinberg/REST-tutorial": "eefcd127cf41d90f05919f0fd6f6ce20b48eb561",
    "psf/requests": "76dfda3dbbe33933fa68700320ad889a3b97aa6a",
    "pallets/itsdangerous": "672971d66a2ef9f85151e53283113f33d642dabd",
    "sindresorhus/p-limit": "a8a6fbec4e0e866d6d779b10889bb4f5567e70eb",
    "ai/nanoid": "194748e3074ecf4252bde95afabf28141b83aade",
    "sindresorhus/ky": "1feef4d0774c3704a5bf1e36f3c9f4e10367b72a",
}
R = "src/requests/"
U = R + "utils.py"
E = "src/itsdangerous/encoding.py"
J = "index.js"
K = "source/core/Ky.ts"
# A required fact is a phrase pattern and an independently labeled source line.
CASES = {
    "gothinkster/react-redux-realworld-example-app": [
        (
            "framework",
            "Who renders Header?",
            [
                (r"App.render renders .*Header", "src/components/App.js", 55),
                (r"App.render renders .*Header", "src/components/App.js", 74),
            ],
            "",
        )
    ],
    "miguelgrinberg/REST-tutorial": [
        (
            "framework",
            "Who handles POST /todo/api/v1.0/tasks?",
            [(r"Flask registers POST .*create_task", "rest-server.py", 75)],
            "",
        ),
        (
            "framework",
            "Who handles GET /todo/api/v1.0/tasks/42?",
            [(r"Flask registers GET .*get_task", "rest-server.py", 66)],
            "",
        ),
    ],
    "psf/requests": [
        (
            "generated",
            "Explain is_ipv4_address. What happens on OSError?",
            [(r"inet_aton", U, 757), (r"(OSError.*false|false.*OSError)", U, 759)],
            r"raises an OSError",
        ),
        (
            "generated",
            "Explain prepend_scheme_if_needed. What happens to an existing scheme?",
            [
                (r"scheme", U, 1041),
                (
                    r"(preserv|unchanged|not replaced|retain|keep|does not replace|already (?:has|present))",
                    U,
                    1042,
                ),
            ],
            r"always replaces",
        ),
        (
            "graph",
            "Trace from requests.api.get to Session.send",
            [
                (r"get calls requests.api.request", R + "api.py", 87),
                (r"request calls requests.sessions.Session.request", R + "api.py", 71),
                (
                    r"request calls requests.sessions.Session.send",
                    R + "sessions.py",
                    651,
                ),
            ],
            "",
        ),
        (
            "clarify",
            "Explain get",
            [
                (r"requests.api.get", R + "api.py", 74),
                (r"Session.get", R + "sessions.py", 655),
            ],
            "",
        ),
        ("abstain", "Where is Session.teleport defined?", [], ""),
    ],
    "pallets/itsdangerous": [
        (
            "generated",
            "Explain want_bytes. What encoding is used by default?",
            [(r"utf.?8", E, 12), (r"encod.*str|str.*encod", E, 15)],
            r"defaults? to ascii",
        ),
        (
            "generated",
            "Explain base64_encode. What happens to padding?",
            [(r"url.?safe", E, 25), (r"(strip|remov|trim).*?(padding|=)", E, 25)],
            r"ensure.*multiple of",
        ),
        (
            "generated",
            "Explain base64_decode. What happens on invalid input?",
            [(r"BadData", E, 38), (r"padding|multiple of (?:four|4)", E, 33)],
            r"returns (?:None|null)|not a string or bytes",
        ),
        (
            "graph",
            "What does Serializer.loads call?",
            [
                (r"calls .*iter_unsigners", "src/itsdangerous/serializer.py", 337),
                (r"calls .*load_payload", "src/itsdangerous/serializer.py", 339),
            ],
            "",
        ),
        ("abstain", "Trace from Serializer.loads to UnknownClass.missing", [], ""),
    ],
    "sindresorhus/p-limit": [
        (
            "generated",
            "Explain validateConcurrency. What inputs are accepted?",
            [
                (
                    r"positive integer|integer.*greater than (?:zero|0)|integer.*> 0",
                    J,
                    145,
                ),
                (r"infinity", J, 145),
                (r"TypeError", J, 146),
            ],
            r"accepts zero",
        ),
        (
            "generated",
            "Explain limitFunction. How is clearQueue exposed?",
            [
                (r"clearQueue", J, 138),
                (r"limitedFunction|wrapper|wrapped function", J, 141),
            ],
            r"returns a promise directly",
        ),
        (
            "graph",
            "Trace from limitFunction to validateConcurrency",
            [
                (r"limitFunction calls .*pLimit", J, 134),
                (r"pLimit calls .*validateConcurrency", J, 10),
            ],
            "",
        ),
        ("abstain", "Explain Queue.flushEverything", [], ""),
    ],
    "ai/nanoid": [
        (
            "generated",
            "Explain js.index.random. How are negative sizes handled?",
            [(r"RangeError", J, 18), (r"allocUnsafe|buffer", J, 21)],
            r"returns (?:null|undefined)",
        ),
        (
            "generated",
            "Explain js.index.fillRandom. How does it fill the buffer?",
            [
                (r"getRandomValues", J, 11),
                (r"chunks|subarray|segments|batches|steps of GET_RANDOM_LIMIT", J, 11),
            ],
            "",
        ),
        (
            "graph",
            "What does js.index.random call?",
            [(r"calls .*fillRandom", J, 22)],
            "",
        ),
    ],
    "sindresorhus/ky": [
        (
            "generated",
            "Explain getCurrentTime",
            [(r"performance.*now", K, 66), (r"Date.now", K, 66)],
            r"NaN|returns undefined",
        ),
        (
            "generated",
            "Explain createTextDecoder. How is an invalid charset handled?",
            [
                (r"charset", K, 134),
                (r"default|without (?:an? )?(?:argument|charset)|no arguments", K, 138),
            ],
            r"rethrows",
        ),
        (
            "generated",
            "Explain validateTimeoutOption. Which errors can it throw?",
            [
                (
                    r"false.*(?:return|allow|skip|valid|accept|bypass)|(?:return|allow|skip|valid|accept|bypass).*false",
                    K,
                    231,
                ),
                (r"TypeError", K, 236),
                (r"RangeError", K, 241),
            ],
            r"accepts negative|(?:throws?|raises?) (?:a )?TypeError if (?:the )?value is false",
        ),
        (
            "graph",
            "Where is Ky.constructor defined?",
            [(r"constructor is defined", K, 486)],
            "",
        ),
        ("abstain", "Where is Ky.sendTelegram defined?", [], ""),
    ],
}


def grade(case, response, repo, sha, files):
    group, query, facts, forbidden = case
    body = response["answer"]
    if group == "generated":
        body = body.split("\nResolved calls in the code graph")[0]
    links = response["citations"]
    refs = {}
    invalid = set()
    for line in body.splitlines():
        for i in map(int, re.findall(r"\[(\d+)\]", line)):
            if i in refs:
                continue
            if not 1 <= i <= min(len(links), len(response["results"])):
                invalid.add(i)
                continue
            row = response["results"][i - 1]
            path = row["file"]
            start, end = row["first_line"], row["last_line"]
            source = files.get(path, [])
            url = f"https://github.com/{repo}/blob/{sha}/{quote(path)}#L{start}-L{end}"
            if not (
                links[i - 1] == row["url"] == url
                and 1 <= start <= end <= len(source)
                and row["snippet"].strip()
                and row["snippet"].strip() in "\n".join(source[start - 1 : end])
            ):
                invalid.add(i)
            else:
                refs[i] = (path, start, end)
    checks = []
    for pattern, path, anchor in facts:
        matching = [s for s in body.splitlines() if re.search(pattern, s, re.I)]
        supported = any(
            p == path and first <= anchor <= last
            for s in matching
            for i in re.findall(r"\[(\d+)\]", s)
            for p, first, last in [refs.get(int(i), ("", 0, 0))]
        )
        checks.append(
            dict(
                pattern=pattern,
                file=path,
                line=anchor,
                matched=bool(matching),
                supported=supported,
            )
        )
    banned = bool(forbidden and re.search(forbidden, body, re.I))
    strategy = response["strategy"]
    correct_mode = (
        (group == "generated" and strategy == "local AI")
        or (group == "graph" and strategy == "symbol")
        or (group == "framework" and strategy == "framework")
        or (group == "clarify" and strategy == "clarify")
        or (
            group == "abstain"
            and not links
            and body.startswith("I couldn't find enough evidence")
        )
    )
    passed = (
        correct_mode
        and not invalid
        and not banned
        and all(f["supported"] for f in checks)
    )
    return dict(
        group=group,
        query=query,
        repository=repo,
        commit=sha,
        answer=body,
        citations=links,
        checks=checks,
        valid=len(refs),
        invalid=len(invalid),
        strategy=strategy,
        modeOK=correct_mode,
        forbidden=banned,
        passed=passed,
    )


def evaluate(repeats, pins=PINS, cases=CASES):
    runs = []
    for repo, sha in pins.items():
        with httpx.Client(timeout=40) as client:
            raw = download(
                client,
                f"https://codeload.github.com/{repo}/zip/{sha}",
                MAX_DOWNLOAD,
                "application/zip",
            )
        project = parse_snapshot(raw, include_source=True)["project"]
        with ZipFile(io.BytesIO(raw)) as z:
            paths = {r[0] for r in project["rows"]}
            files = {
                p.split("/", 1)[1]: z.read(p).decode("utf-8-sig").splitlines()
                for p in z.namelist()
                if "/" in p and p.split("/", 1)[1] in paths
            }
        for case in cases[repo]:
            for attempt in range(repeats if case[0] == "generated" else 1):
                start = time.perf_counter()
                ctx = symbol_context(repo, sha, project, case[1], "")
                if not ctx:
                    raise RuntimeError("No symbol context for " + case[1])
                result = answer(ctx, case[1], "")
                row = grade(case, result, repo, sha, files)
                row.update(
                    attempt=attempt + 1, seconds=round(time.perf_counter() - start, 2)
                )
                runs.append(row)
                print(
                    row["strategy"], row["passed"], case[1], file=sys.stderr, flush=True
                )
    return dict(repeats=repeats, model="Qwen2.5-3B-Instruct Q4_K_M", runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=2)
    datasets = parser.add_mutually_exclusive_group()
    datasets.add_argument(
        "--verification",
        action="store_true",
        help="Run two additional JavaScript questions",
    )
    datasets.add_argument(
        "--unseen", action="store_true", help="Evaluate the separate new repository set"
    )
    options = parser.parse_args()
    if options.verification:
        from evaluation import verification

        report = evaluate(options.repeats, verification.PINS, verification.CASES)
    elif options.unseen:
        from evaluation import unseen

        report = evaluate(options.repeats, unseen.PINS, unseen.CASES)
    else:
        report = evaluate(options.repeats)
    print(json.dumps(report, indent=2))
    if any(r["group"] == "generated" and not r["modeOK"] for r in report["runs"]):
        sys.exit("Missing model answers. Review the recorded failures.")
