"""收藏 / 关注作者（写回 Pixiv）与启动清空逛逛扫描缓存。

    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


class FakeClient:
    refresh_token = "fake-token"

    def __init__(self):
        self.calls = []
        self.api_calls = []
        self.user = {"id": 42}

    def ensure_token(self):
        pass

    def illust_bookmark_add(self, illust_id, restrict="public", budget=None):
        self.calls.append(("bookmark", illust_id, restrict))
        return {}

    def user_follow_add(self, user_id, restrict="public", budget=None):
        self.calls.append(("follow", user_id, restrict))
        return {}

    def api_get(self, url, params=None, budget=None):
        self.api_calls.append((url, dict(params or {})))
        return {"illusts": [], "next_url": ""}


class SocialTest(unittest.TestCase):
    def setUp(self):
        self._old_client = server.STATE.client
        self._old_key = dict(server.STATE.key_data)
        self.client = FakeClient()
        server.STATE.client = self.client
        server.STATE.key_data = {"refresh_token": "fake-token"}

    def tearDown(self):
        server.STATE.client = self._old_client
        server.STATE.key_data = self._old_key

    def test_bookmark_public(self):
        result = server.api_bookmark({"id": 123})
        self.assertTrue(result["ok"])
        self.assertEqual(result["restrict"], "public")
        self.assertEqual(self.client.calls[-1], ("bookmark", 123, "public"))

    def test_bookmark_private(self):
        server.api_bookmark({"id": 456, "restrict": "private"})
        self.assertEqual(self.client.calls[-1], ("bookmark", 456, "private"))

    def test_bookmark_rejects_bad_id(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_bookmark({"id": 0})
        self.assertEqual(ctx.exception.status, 400)

    def test_bookmark_list_can_read_private(self):
        result = server.api_pbm({"restrict": "private", "next": "99"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["restrict"], "private")
        url, params = self.client.api_calls[-1]
        self.assertTrue(url.endswith("/v1/user/bookmarks/illust"))
        self.assertEqual(params["restrict"], "private")
        self.assertEqual(params["max_bookmark_id"], "99")

    def test_bookmark_list_defaults_to_public(self):
        server.api_pbm({})
        self.assertEqual(self.client.api_calls[-1][1]["restrict"], "public")

    def test_follow_author(self):
        result = server.api_user_follow({"user_id": 42})
        self.assertTrue(result["ok"])
        self.assertEqual(result["user_id"], 42)
        self.assertEqual(self.client.calls[-1], ("follow", 42, "public"))

    def test_follow_rejects_bad_id(self):
        with self.assertRaises(server.PixivError):
            server.api_user_follow({"user_id": -1})

    def test_requires_login(self):
        server.STATE.key_data = {}
        self.client.refresh_token = ""
        with self.assertRaises(server.PixivError) as ctx:
            server.api_bookmark({"id": 1})
        self.assertEqual(ctx.exception.status, 401)
        with self.assertRaises(server.PixivError) as ctx2:
            server.api_user_follow({"user_id": 1})
        self.assertEqual(ctx2.exception.status, 401)

    def test_clear_browse_scan_cache(self):
        with server.BROWSE_SCAN_LOCK:
            server.BROWSE_SCAN_CACHE[1] = {"ok": True}
            server.BROWSE_SCAN_CACHE[2] = {"ok": True}
        cleared = server.clear_browse_scan_cache()
        self.assertGreaterEqual(cleared, 2)
        self.assertEqual(server.BROWSE_SCAN_CACHE, {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
