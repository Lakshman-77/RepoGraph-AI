"""Compare retrieval only. Graph mode receives an explicit traversal direction."""
import argparse
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter

import httpx
from baseline import CASES

ENC = "itsdangerous.encoding."
TEST = "tests.test_itsdangerous.test_encoding."
RELATIONS = [
    ("What calls base64_decode?", "callers", [TEST+"test_base64", TEST+"test_base64_bad"]),
    ("What does base64_encode call?", "callees", [ENC+"want_bytes"]),
    ("What functions does test_int_bytes call?", "callees",
     [ENC+"bytes_to_int", ENC+"int_to_bytes"]),
    ("What could be affected if I change want_bytes?", "callers",
     [ENC+"base64_decode", ENC+"base64_encode", "itsdangerous.signer._make_keys_list",
      TEST+"test_base64", TEST+"test_base64_bad", TEST+"test_want_bytes"]),
    ("What does test_base64_bad call directly or indirectly?", "callees",
     [ENC+"base64_decode", ENC+"want_bytes"]),
]


def measure(client, snapshot, query, direction, expected, path):
    payload = dict(snapshot=snapshot, query=query, limit=5)
    if path == "ask":
        payload.update(direction=direction, depth=2)
    start = perf_counter()
    result = client.post("/" + path, json=payload).raise_for_status().json()
    ms = (perf_counter() - start) * 1000
    names = [item["name"] for item in result["results"]]
    return dict(retrieved=names, latency_ms=round(ms, 2),
                top1=bool(names and names[0] in expected),
                recall=len(set(names) & set(expected)) / len(expected))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8774")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases = [(q, "both", [ENC+n for n in expected]) for q, expected in CASES] + RELATIONS
    rows, summary = [], {}
    with httpx.Client(base_url=args.base, timeout=180) as client:
        meta = client.post("/index", json={"url": "https://github.com/pallets/itsdangerous"}).raise_for_status().json()
        if meta["commit"] != "672971d66a2ef9f85151e53283113f33d642dabd":
            raise SystemExit("Sample has changed. Review reference labels before comparing.")
        for i, (q, direction, expected) in enumerate(cases):
            row = dict(query=q, expected=expected, direction=direction,
                       group="lookup" if direction == "both" else "dependency")
            for path in (["search", "ask"] if i % 2 == 0 else ["ask", "search"]):
                row[path] = measure(client, meta["snapshot"], q, direction, expected, path)
            rows.append(row)
    for group in ("lookup", "dependency"):
        summary[group] = {}
        for path in ("search", "ask"):
            scores = [r[path] for r in rows if r["group"] == group]
            summary[group][path] = dict(top1=mean(s["top1"] for s in scores),
                recall_at_5=round(mean(s["recall"] for s in scores), 4),
                median_ms=median(s["latency_ms"] for s in scores))
    report = dict(**meta, summary=summary, cases=rows)
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
