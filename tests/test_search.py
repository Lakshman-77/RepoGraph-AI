import re
import unittest
from unittest.mock import patch

import httpx

from repograph.api import app
from repograph.search import chunks


def tokenize(code, **kwargs):
    return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", code)]}


class SearchTests(unittest.IsolatedAsyncioTestCase):
    def test_window_lines_overlap_and_tail(self):
        fn = dict(name="tax.total", file="tax.py", line=10, code=[str(i) for i in range(354)])
        pieces = list(chunks([fn], tokenize))
        self.assertEqual([(p["first"], p["last"]) for p in pieces],
                         [(10, 201), (170, 361), (330, 363)])
        self.assertEqual(pieces[-1]["snippet"].splitlines(), fn["code"][320:])

    def test_short_functions_remain_separate(self):
        fn = dict(name="tax.a", file="tax.py", line=1, code=["def a(): pass"])
        self.assertEqual(len(list(chunks([fn, fn], tokenize))), 2)

    async def post(self, **kwargs):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://test") as client:
            return await client.post("/search", json=kwargs)

    async def test_invalid_input(self):
        for bad in [dict(snapshot="short"), dict(limit=21), dict(query="  ")]:
            data = dict(snapshot="b"*64, query="decode")
            data.update(bad)
            self.assertEqual((await self.post(**data)).status_code, 422)

    async def test_snapshot_not_found(self):
        with patch("repograph.api.run_search_task", return_value=[]):
            response = await self.post(snapshot="a"*64, query="decode")
            self.assertEqual(response.status_code, 404)
