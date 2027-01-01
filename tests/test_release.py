import unittest
from unittest.mock import patch
import httpx

from repograph import __version__
from repograph.api import app


class ReleaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_health_does_not_require_models_or_db(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://local") as client:
            result = await client.get("/healthz")
            self.assertEqual(result.json(), {"status": "ok", "version": __version__})

    async def test_missing_static_bundle(self):
        with patch("repograph.api.WEB") as web:
            web.__truediv__.return_value.is_file.return_value = False
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://local") as client:
                for path in ("/readyz", "/"):
                    self.assertEqual((await client.get(path)).status_code, 503)

    async def test_html_revalidates_after_asset_changes(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as folder, patch("repograph.api.WEB", Path(folder)):
            (Path(folder) / "index.html").write_text("new entry")
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://local") as client:
                response = await client.get("/")
                self.assertIn("no-cache", response.headers["cache-control"])
