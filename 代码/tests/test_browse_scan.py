"""逛逛里的「扫描第一页 AI」：并发、缓存、单个失败隔离。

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
        self.details = 0

    def illust_detail(self, illust_id, budget=None):
        self.details += 1
        return {
            "id": illust_id,
            "type": "illust",
            "page_count": 2,
            "meta_pages": [
                {"image_urls": {"original": f"https://i.pximg.net/img/{illust_id}_p0.png"}},
                {"image_urls": {"original": f"https://i.pximg.net/img/{illust_id}_p1.png"}},
            ],
            "user": {"id": 1, "name": "作者"},
        }


def fake_inspect(ai=True):
    def _inspect(path, deep=True):
        return {
            "ok": True,
            "format": "png",
            "has_ai_markers": ai,
            "generation_markers": ["novelai", "parameters"] if ai else [],
            "evidence": "steps: 28" if ai else "",
            "fields": {"png:text:parameters": "1girl"} if ai else {},
            "damaged": False,
            "notes": [],
        }

    return _inspect


class BrowseScanTest(unittest.TestCase):
    def setUp(self):
        self._old_client = server.STATE.client
        self._old_key = dict(server.STATE.key_data)
        self._old_fetch = server._scan_fetch_bytes
        self._old_inspect = server._inspect_image
        server.BROWSE_SCAN_CACHE.clear()
        self.client = FakeClient()
        server.STATE.client = self.client
        server.STATE.key_data = {"refresh_token": "fake-token"}
        self.fetches = []

        def fake_fetch(url, **_kwargs):
            self.fetches.append(url)
            if "boom" in url:
                raise server.PixivError("下载失败：HTTP 403", 502)
            return b"\x89PNG\r\n\x1a\nfake"

        server._scan_fetch_bytes = fake_fetch
        server._inspect_image = fake_inspect(True)

    def tearDown(self):
        server.STATE.client = self._old_client
        server.STATE.key_data = self._old_key
        server._scan_fetch_bytes = self._old_fetch
        server._inspect_image = self._old_inspect
        server.BROWSE_SCAN_CACHE.clear()

    def test_marks_ai_and_returns_evidence(self):
        result = server.api_browse_scan({"ids": [111]})
        entry = result["results"]["111"]
        self.assertTrue(entry["ok"])
        self.assertTrue(entry["ai"])
        self.assertIn("novelai", entry["markers"])
        self.assertEqual(entry["field_count"], 1)
        detail = entry["detail"]
        self.assertEqual(detail["fields"], {"png:text:parameters": "1girl"})
        self.assertIn("parameters", detail["markers"])
        self.assertEqual(detail["exposure"]["level"], "高")
        self.assertEqual(result["scanned"], 1)

    def test_clean_work_is_not_flagged(self):
        server._inspect_image = fake_inspect(False)
        entry = server.api_browse_scan({"ids": [222]})["results"]["222"]
        self.assertTrue(entry["ok"])
        self.assertFalse(entry["ai"])

    def test_second_call_hits_cache(self):
        server.api_browse_scan({"ids": [333]})
        fetches_after_first = len(self.fetches)
        result = server.api_browse_scan({"ids": [333]})
        self.assertEqual(len(self.fetches), fetches_after_first)
        self.assertTrue(result["results"]["333"].get("cached"))
        self.assertEqual(result["scanned"], 0)

    def test_failure_is_isolated(self):
        # 让其中一个作品的原图地址下载失败
        def detail(illust_id, budget=None):
            page = "boom" if illust_id == 444 else f"{illust_id}_p0"
            return {
                "id": illust_id,
                "type": "illust",
                "page_count": 1,
                "meta_pages": [{"image_urls": {"original": f"https://i.pximg.net/img/{page}.png"}}],
                "user": {"id": 1, "name": "作者"},
            }

        self.client.illust_detail = detail
        result = server.api_browse_scan({"ids": [444, 555]})
        self.assertFalse(result["results"]["444"]["ok"])
        self.assertTrue(result["results"]["555"]["ok"])

    def test_ugoira_is_skipped(self):
        def detail(illust_id, budget=None):
            return {
                "id": illust_id,
                "type": "ugoira",
                "page_count": 1,
                "ugoira_meta": {
                    "originalSrc": f"https://i.pximg.net/img/{illust_id}.zip",
                    "src": f"https://i.pximg.net/img/{illust_id}_600x600.jpg",
                    "frames": [{"delay": 66}],
                },
                "user": {"id": 1, "name": "作者"},
            }

        self.client.illust_detail = detail
        result = server.api_browse_scan({"ids": [666]})
        self.assertFalse(result["results"]["666"]["ok"])
        self.assertIn("动图", result["results"]["666"]["error"])
        self.assertEqual(result["scanned"], 0)

    def test_rejects_empty_ids(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_browse_scan({"ids": []})
        self.assertEqual(ctx.exception.status, 400)

    def test_caps_batch_size(self):
        ids = list(range(1000, 1030))
        result = server.api_browse_scan({"ids": ids})
        self.assertEqual(len(result["results"]), server.BROWSE_SCAN_MAX)

    def test_detail_error_does_not_break_batch(self):
        def detail(illust_id, budget=None):
            if illust_id == 777:
                raise server.PixivError("作品不存在", 404)
            return FakeClient().illust_detail(illust_id)

        self.client.illust_detail = detail
        result = server.api_browse_scan({"ids": [777, 888]})
        self.assertFalse(result["results"]["777"]["ok"])
        self.assertIn("作品不存在", result["results"]["777"]["error"])
        self.assertTrue(result["results"]["888"]["ok"])

    def test_scan_reads_full_file_and_returns_detail(self):
        calls = []
        old_fetch = server._scan_fetch_bytes
        old_inspect = server._inspect_image
        try:
            def fake_fetch(url, **kwargs):
                calls.append(kwargs)
                return b"\x89PNG\r\n\x1a\nfull"

            server._scan_fetch_bytes = fake_fetch
            server._inspect_image = fake_inspect(True)
            entry = server._scan_and_inspect(999, "https://i.pximg.net/img/999_p0.png")
        finally:
            server._scan_fetch_bytes = old_fetch
            server._inspect_image = old_inspect
        self.assertEqual(calls, [{}])
        self.assertIn("detail", entry)
        self.assertEqual(entry["detail"]["fields"], {"png:text:parameters": "1girl"})

    def test_quick_partial_result_is_refetched_for_full_details(self):
        calls = []
        old = server._scan_and_inspect

        def fake(work_id, url, quick=False):
            calls.append(quick)
            return {
                "id": work_id, "ok": True, "ai": True,
                "partial": quick,
                "detail": {"fields": {} if quick else {"png:text:parameters": "full"}},
            }

        try:
            server._scan_and_inspect = fake
            quick = server.api_browse_scan({"ids": [111], "quick": True})
            self.assertTrue(quick["results"]["111"]["partial"])
            cached = server.api_browse_scan({"ids": [111], "quick": True})
            self.assertTrue(cached["results"]["111"]["cached"])
            full = server.api_browse_scan({"ids": [111]})
            self.assertFalse(full["results"]["111"]["partial"])
            self.assertNotIn("cached", full["results"]["111"])
        finally:
            server._scan_and_inspect = old
        self.assertEqual(calls, [True, False])


if __name__ == "__main__":
    unittest.main(verbosity=2)
