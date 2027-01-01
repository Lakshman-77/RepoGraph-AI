"""Revision-scoped vectors and hybrid search. Isolate each repository revision and embedding configuration."""

from bisect import bisect_right
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.parse import quote

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
VERSION = f"{MODEL}@{REVISION}:symbols-hybrid-v3"
LOCAL_DB = "postgresql://postgres@127.0.0.1:55439/postgres?sslmode=disable"


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer

    local = Path(".models/minilm")
    if (local / "model.safetensors").is_file():
        return SentenceTransformer(str(local), device="cpu", local_files_only=True)
    return SentenceTransformer(MODEL, revision=REVISION, device="cpu")


def chunks(functions, tokenizer):
    """Keep short definitions intact and overlap longer windows by 32 tokens."""
    for fn in functions:
        code = "\n".join(fn["code"])
        offsets = tokenizer(
            code,
            add_special_tokens=False,
            truncation=False,
            return_offsets_mapping=True,
            verbose=False,
        )["offset_mapping"]
        breaks = [i for i, char in enumerate(code) if char == "\n"]
        for start in range(0, len(offsets), 160):
            stop = min(start + 192, len(offsets))
            left, right = offsets[start][0], offsets[stop - 1][1]
            snippet = code[left:right]
            name = " ".join(fn["name"].split(".")[-2:]).replace("_", " ")[:90]
            yield dict(
                name=fn["name"],
                file=fn["file"],
                snippet=snippet,
                first=fn["line"] + bisect_right(breaks, left),
                last=fn["line"] + bisect_right(breaks, right - 1),
                text=name + "\n" + snippet,
            )
            if stop == len(offsets):
                break


def connect():
    import psycopg

    db = psycopg.connect(
        os.getenv("REPOGRAPH_DATABASE_URL", LOCAL_DB),
        connect_timeout=4,
        prepare_threshold=None,
    )
    try:
        db.execute("CREATE EXTENSION IF NOT EXISTS vector")
        db.execute(
            """CREATE TABLE IF NOT EXISTS repograph_chunks (
            snapshot text NOT NULL, position int NOT NULL, repo text NOT NULL,
            revision text NOT NULL, symbol text NOT NULL, path text NOT NULL,
            first_line int NOT NULL, last_line int NOT NULL, snippet text NOT NULL,
            embedding vector(384) NOT NULL, PRIMARY KEY(snapshot, position))"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS repograph_projects (
            snapshot text PRIMARY KEY, repo text, revision text, blocks text)"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS repograph_calls (
            snapshot text NOT NULL, caller text NOT NULL, callee text NOT NULL,
            line int NOT NULL, PRIMARY KEY(snapshot, caller, callee, line))"""
        )
        return db
    except Exception:
        db.close()
        raise


def definitions_for_index(functions, project):
    """Keep full existing function sources, add graph-only methods and class previews."""
    unique = {(f["file"], f["name"]): f for f in functions}
    for node in ((project or {}).get("graph") or {}).get("symbols", []):
        if node.get("code") and node["kind"] in {"method", "class", "function"}:
            unique.setdefault((node["file"], node["name"]), node)
    return list(unique.values())


def snapshot_id(repo, sha):
    return sha256(f"{repo.lower()}:{sha}:{VERSION}".encode()).hexdigest()


def index(repo, sha, functions, calls, project=None):
    functions = definitions_for_index(functions, project)
    key = snapshot_id(repo,sha)
    model = encoder() if functions else None
    pieces = []
    for item in chunks(functions, model.tokenizer) if functions else ():
        pieces.append(item)
        if len(pieces) > 1000:
            raise ValueError("Demo limit exceeded (1000 chunks)")
    if not pieces and not (project and project["rows"]):
        raise ValueError("No supported source files to index")
    vectors = (
        model.encode(
            [c["text"] for c in pieces],
            normalize_embeddings=True,
            show_progress_bar=False,
            batch_size=16,
        )
        if pieces
        else []
    )
    with connect() as db:
        if project:
            db.execute(
                """INSERT INTO repograph_projects VALUES (%s,%s,%s,%s)
                ON CONFLICT (snapshot) DO UPDATE SET blocks=excluded.blocks""",
                (key, repo, sha, json.dumps(project)),
            )
        db.execute("DELETE FROM repograph_chunks WHERE snapshot = %s", (key,))
        for i, (c, vector) in enumerate(zip(pieces, vectors, strict=True)):
            db.execute(
                """INSERT INTO repograph_chunks VALUES
                (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::vector)""",
                (
                    key,
                    i,
                    repo,
                    sha,
                    c["name"],
                    c["file"],
                    c["first"],
                    c["last"],
                    c["snippet"],
                    json.dumps(vector.tolist()),
                ),
            )
        db.execute("DELETE FROM repograph_calls WHERE snapshot = %s", (key,))
        db.execute(
            """INSERT INTO repograph_calls
            SELECT DISTINCT %s::text, caller, callee, line
            FROM jsonb_to_recordset(%s::jsonb) AS c(caller text, callee text, line int)""",
            (key, json.dumps(calls)),
        )
    return dict(
        snapshot=key,
        assistant_files=len({r[0] for r in (project or {}).get("rows", [])}),
        model=MODEL,
        chunks=len(pieces),
        call_sites=len(calls),
    )


def retrieve(snapshot, query, limit, *, hybrid=False):
    vector = encoder().encode(query, normalize_embeddings=True, show_progress_bar=False)
    with connect() as db:
        rows = db.execute(
            """SELECT repo, revision, symbol, path, first_line, last_line,
            snippet, 1 - (embedding <=> %s::vector) AS similarity
            FROM repograph_chunks WHERE snapshot = %s
            ORDER BY similarity DESC, position LIMIT %s""",
            (json.dumps(vector.tolist()), snapshot, 1000 if hybrid else limit),
        ).fetchall()
        if hybrid and rows:
            record = db.execute(
                "SELECT blocks::jsonb->'graph'->'calls' FROM repograph_projects WHERE snapshot=%s",
                (snapshot,),
            ).fetchone()
            graph = {"calls": record[0] or []} if record else {}
    hits = [
        dict(
            name=name,
            file=path,
            first_line=a,
            last_line=b,
            snippet=code,
            score=round(score, 6),
            url=f"https://github.com/{repo}/blob/{sha}/{quote(path)}#L{a}-L{b}",
        )
        for repo, sha, name, path, a, b, code, score in rows
    ]

    if hybrid and hits:
        from .hybrid import rank

        return rank(query, hits, graph, limit)
    return hits
