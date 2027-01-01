"""Compare repeated measurements per question so improvements cannot hide regressions."""

import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(report):
    attempts = set()
    scores = Counter()
    for row in report["runs"]:
        key = (
            row["repository"],
            row["commit"],
            row["group"],
            row["query"],
            tuple((c["pattern"], c["file"], c["line"]) for c in row["checks"]),
        )
        attempt = (key, row["attempt"])
        if attempt in attempts:
            raise ValueError("Duplicate attempt for " + row["query"])
        attempts.add(attempt)
        scores[key] += int(row["passed"])
    return attempts, scores


def compare(before, after):
    expected, old = summarize(before)
    actual, new = summarize(after)
    if expected != actual or not expected:
        raise ValueError(
            "Use the same questions, pins, checks and attempts for both reports."
        )
    return [(key[3], old[key], new[key]) for key in old if old[key] != new[key]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument(
        "--baseline",
        type=Path,
        default=Path(__file__).with_name("quality-results.json"),
    )
    args = parser.parse_args()
    changes = compare(
        json.loads(args.baseline.read_text()), json.loads(args.candidate.read_text())
    )
    for question, old, new in changes:
        print(f"{old} → {new} passes · {question}")
    if not changes:
        print("Same pass counts on every question.")
    if any(new < old for _, old, new in changes):
        raise SystemExit(
            "At least one question regressed. Inspect its answers and citations."
        )
