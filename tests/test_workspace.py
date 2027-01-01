import unittest
from unittest.mock import patch

import httpx

from repograph.api import app
from test_api import SHA, archive


class WorkspaceTests(unittest.IsolatedAsyncioTestCase):
    async def test_single_commit_for_graph_and_index(self):
        data = archive({"sample.py": "def read(): return 2\ndef load(): return read()"})
        with patch("repograph.api.fetch", return_value=(SHA, data)) as fetch, \
             patch("repograph.api.run_search_task", return_value={"snapshot": "1"*64}) as index:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://local") as client:
                response = await client.post("/workspace", json={"url": "https://github.com/test/demo"})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        fetch.assert_called_once_with("test/demo")
        self.assertEqual(result["commit"], SHA)
        self.assertEqual(result["inventory"]["files"], ["sample.py"])
        self.assertNotIn("project", result)
        self.assertEqual(index.call_args.args[1:], ("test/demo", SHA, result["functions"], result["calls"]))
        self.assertEqual(result["calls"][0]["line"], 2)
        self.assertEqual(result["functions"][0]["code"], ["def load(): return read()"])

    async def test_invalid_url_never_indexed(self):
        with patch("repograph.api.run_search_task") as index:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://local") as client:
                response = await client.post("/workspace", json={"url": "https://example.org/repo"})
        self.assertEqual(response.status_code, 422)
        index.assert_not_called()
