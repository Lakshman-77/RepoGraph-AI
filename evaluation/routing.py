"""Compare the automatic router and vector search using identical question payloads."""
from pathlib import Path
import argparse
import json
from statistics import mean, median
from time import perf_counter

import httpx
from baseline import CASES
from compare import ENC, RELATIONS, TEST

SAMPLE = json.loads(Path(__file__).with_name("comparison.json").read_text())
QUESTIONS = [(q, "semantic", None, [ENC+n for n in names]) for q, names in CASES]
QUESTIONS += [(q, "hybrid" if "change" in q else "graph", d, labels)
              for q, d, labels in RELATIONS]
QUESTIONS += [
    ("Where is base64_decode defined?", "symbol", None, [ENC+"base64_decode"]),
    ("Find the definition of int_to_bytes()", "symbol", None, [ENC+"int_to_bytes"]),
    ("What could break if I change encoding?", "hybrid", "callers",
     [TEST+"test_int_bytes", TEST+"test_base64", TEST+"test_base64_bad",
      TEST+"test_want_bytes", "itsdangerous.signer._make_keys_list"]),
]


def run(client):
    rows = []
    for i, (question, strategy, direction, labels) in enumerate(QUESTIONS):
        payload = dict(snapshot=SAMPLE["snapshot"], query=question, limit=5)
        row = dict(question=question, expected=strategy, direction=direction, labels=labels)
        for path in (["route", "search"] if i % 2 else ["search", "route"]):
            start = perf_counter()
            response = client.post("/"+path, json=payload).raise_for_status().json()
            ms = (perf_counter()-start)*1000
            names = [item["name"] for item in response["results"]]
            row[path] = dict(names=names, recall=len(set(names)&set(labels))/len(labels),
                             top1=bool(names and names[0] in labels), ms=round(ms, 2))
            if path == "route":
                row["selected"] = response["strategy"]
                row["selected_direction"] = response.get("direction")
                row["correct"] = (row["selected"], row["selected_direction"]) == (strategy, direction)
        rows.append(row)
    summary = dict(correct=sum(r["correct"] for r in rows), questions=len(rows))
    for path in ("search", "route"):
        summary[path] = dict(recall_at_5=round(mean(r[path]["recall"] for r in rows), 4),
                             top1=round(mean(r[path]["top1"] for r in rows), 4),
                             median_ms=median(r[path]["ms"] for r in rows))
    return dict(snapshot=SAMPLE["snapshot"], commit=SAMPLE["commit"], summary=summary, cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8774")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with httpx.Client(base_url=args.base, timeout=120) as client:
        report = run(client)
    print(json.dumps(report["summary"], indent=2))
    if args.output:
        args.output.write_text(json.dumps(report, indent=2)+"\n")
