"""Bounded, read-only extraction. Never evaluate notebooks or store CSV records."""

import csv
import io
import json
import re
import subprocess
import sys

FORMATS = {".ipynb": "Notebook", ".csv": "CSV", ".tsv": "TSV", ".pdf": "PDF"}
# Collect scalar metrics and compact summaries only. Skip HTML, pictures, tables and arbitrary stdout.
METRIC = re.compile(
    r"""(?ix)^\s*(?:[✓→]\s*)?(?:
(?:[\w ()/.-]+[–-]\s*)?(?:best\s+|final\s+)?(?:test|val(?:idation)?|train)?\s*(?:accuracy|precision|recall|f1)(?:\s*\(\w+\))?\s*[:=]\s*[\d.]+%?|
(?:dataset|train|test|val|pca\d*|original)?\s*shape\s*:\s*\(\s*\d+,\s*\d+\)|
(?:original|remaining)\s+rows:\s*\d+|
(?:standard\s+)?pca\d*\s*\(\d+%\s+variance\):|
(?:variance\s+explained|total\s+features)\s*:\s*[\d.]+|
(?:n_estimators|max_depth|min_samples_leaf|learning_rate|C)\s*[:=]\s*(?:None|\d[\w.,= ]*)|
(?:best\s+param(?:eter)?s|config|overall\s+best)\s*:\s*.+|
\d+\.\s+[\w ()/-]+:\s*0\.\d+
)\s*$"""
)


def joined(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return "".join(value)
    return ""


def notebook(data):
    doc = json.loads(data)
    if not isinstance(doc, dict) or not isinstance(doc.get("cells"), list):
        raise ValueError
    for i, cell in enumerate(doc["cells"], 1):
        if not isinstance(cell, dict):
            continue
        kind = cell.get("cell_type")
        if kind not in ("code", "markdown"):
            continue
        source = joined(cell.get("source")).rstrip()
        if not source:
            continue
        clipped = len(source) > 12000
        yield f"Cell {i} · {kind}", i, source[:12000], clipped
        metrics = []
        for output in cell.get("outputs") or []:
            if not isinstance(output, dict) or output.get("output_type") != "stream":
                continue
            for line in joined(output.get("text")).splitlines():
                if len(line) <= 250 and METRIC.fullmatch(line):
                    metrics.append(line.strip())
        if metrics:
            yield f"Cell {i} · saved output", i, "\n".join(metrics[:250]), len(
                metrics
            ) > 250


def table(data, suffix):
    reader = csv.reader(
        io.StringIO(data.decode("utf-8-sig"), newline=""),
        delimiter="," if suffix == ".csv" else "\t",
        strict=True,
    )
    labels = next(reader, [])
    if not labels or len(labels) > 512:
        raise ValueError
    size = 0
    uneven = 0
    years = [i for i, v in enumerate(labels) if v.strip().lower() == "year"]
    year_min, year_max = 10000, 0
    for row in reader:
        if not any(v.strip() for v in row):
            continue
        size += 1
        uneven += len(row) != len(labels)
        if len(years) == 1 and len(row) == len(labels):
            value = row[years[0]].strip()
            if re.fullmatch(r"[1-9][0-9]{3}", value):
                year_min = min(year_min, int(value))
                year_max = max(year_max, int(value))
            elif value:
                years = []
    # Treat the first record as a header, redact numeric and suspiciously long fields.
    header = [
        (
            v.strip()
            if len(v) <= 90 and re.fullmatch(r"[\w .()/%+:-]*[a-zA-Z][\w .()/%+:-]*", v)
            else "(unnamed)"
        )
        for v in labels[:60]
    ]
    text = (
        f"{size:,} nonempty data rows × {len(labels)} columns (first record treated as header). Columns: "
        + ", ".join(header)
    )
    if year_max and years and not uneven:
        text += f". Year range: {year_min} to {year_max}"
    if uneven:
        text += f". {uneven} rows have a different width."
    yield "Table summary", 1, text, len(labels) > 60


def pdf(data):
    # A separate short-lived process enforces memory and CPU limits on Linux.
    proc = subprocess.run(
        [sys.executable, "-m", "repograph.pdf_text"],
        input=data,
        capture_output=True,
        timeout=5,
        check=True,
    )
    for page, text, cut in json.loads(proc.stdout):
        yield f"Page {page}", page, text, cut


def extract(archive, entry, path, rows, warnings, budget):
    suffix = path.suffix.lower()
    if suffix == ".pdf" and sys.platform == "emscripten":
        warnings.append(f"{path} (PDF extraction requires the local application)")
        return
    if (
        entry.file_size > min(budget[0], 6 * 1024**2)
        or budget[1] <= 0
        or budget[2] <= 0
    ):
        warnings.append(f"{path} (outside document budget)")
        return
    budget[0] -= entry.file_size
    budget[1] -= 1
    before = len(rows)
    try:
        data = archive.read(entry)
        parts = (
            notebook(data)
            if suffix == ".ipynb"
            else pdf(data) if suffix == ".pdf" else table(data, suffix)
        )
        partial = False
        for name, number, body, cut in parts:
            partial |= cut
            if len(rows) >= 30000 or len(body) > budget[2]:
                partial = True
                break
            rows.append((str(path), name, number, body.replace("\0", " ")))
            budget[2] -= len(body)
        if len(rows) == before:
            raise ValueError
        if partial:
            warnings.append(f"{path} (partial document extraction)")
    except (
        ValueError,
        UnicodeError,
        csv.Error,
        TypeError,
        RecursionError,
        subprocess.SubprocessError,
        OSError,
    ):
        del rows[before:]
        warnings.append(f"{path} (no readable content or document limit reached)")
