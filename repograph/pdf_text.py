"""Isolated PDF text extraction. Do not render, open embedded files or run scripts."""

import io
import json
import sys


def main():
    if sys.platform == "linux":
        import resource

        limit = 384 * 1024**2
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    from pypdf import PdfReader

    document = PdfReader(io.BytesIO(sys.stdin.buffer.read(6 * 1024**2)))
    pages = []
    total = len(document.pages)
    for i, page in enumerate(document.pages[:80], 1):
        text = page.extract_text().strip()
        if text:
            pages.append((i, text[:8000], len(text) > 8000 or total > 80))
    print(json.dumps(pages))


if __name__ == "__main__":
    main()
