"""预览翻页的余量缓存测试：一次抓多页只取 limit 条时，不许把整页候选丢掉。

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
    def __init__(self, limit=1000):
        self.remaining = limit

    def left(self):
        return self.remaining

    def take(self):
        if self.remaining <= 0:
            raise server.BudgetExceeded()
        self.remaining -= 1


class FakePixiv:
    """按 page 参数吐固定条数，next_url 指向下一页。"""

    def __init__(self, per_page=30, pages=10):
        self.per_page = per_page
        self.pages = pages
        self.calls = 0

    def search_illust(self, word, sort="date_desc", budget=None, page_url=None):
        self.calls += 1
        page = 1
        if page_url:
            page = int(str(page_url).rsplit("page=", 1)[-1])
        start = (page - 1) * self.per_page
        illusts = []
        for offset in range(self.per_page):
            work_id = 900000 + start + offset
            illusts.append({
                "id": work_id,
                "title": f"作品 {work_id}",
                "type": "illust",
                "page_count": 1,
                "x_restrict": 0,
                "total_bookmarks": self.per_page - offset,
                "tags": ["テスト", "原神"],
                "user": {"id": 1, "name": "tester", "account": "tester"},
                "image_urls": {"square_medium": "https://example.invalid/a.jpg"},
            })
        next_url = f"https://app-api.pixiv.net/v1/search/illust?page={page + 1}" if page < self.pages else ""
        return {"illusts": illusts, "next_url": next_url}


class PreviewCarryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))
        self.client = FakePixiv()

    def tearDown(self):
        library_index.close_index()
        server.STATE.output_dir = self._old_output
        self._tmp.cleanup()

    def _call(self, cursor=""):
        payload = {
            "tags": ["原神"],
            "limit": 20,
            "pages": 5,
            "r18": True,
            "work_type": "all",
            "min_bookmarks": 0,
            "cursor": cursor,
        }
        warnings = []
        return server.preview_by_tag(self.client, payload, FakeBudget(), warnings), warnings

    def test_first_batch_returns_limit_and_stashes_rest(self):
        data, _warnings = self._call()
        self.assertEqual(len(data["items"]), 20)
        self.assertTrue(str(data["next_cursor"]).startswith(server._PREVIEW_CARRY_PREFIX))
        self.assertFalse(data["exhausted"])

    def test_second_batch_reuses_stash_without_new_api_calls(self):
        first, _ = self._call()
        calls_after_first = self.client.calls
        second, _ = self._call(first["next_cursor"])
        self.assertEqual(self.client.calls, calls_after_first)
        self.assertEqual(len(second["items"]), 20)

    def test_no_candidate_is_lost_across_batches(self):
        """核心回归：首批抓 5 页只发 20 条，剩下 130 条必须在后续批次里全部出现；
        余量发完后还能继续接真实 next_url（假客户端共 10 页 = 300 条）。"""
        seen = []
        cursor = ""
        for _ in range(40):
            data, _warnings = self._call(cursor)
            seen.extend(item["id"] for item in data["items"])
            if data["exhausted"]:
                break
            cursor = data["next_cursor"]
        self.assertEqual(len(seen), len(set(seen)), "批次之间出现了重复作品")
        self.assertEqual(len(seen), 300, f"候选丢了：只拿到 {len(seen)} 个")

    def test_expired_token_restarts_instead_of_crashing(self):
        data, warnings = self._call(server._PREVIEW_CARRY_PREFIX + "deadbeef")
        self.assertEqual(len(data["items"]), 20)
        self.assertTrue(any("过期" in text for text in warnings))

    def test_manga_mode_cursor_stays_a_dict(self):
        payload = {
            "tags": ["原神"], "limit": 10, "pages": 2, "r18": True,
            "work_type": "manga", "min_bookmarks": 0, "cursor": "",
        }
        data = server.preview_by_tag(self.client, payload, FakeBudget(), [])
        self.assertIsInstance(data["next_cursor"], dict)
        self.assertIn("main", data["next_cursor"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
