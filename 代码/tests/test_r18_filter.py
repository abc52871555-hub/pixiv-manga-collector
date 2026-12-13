"""R-18 三态筛选：不包含 / 包含 / 仅 R-18。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


def make_illust(work_id, x_restrict=0, bookmarks=100, tags=None):
    return {
        "id": work_id,
        "title": f"作品 {work_id}",
        "type": "illust",
        "page_count": 1,
        "x_restrict": x_restrict,
        "total_bookmarks": bookmarks,
        "tags": [{"name": t} for t in (tags or ["タグ"])],
        "user": {"id": 7, "name": "作者", "account": "author"},
        "image_urls": {"large": "https://example.invalid/a.jpg"},
    }


class FakeBudget:
    def __init__(self, limit=100):
        self.remaining = limit

    def left(self):
        return self.remaining

    def take(self):
        self.remaining -= 1


class MixedClient:
    refresh_token = "fake"

    def illust_ranking(self, mode="day", offset=0, budget=None):
        return {"illusts": [
            make_illust(101, 0),
            make_illust(102, 1),
            make_illust(103, 0),
            make_illust(104, 2),
            # R-18 + 猎奇标签（真实接口里 R-18G 就是 x_restrict=1 + 标签）
            make_illust(105, 1, tags=["R-18", "R-18G"]),
            make_illust(106, 1, tags=["R-18", "グロ"]),
        ]}


class RankingClient(MixedClient):
    """记录榜单 mode，用来验证「仅 R-18」自动换成 R-18 榜单。"""

    def __init__(self):
        self.modes = []

    def illust_ranking(self, mode="day", offset=0, budget=None):
        self.modes.append(mode)
        if mode.endswith("_r18"):
            return {"illusts": [make_illust(401, 1)]}
        return {"illusts": [make_illust(402, 0)]}


class DetailClient:
    """给 preview_by_ids 用的假详情客户端：601 是 R-18，602 是全年龄。"""

    refresh_token = "fake"

    def illust_detail(self, work_id, budget=None):
        return make_illust(int(work_id), 1 if int(work_id) == 601 else 0)


class FakeScanClient:
    """给 AI 扫描确认列表用的假客户端：1 是 AI 作品，2 不是。"""

    refresh_token = "fake"

    def illust_detail(self, work_id, budget=None):
        tags = ["AI生成"] if int(work_id) == 1 else ["風景"]
        return make_illust(int(work_id), 0, tags=tags)


class R18FilterTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        library_index.close_index()
        self._tmp.cleanup()

    def _preview(self, **kwargs):
        payload = {"source": "ranking", "limit": 10, "pages": 2}
        payload.update(kwargs)
        data = server.preview_by_browse(
            MixedClient(), payload, FakeBudget(), []
        )
        return data

    def test_exclude_r18(self):
        data = self._preview(r18=False)
        self.assertTrue(data["items"])
        for item in data["items"]:
            self.assertEqual(item["x_restrict"], 0, "不包含模式出现了 R-18")

    def test_include_r18(self):
        data = self._preview(r18=True)
        values = [item["x_restrict"] for item in data["items"]]
        self.assertIn(0, values)
        self.assertTrue(any(v > 0 for v in values), "包含模式应该有 R-18")

    def test_only_r18(self):
        data = self._preview(r18=True, r18_only=True)
        self.assertTrue(data["items"])
        for item in data["items"]:
            self.assertGreater(item["x_restrict"], 0, "仅 R-18 模式出现了非 R-18")

    def test_passes_filters_directly(self):
        r18 = make_illust(201, 1)
        plain = make_illust(202, 0)
        self.assertFalse(server.passes_filters(r18, False, "all", 0))
        self.assertTrue(server.passes_filters(r18, True, "all", 0))
        self.assertTrue(server.passes_filters(r18, True, "all", 0, r18_only=True))
        self.assertFalse(server.passes_filters(plain, True, "all", 0, r18_only=True))
        self.assertTrue(server.passes_filters(plain, False, "all", 0))

    # -- R-18G（猎奇） ----------------------------------------------------

    def test_r18g_detection(self):
        self.assertTrue(server.is_r18g_work(make_illust(301, 1, tags=["R-18", "R-18G"])))
        self.assertTrue(server.is_r18g_work(make_illust(302, 1, tags=["グロ"])))
        self.assertTrue(server.is_r18g_work(make_illust(303, 2)))
        self.assertFalse(server.is_r18g_work(make_illust(304, 1, tags=["R-18"])))
        self.assertFalse(server.is_r18g_work(make_illust(305, 0, tags=["風景"])))

    def test_r18g_excluded_by_default(self):
        data = self._preview(r18=True)
        ids = {item["id"] for item in data["items"]}
        self.assertIn(102, ids)
        self.assertNotIn(105, ids, "默认应排除 R-18G")
        self.assertNotIn(106, ids, "默认应排除 グロ")
        self.assertNotIn(104, ids, "x_restrict=2 也算 R-18G")

    def test_r18g_can_be_included(self):
        data = self._preview(r18=True, exclude_r18g=False)
        ids = {item["id"] for item in data["items"]}
        self.assertIn(105, ids)
        self.assertIn(106, ids)
        items = {item["id"]: item for item in data["items"]}
        self.assertTrue(items[105]["is_r18g"])

    def test_r18g_with_only_r18(self):
        data = self._preview(r18=True, r18_only=True)
        for item in data["items"]:
            self.assertGreater(item["x_restrict"], 0)
            self.assertFalse(item["is_r18g"], "仅 R-18 也不该带 R-18G")

    # -- 榜单自动切 R-18 版 ------------------------------------------------

    def test_ranking_does_not_auto_switch(self):
        """选了仅 R-18 也不自动改榜单（用户自己在下拉里选 R-18 版）。"""
        client = RankingClient()
        payload = {"source": "ranking", "ranking_mode": "day", "limit": 20, "pages": 1,
                   "r18": True, "r18_only": True, "exclude_r18g": True}
        data = server.preview_by_browse(client, payload, FakeBudget(), [])
        self.assertEqual(client.modes[0], "day")
        self.assertEqual(data["items"], [])

    def test_explicit_r18_ranking_mode(self):
        client = RankingClient()
        payload = {"source": "ranking", "ranking_mode": "day_r18", "limit": 20, "pages": 1,
                   "r18": True, "r18_only": True, "exclude_r18g": True}
        data = server.preview_by_browse(client, payload, FakeBudget(), [])
        self.assertEqual(client.modes[0], "day_r18")
        self.assertTrue(data["items"])
        for item in data["items"]:
            self.assertGreater(item["x_restrict"], 0)

    def test_ranking_keeps_normal_mode_when_not_r18_only(self):
        client = RankingClient()
        payload = {"source": "ranking", "ranking_mode": "week", "limit": 20, "pages": 1}
        server.preview_by_browse(client, payload, FakeBudget(), [])
        self.assertEqual(client.modes[0], "week")

    # -- 手动 ID 统一走筛选 -------------------------------------------------

    def test_ids_respect_filters(self):
        data = server.preview_by_ids(DetailClient(), {"ids": [601, 602]}, FakeBudget(), [])
        self.assertEqual([item["id"] for item in data["items"]], [602])
        self.assertEqual(data["filtered"][0]["id"], 601)
        data2 = server.preview_by_ids(
            DetailClient(), {"ids": [601, 602], "r18": True}, FakeBudget(), []
        )
        self.assertEqual({item["id"] for item in data2["items"]}, {601, 602})

    def test_ids_respect_blocked_authors(self):
        data = server.preview_by_ids(
            DetailClient(), {"ids": [602], "blocked_author_ids": [7]}, FakeBudget(), []
        )
        self.assertEqual(data["items"], [])
        self.assertEqual(data["filtered"][0]["id"], 602)

    def test_scan_config_carries_seeds_and_blocks(self):
        cfg = server.normalize_scan_config({
            "mode": "tag", "tags": ["x"], "seed_ids": [11, 12], "blocked_author_ids": [7],
        })
        self.assertEqual(cfg["seed_ids"], [11, 12])
        self.assertEqual(cfg["blocked_author_ids"], [7])

    def test_scan_seed_queue_uses_confirmed_items(self):
        old_client = server.STATE.client
        server.STATE.client = FakeScanClient()
        try:
            job = server.ScanJob("t", {
                "batch_size": 5, "r18": False, "exclude_r18g": True, "seed_ids": [1, 2],
            })
            batch = []
            job._drain_seed_queue(batch)
            self.assertEqual([item["id"] for item in batch], [1])
            self.assertEqual(job._seed_queue, [])
        finally:
            server.STATE.client = old_client

    def test_related_scan_drains_seed_queue_first(self):
        old_client = server.STATE.client
        server.STATE.client = FakeScanClient()
        try:
            job = server.ScanJob("t3", {
                "mode": "related", "ids": [1], "batch_size": 1,
                "r18": False, "exclude_r18g": True, "seed_ids": [1],
            })
            job._load_words()
            batch = []
            job._discover_related_batch(batch)
            self.assertEqual([item["id"] for item in batch], [1])
        finally:
            server.STATE.client = old_client

    def test_scan_seed_queue_respects_blocked(self):
        old_client = server.STATE.client
        server.STATE.client = FakeScanClient()
        try:
            job = server.ScanJob("t2", {
                "batch_size": 5, "r18": False, "exclude_r18g": True,
                "seed_ids": [1], "blocked_author_ids": [7],
            })
            batch = []
            job._drain_seed_queue(batch)
            self.assertEqual(batch, [])
        finally:
            server.STATE.client = old_client


if __name__ == "__main__":
    unittest.main(verbosity=2)
