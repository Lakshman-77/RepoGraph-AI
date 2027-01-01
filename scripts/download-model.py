"""Fetch the pinned quantized model in resumable chunks and verify its digest."""

import hashlib
import argparse
from pathlib import Path
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

URL = "https://huggingface.co/bartowski/Qwen2.5-3B-Instruct-GGUF/resolve/f302c64a2269a69fb27b2f9473b362f5bb8e78d8/Qwen2.5-3B-Instruct-Q4_K_M.gguf"
DIGEST = "9c9f56a391a3abbd5b89d0245bf6106081bcc3173119d4229235dd9d23253f94"
SIZE = 1929903264
BLOCK = 32 * 1024**2
ROOT = Path(__file__).resolve().parents[1] / ".models/chat"


def fetch(start):
    end = min(start + BLOCK, SIZE) - 1
    path = ROOT / f"{start}.part"
    if not path.exists() or path.stat().st_size != end - start + 1:
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--retry",
                "4",
                "--max-time",
                "600",
                "--max-filesize",
                str(BLOCK),
                "-r",
                f"{start}-{end}",
                URL,
                "-o",
                str(path),
            ],
            check=True,
        )
    if path.stat().st_size != end - start + 1:
        raise ValueError(f"Incomplete model download at {start}")
    return path


def verify(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024**2), b""):
            digest.update(block)
    return digest.hexdigest() == DIGEST


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--coder", action="store_true", help="Use the larger Qwen2.5 Coder 7B model"
    )
    if parser.parse_args().coder:
        URL = "https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/13fb94bfda8c8cf22497dc57b78f391a9acb426a/qwen2.5-coder-7b-instruct-q4_k_m.gguf"
        SIZE = 4683073536
        DIGEST = "509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c"
        ROOT = ROOT.parent / "coder"
    ROOT.mkdir(parents=True, exist_ok=True)
    output = ROOT / "model.gguf"
    if output.exists() and verify(output):
        print("Local model verified")
    else:
        with ThreadPoolExecutor(6) as pool:
            pieces = list(pool.map(fetch, range(0, SIZE, BLOCK)))
        temp = ROOT / "download.tmp"
        with temp.open("wb") as stream:
            for piece in pieces:
                with piece.open("rb") as source:
                    shutil.copyfileobj(source, stream)
        if not verify(temp):
            raise ValueError(
                "Model checksum mismatch. Remove the downloaded .part files and retry."
            )
        temp.replace(output)
        for piece in pieces:
            piece.unlink()
        print("Local model downloaded and verified")
