"""Package only the pinned public example and the source-analysis runtime."""

from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from repograph.snapshot import inspect
from repograph.overview import describe

here = Path(__file__).resolve().parent
out = Path("web/dist")
meta = json.loads(Path("repograph/sample.json").read_text())
sha = meta["commit"]
data = Path(sys.argv[1]).read_bytes()
with ZipFile(BytesIO(data)) as archive:
    prefix = f"itsdangerous-{sha}/"
    if archive.comment.decode() != sha or meta["repository"] != "pallets/itsdangerous":
        raise ValueError("Wrong demo revision")
    (out / "itsdangerous-license.txt").write_bytes(archive.read(prefix + "LICENSE.txt"))
    project = inspect(data, include_source=True)["project"]
    inventory = describe(meta["repository"], sha, project["rows"])
    files = {
        name: archive.read(prefix + name).decode("utf-8-sig").splitlines()
        for name in inventory["files"]
    }
meta.update(
    demo=True,
    snapshot=sha,
    graph=project["graph"],
    inventory=inventory,
    assistant_files=len(files),
)
(out / "demo.json").write_text(json.dumps(meta))
(out / "sources.json").write_text(json.dumps(files))
with ZipFile(out / "engine.zip", "w", ZIP_DEFLATED) as z:
    for path in sorted(Path("repograph").glob("*.py")):
        z.write(path)
    z.write(here / "assistant.py", "assistant.py")
    z.writestr(
        "snapshot.json",
        json.dumps(dict(repository=meta["repository"], commit=sha, project=project)),
    )
shutil.copy(here / "worker.js", out)
for name in (
    "pyodide.js",
    "pyodide.asm.js",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
):
    shutil.copy(here / "node_modules" / "pyodide" / name, out)
