"""Black-box release check, using only the Python standard library."""

import argparse
import json
import re
from urllib.request import Request, urlopen


def check(base, demo=False, chat=False, repository=None):
    def fetch(path, body=None):
        request = Request(
            base.rstrip("/") + path,
            data=json.dumps(body).encode() if body else None,
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=300) as response:
            return response.read()

    health = json.loads(fetch("/healthz"))
    ready = json.loads(fetch("/readyz"))
    if health["status"] != "ok" or ready["status"] != "ready":
        raise RuntimeError("Service is not ready")
    html = fetch("/").decode()
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    if not assets or not all(fetch(asset) for asset in assets):
        raise RuntimeError("Missing built UI assets")
    print(
        f"RepoGraph {health['version']} · database and {len(assets)} entry assets ready"
    )
    if repository:
        workspace = json.loads(fetch("/workspace", {"url": repository}))
        saved = json.loads(fetch("/workspace/" + workspace["snapshot"]))
        for key in (
            "snapshot",
            "commit",
            "repository",
            "inventory",
            "graph",
            "functions",
            "calls",
            "stats",
            "warnings",
        ):
            if saved[key] != workspace[key]:
                raise RuntimeError(f"Restored {key} differs from the imported revision")
        print(f"Import and reopen · {saved['repository']} @ {saved['commit'][:7]}")
    if not demo and not chat:
        return
    sample = json.loads(fetch("/demo"))
    body = dict(snapshot=sample["snapshot"], query="What calls want_bytes?", limit=10)
    report = json.loads(fetch("/route", body))
    paths = [row["path"] for row in report["results"]]
    if sorted(map(len, paths)) != [1, 1, 1, 1, 1, 2]:
        raise RuntimeError("Unexpected pinned call paths")
    if not all(sample["commit"] in url for url in report["citations"]):
        raise RuntimeError("Unpinned citation")
    body["query"] = "Where is data encoded and decoded?"
    ranked = json.loads(fetch("/search", body))["results"]
    if "itsdangerous.encoding.base64_decode" not in [row["name"] for row in ranked[:5]]:
        raise RuntimeError("Expected decoder missing")
    source = json.loads(
        fetch("/source/" + sample["snapshot"] + "?path=src/itsdangerous/serializer.py")
    )
    if "def loads(" not in source["lines"][327]:
        raise RuntimeError("Source reader has incorrect line numbers")
    expected_source = source["lines"][336:343]
    if (
        "iter_unsigners" not in expected_source[0]
        or "last_exception" not in expected_source[-1]
    ):
        raise RuntimeError("Interview demo retry loop moved")
    body["query"] = "Serializer.loads"
    top = json.loads(fetch("/search", body))["results"][0]
    if (
        top["name"] != "itsdangerous.serializer.Serializer.loads"
        or top["first_line"] != 328
    ):
        raise RuntimeError("The demo method did not rank first")
    body["source_only"] = True
    body.pop("limit")
    inspector_query = (
        "Explain itsdangerous.serializer.Serializer.loads and how it works."
    )
    for query, expected in [
        ("Explain loads", "clarify"),
        ("Explain Serializer.loads", "symbol"),
        (inspector_query, "symbol"),
        ("What does Serializer.loads call?", "symbol"),
    ]:
        body["query"] = query
        preview, final = map(json.loads, fetch("/chat?stream=true", body).splitlines())
        if query in ("Explain Serializer.loads", inspector_query):
            target = "itsdangerous.serializer.Serializer.loads"
            link = f"https://github.com/pallets/itsdangerous/blob/{sample['commit']}/src/itsdangerous/serializer.py#L337-L343"
            if (
                final.get("graph_target") != target
                or final["citations"][:1] != [link]
                or final["results"][0]["snippet"].splitlines() != expected_source
                or not any(e["callee"] == target for e in sample["graph"]["calls"])
            ):
                raise RuntimeError("Demo method, evidence or impact path is missing")
        if (
            not preview["preview"]
            or final["strategy"] != expected
            or not final["citations"]
            or not all(sample["commit"] in url for url in final["citations"])
        ):
            raise RuntimeError(f"Invalid evidence for {query}")
    if "iter_unsigners" not in final["answer"]:
        raise RuntimeError("Missing method edge")
    print(
        "Demo · caller paths, semantic search, file lines, streamed answers and method citations verified"
    )
    if chat:
        body["source_only"] = False
        body["query"] = "How does this repository work?"
        result = json.loads(fetch("/chat", body))
        if result["strategy"] != "local AI" or not result["citations"]:
            raise RuntimeError(
                "Local model did not return a cited answer. Check the chat profile and model."
            )
        print("Local model · cited overview received")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8780")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument(
        "--chat", action="store_true", help="Also require generated answers"
    )
    parser.add_argument("--repository", help="Import and reopen this public GitHub URL")
    args = parser.parse_args()
    check(args.base, args.demo, args.chat, args.repository)
