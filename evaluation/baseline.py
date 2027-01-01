"""Small regression set designed after exploratory queries, not a held-out test."""
import json
import statistics
import time
from pathlib import Path
import httpx

CASES = [
    ("Where is data encoded and decoded?", ["base64_encode", "base64_decode"]),
    ("How is base64 decoded?", ["base64_decode"]),
    ("Convert an integer to bytes", ["int_to_bytes"]),
    ("Convert text to bytes", ["want_bytes"]),
    ("Turn bytes into an integer", ["bytes_to_int"]),
]


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8774")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = []
    with httpx.Client(base_url=args.base, timeout=180) as client:
        meta = client.post("/index", json={"url": "https://github.com/pallets/itsdangerous"}).raise_for_status().json()
        for query, names in CASES:
            expected = ["itsdangerous.encoding." + name for name in names]
            start = time.perf_counter()
            response = client.post("/search", json=dict(snapshot=meta["snapshot"], query=query,
                                                         limit=5)).raise_for_status().json()
            elapsed = (time.perf_counter() - start) * 1000
            ranked = [item["name"] for item in response["results"]]
            rows.append(dict(query=query, expected=expected, retrieved=ranked,
                             first_hit=ranked[0] in expected,
                             recall_at_5=len(set(expected) & set(ranked)) / len(expected),
                             latency_ms=round(elapsed, 2)))
    report = dict(**meta, top_1_hit_rate=statistics.mean(r["first_hit"] for r in rows),
                  mean_recall_at_5=statistics.mean(r["recall_at_5"] for r in rows),
                  median_search_ms=statistics.median(r["latency_ms"] for r in rows), cases=rows)
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(output + "\n")
    print(output)


if __name__ == "__main__":
    main()
