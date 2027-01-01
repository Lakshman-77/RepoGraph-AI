import io
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import httpx

from repograph.api import app, download
from fastapi import HTTPException

SHA = "b" * 40


def archive(files):
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        for name, data in files.items():
            z.writestr("demo-main/" + name, data)
    return stream.getvalue()


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def post(self, url="https://github.com/org/demo.git"):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.post("/analyze", json={"url": url})

    async def test_snapshot(self):
        data = archive({
            "src/demo/cart.py": "from .tax import rate\ndef total(): return rate()",
            "src/demo/tax.py": "from typing import overload\n@overload\ndef rate(): ...\ndef rate(): return 8",
            "src/demo/model.py": "class Cart: pass",
            ".venv/library.py": "def hidden(): pass",
            "bad.py": "def",
        })
        with patch("repograph.api.fetch", return_value=(SHA, data)) as fetch:
            response = await self.post()
        fetch.assert_called_once_with("org/demo")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["stats"], dict(python_files=4, indexed_files=3, classes=1,
                                             functions=2, call_sites=1))
        self.assertEqual(body["calls"][0]["callee"], "demo.tax.rate")
        self.assertEqual(body["calls"][0]["url"],
                         f"https://github.com/org/demo/blob/{SHA}/src/demo/cart.py#L2")
        self.assertEqual(body["functions"][1]["line"], 4)
        self.assertEqual(body["warnings"], ["bad.py (SyntaxError)"])

    async def test_invalid_url(self):
        with patch("repograph.api.fetch") as fetch:
            for url in ["https://example.org/a/b", "https://github.com/a/..",
                        "https://github.com/a/b/tree/main", "https://github.com/a/b?key=x"]:
                self.assertEqual((await self.post(url)).status_code, 422)
            fetch.assert_not_called()

    async def test_bad_snapshots(self):
        for data in [b"oops", archive({"../a.py": ""}), archive({"large.py": " " * 524289})]:
            with patch("repograph.api.fetch", return_value=(SHA, data)):
                self.assertEqual((await self.post()).status_code, 422)

    async def test_no_python(self):
        with patch("repograph.api.fetch", return_value=(SHA, archive({"README.md": ""}))):
            self.assertIn("No supported", (await self.post()).json()["warnings"][0])

    def test_download_errors(self):
        for status, expected in [(404, 404), (403, 429), (302, 502), (200, 413)]:
            transport = httpx.MockTransport(lambda req: httpx.Response(status, content=b"123"))
            with httpx.Client(transport=transport) as client, self.assertRaises(HTTPException) as error:
                download(client, "https://example.org", 2, "application/zip")
            self.assertEqual(error.exception.status_code, expected)
