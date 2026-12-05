"""按作者预览：翻页余量、过滤、去重（参考 PixivUtil2 的按作者下载）。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


class FakeBudget:
    def __init__(self, limit=100):
        self.remaining = limit

    def left(self):
        return self.remaining

    def take(self):
        self.remaining -= 1


class FakeUserClient:
    def __init__(self, per_page=30, pages=3):
        self.per_page = per_page
        self.pages = pages
        self.calls = 0

    def user_illusts(self, user_id, page_url=None, budget=None):
        self.calls += 1
        page = 1
        if page_url:
            page = int(str(page_url).rsplit("page=", 1)[-1])
        start = (page - 1) * self.per_page
        illusts = []
        for offset in range(self.per_page):
            work_id = 700000 + start + offset
            illusts.append({
                "id": work_id,
                "title": f"作品 {work_id}",
                "type": "illust",
                "page_count": 1,
                "x_restrict": 0,
                "total_bookmarks": 10,
                "create_date": f"2026-01-{(offset % 28) + 1:02d}T00:00:00+09:00",
                "tags": ["タグ"],
                "user": {"id": 42, "name": "作者", "account": "author"},
                "image_urls": {"large": "https://example.invalid/a.jpg"},
            })
        next_url = (
            f"https://app-api.pixiv.net/v1/user/illusts?page={page + 1}" if page < self.pages else ""
        )
        return {"illusts": illusts, "next_url": next_url}


class UserPreviewTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))
        self.client = FakeUserClient()

    def tearDown(self):
        library_index.close_index()
        server.STATE.output_dir = self._old_output
        self._tmp.cleanup()

    def _call(self, **overrides):
        payload = {"user_id": 42, "limit": 20, "pages": 2, "work_type": "all"}
        payload.update(overrides)
        warnings = []
        return server.preview_by_user(self.client, payload, FakeBudget(), warnings), warnings

    def test_requires_user_id(self):
        with self.assertRaises(server.PixivError):
            self._call(user_id=0)

    def test_first_batch_is_limited_and_stashes_rest(self):
        data, _warnings = self._call()
        self.assertEqual(len(data["items"]), 20)
        self.assertTrue(str(data["next_cursor"]).startswith(server._PREVIEW_CARRY_PREFIX))
        self.assertFalse(data["exhausted"])

    def test_drain_reaches_all_works_without_duplicates(self):
        seen = []
        cursor = ""
        for _ in range(20):
            data, _warnings = self._call(cursor=cursor)
            seen.extend(item["id"] for item in data["items"])
            if data["exhausted"]:
                break
            cursor = data["next_cursor"]
        self.assertEqual(len(seen), len(set(seen)), "批次之间出现重复作品")
        self.assertEqual(len(seen), 90, f"作者作品丢失：只拿到 {len(seen)} 个")

    def test_filters_apply(self):
        data, _warnings = self._call(min_bookmarks=99999, pages=1)
        self.assertEqual(data["items"], [])

    def test_sorted_by_newest(self):
        data, _warnings = self._call(limit=10, pages=1)
        dates = [item["create_date"] for item in data["items"]]
        self.assertEqual(dates, sorted(dates, reverse=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
