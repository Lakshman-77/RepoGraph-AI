"""Local API for small public Python projects."""
import json
from functools import partial
from pathlib import Path
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import re
import subprocess
import sys
from threading import BoundedSemaphore
from urllib.parse import quote

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from . import __version__

app = FastAPI(title="RepoGraph AI", version=__version__)
slots = BoundedSemaphore(2)
MAX_DOWNLOAD = 10 * 1024**2
URL = re.compile(r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,104})/?")


@app.get("/healthz")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/readyz")
def ready():
    """Check the static build and database without loading a model."""
    if not (WEB / "index.html").is_file():
        raise HTTPException(503, "Frontend build missing")
    from .search import connect
    def probe():
        with connect() as db:
            db.execute("SELECT '[1,0]'::vector <=> '[1,0]'::vector").fetchone()
        return {"status": "ready", "version": __version__}
    return run_search_task(probe)


class Repository(BaseModel):
    url: str = Field(max_length=180, examples=["https://github.com/pallets/itsdangerous"])


def download(client, url, limit, accept):
    with client.stream("GET", url, headers={"Accept": accept, "Accept-Encoding": "identity"}) as r:
        if r.status_code == 404:
            raise HTTPException(404, "Public repository or commit not found")
        if r.status_code in (403, 429):
            raise HTTPException(429, "GitHub denied the request or rate limited this client")
        if r.status_code != 200:
            raise HTTPException(502, f"GitHub returned HTTP {r.status_code}")
        payload = bytearray()
        for chunk in r.iter_bytes():
            if len(payload) + len(chunk) > limit:
                raise HTTPException(413, "GitHub response exceeds the download limit")
            payload.extend(chunk)
        return bytes(payload)


def fetch(repo):
    try:
        with httpx.Client(timeout=15, follow_redirects=False) as client:
            sha = download(client, f"https://api.github.com/repos/{repo}/commits/HEAD",
                           128, "application/vnd.github.sha").strip()
            if not re.fullmatch(rb"[0-9a-f]{40}", sha):
                raise HTTPException(502, "Invalid GitHub revision")
            commit = sha.decode()
            data = download(client, f"https://codeload.github.com/{repo}/zip/{commit}",
                            MAX_DOWNLOAD, "application/zip")
            return commit, data
    except httpx.TimeoutException:
        raise HTTPException(504, "GitHub timed out")
    except httpx.HTTPError:
        raise HTTPException(502, "Cannot reach GitHub")


def parse_snapshot(data, include_source=False):
    try:
        cmd = [sys.executable, "-m", "repograph.snapshot"]
        if include_source:
            cmd.append("--source")
        worker = subprocess.run(cmd,
                                input=data, capture_output=True, timeout=15, check=True)
        report = json.loads(worker.stdout)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Analysis exceeded 15 seconds")
    except (subprocess.CalledProcessError, ValueError):
        raise HTTPException(422, "Could not analyze snapshot")
    if "error" in report:
        raise HTTPException(422, report["error"])
    return report


def load_repository(request, include_source=False):
    match = URL.fullmatch(request.url)
    if not match:
        raise HTTPException(422, "Use https://github.com/owner/repository")
    owner, name = match.groups()
    name = name.removesuffix(".git")
    if not name.strip(".") or len(name) > 100:
        raise HTTPException(422, "Invalid repository name")
    repo = f"{owner}/{name}"
    if not slots.acquire(blocking=False):
        raise HTTPException(503, "Both analysis slots are busy")
    try:
        sha, data = fetch(repo)
        report = parse_snapshot(data, include_source)
    finally:
        slots.release()
    return repo, sha, report


@app.post("/analyze")
def analyze_repository(request: Repository):
    """Resolve public GitHub HEAD and trace supported functions and methods."""
    repo, sha, report = load_repository(request)
    base = f"https://github.com/{repo}/blob/{sha}/"
    files = {}
    for fn in report["functions"]:
        files[fn["name"]] = base + quote(fn["file"])
        fn["url"] = files[fn["name"]] + f"#L{fn['line']}"
    for call in report["calls"]:
        call["url"] = files[call["caller"]] + f"#L{call['line']}"
    if not report["stats"]["indexed_files"] and not report["stats"].get("web_files"):
        report["warnings"].append("No supported Python, JavaScript or TypeScript files were indexed.")
    return dict(repository=repo, commit=sha, **report)


class SearchQuery(BaseModel):
    snapshot: str = Field(pattern=r"^[0-9a-f]{64}$")
    query: str = Field(min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)


search_slot = BoundedSemaphore(1)


def run_search_task(task, *args):
    """Keep the local CPU model and single-connection demo database serialized."""
    if not search_slot.acquire(timeout=30):
        raise HTTPException(503, "Search is busy. Retry shortly.")
    try:
        import psycopg
        try:
            return task(*args)
        except psycopg.Error:
            raise HTTPException(503, "Check the PostgreSQL connection and vector extension")
        except OSError:
            raise HTTPException(503, "Embedding model unavailable. Check the local cache.")
        except ValueError as error:
            raise HTTPException(422, str(error))
    except ImportError:
        raise HTTPException(503, "Install requirements-search.txt to enable semantic search")
    finally:
        search_slot.release()


@app.post("/index")
def create_index(request: Repository):
    """Embed supported functions, classes and methods from GitHub and return a snapshot ID for search."""
    from .search import index
    repo, sha, report = load_repository(request, include_source=True)
    result = run_search_task(partial(index, project=report.pop("project", None)), repo, sha, report["functions"], report["calls"])
    return dict(repository=repo, commit=sha, warnings=report["warnings"], **result)


@app.post("/search")
def search_code(request: SearchQuery):
    """Rank definitions by semantic, lexical and call graph evidence."""
    from .search import retrieve
    query = request.query.strip()
    if not query:
        raise HTTPException(422, "Enter a search query")
    results = run_search_task(partial(retrieve, hybrid=True), request.snapshot, query, request.limit)
    if not results:
        raise HTTPException(404, "Snapshot not found. Run POST /index first.")
    return dict(snapshot=request.snapshot, query=query, results=results)


class AutoQuery(SearchQuery):
    target: str | None = Field(default=None, max_length=512)
    depth: int = Field(default=2, ge=1, le=4)
    generate: bool = False


class GraphQuery(AutoQuery):
    direction: str = Field(default="both", pattern="^(callers|callees|both)$")


@app.post("/route")
def route_question(request: AutoQuery):
    """Select symbol lookup, semantic retrieval, directed calls or hybrid impact analysis."""
    from .router import route
    query = request.query.strip()
    if not query:
        raise HTTPException(422, "Enter a question")
    result = run_search_task(route, request.snapshot, query, request.target,
                             request.depth, request.limit, request.generate)
    if result is None:
        raise HTTPException(404, "Unknown snapshot. Run POST /index first.")
    return dict(snapshot=request.snapshot, query=query, **result)


@app.post("/ask")
def ask_code(request: GraphQuery):
    """Trace static Python calls and optionally summarize retrieved code locally."""
    from .graph import ask
    query = request.query.strip()
    if not query:
        raise HTTPException(422, "Enter a question")
    answer = run_search_task(ask, request.snapshot, query, request.target, request.direction,
                             request.depth, request.limit, request.generate)
    if answer is None:
        raise HTTPException(404, "Unknown snapshot. Run POST /index first.")
    return dict(snapshot=request.snapshot, query=query, **answer)


@app.get("/explore", include_in_schema=False)
def explore():
    return FileResponse(Path(__file__).with_name("explore.html"))


@app.post("/workspace")
def workspace(request: Repository):
    """Build the index and explorer from the same commit, with numbered source."""
    from .overview import describe
    from .search import index
    repo, sha, report = load_repository(request, include_source=True)
    project = report.pop("project")
    project["workspace"] = report.copy()
    report["graph"] = project["graph"]
    report["inventory"] = describe(repo, sha, project["rows"])
    result = run_search_task(partial(index, project=project), repo, sha, report["functions"], report["calls"])
    return dict(repository=repo, commit=sha, **report, **result)


@app.get("/demo")
def demo():
    """Serve the pinned public example used in the regression set."""
    from .overview import describe
    from .search import connect, index, snapshot_id

    def prepare():
        meta = json.loads(Path(__file__).with_name("sample.json").read_text())
        snapshot = meta["snapshot"] = snapshot_id(meta["repository"],meta["commit"])
        with connect() as db:
            stored = db.execute("SELECT blocks FROM repograph_projects WHERE snapshot=%s",
                                (snapshot,)).fetchone()
        project = json.loads(stored[0]) if stored else {}
        if project.get("graph", {}).get("version") != 4:
            repo, sha = meta["repository"], meta["commit"]
            try:
                with httpx.Client(timeout=20) as client:
                    data = download(client, f"https://codeload.github.com/{repo}/zip/{sha}",
                                    MAX_DOWNLOAD, "application/zip")
            except httpx.HTTPError:
                raise HTTPException(502, "Could not download the demo repository")
            parsed = parse_snapshot(data, include_source=True)
            meta.update(index(repo, sha, parsed["functions"], parsed["calls"], parsed["project"]))
            project = parsed["project"]
        rows = project["rows"]
        meta["demo"] = True
        meta["graph"] = project["graph"]
        meta["inventory"] = describe(meta["repository"], meta["commit"], rows)
        meta["assistant_files"] = len(meta["inventory"]["files"])
        return meta

    return run_search_task(prepare)


WEB = Path(__file__).resolve().parents[1] / "web" / "dist"


@app.get("/", include_in_schema=False)
def frontend():
    if not (WEB / "index.html").is_file():
        raise HTTPException(503, "Build the frontend with npm run build --prefix web")
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache, must-revalidate"})


app.mount("/assets", StaticFiles(directory=WEB / "assets", check_dir=False), name="assets")


class ChatQuery(SearchQuery):
    source_only: bool = False
    previous: str = Field(default="", max_length=500)


@app.post("/chat")
def chat(request: ChatQuery, stream: bool = False):
    """Answer from a single indexed commit. Release the search slot during generation."""
    from .chat import answer, context
    query = request.query.strip()
    if not query:
        raise HTTPException(422, "Enter a question")
    ctx = run_search_task(context, request.snapshot, query, request.previous, request.source_only)
    if ctx is None:
        raise HTTPException(404, "Reopen the GitHub URL to build the assistant index.")
    def result():
        return dict(query=query, snapshot=request.snapshot, **answer(ctx,query,request.previous, source_only=request.source_only))

    if stream:
        def records():
            yield json.dumps({"preview": ctx[1] if ctx[0] != "graph" else []}) + "\n"
            yield json.dumps(result()) + "\n"
        return StreamingResponse(records(), media_type="application/x-ndjson")
    return result()


@app.get("/overview/{snapshot}")
def repository_overview(snapshot: str):
    """File inventory for one indexed revision, without returning full file bodies."""
    from .overview import overview
    if not re.fullmatch("[0-9a-f]{64}", snapshot):
        raise HTTPException(422, "Invalid snapshot")
    data = run_search_task(overview, snapshot)
    if data is None:
        raise HTTPException(404, "Reopen the repository to refresh the file inventory.")
    return data


def snapshot_result(snapshot, task, *args):
    if not re.fullmatch("[0-9a-f]{64}", snapshot):
        raise HTTPException(422, "Invalid snapshot")
    result = run_search_task(task, snapshot, *args)
    if result is None:
        raise HTTPException(404, "Snapshot or file unavailable. Analyze the repository again.")
    return result


@app.get("/workspace/{snapshot}")
def resume_workspace(snapshot: str):
    from .workspaces import reopen
    return snapshot_result(snapshot, reopen)


@app.get("/source/{snapshot}")
def indexed_source(snapshot: str, path: str):
    from .workspaces import source
    return snapshot_result(snapshot, source, path)
