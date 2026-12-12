"""作品库扫描：走索引、按 id 去重、半成品要能认出来。

    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


def write_json(path, payload):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False)


class LibraryScanTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self.root
        library_index.close_index()
        server._library_cache["at"] = 0
        server._library_cache["items"] = []
        server._library_cache["facets"] = {}

    def tearDown(self):
        library_index.close_index()
        server.STATE.output_dir = self._old_output
        server._library_cache["at"] = 0
        server._library_cache["items"] = []
        self._tmp.cleanup()

    def make_work(self, rel, work_id, pages, info=True, scan=None):
        base = os.path.join(self.root, rel.replace("/", os.sep))
        os.makedirs(base, exist_ok=True)
        for index in range(pages):
            with open(os.path.join(base, f"{work_id}_p{index:02d}.jpg"), "wb") as handle:
                handle.write(b"img")
        if info:
            write_json(os.path.join(base, "info.json"), {
                "id": work_id,
                "title": f"作品{work_id}",
                "page_count": pages,
                "downloaded_at": "2026-01-01T00:00:00",
                "author": {"id": 9, "name": "作者甲"},
                "tags": [{"name": "タグ"}],
            })
        if scan is not None:
            write_json(os.path.join(base, "metadata_scan.json"), scan)
        return base

    def test_nested_work_is_listed(self):
        self.make_work("AI元数据扫描/s1/batch_001/1001_甲", 1001, 2)
        items, facets = server._library_scan(force=True)
        self.assertEqual([item["id"] for item in items], [1001])
        self.assertEqual(items[0]["source"], "scan")
        self.assertEqual(facets["sources"]["scan"], 1)

    def test_duplicate_directories_collapse_to_one_card(self):
        """同一个 id 有两份目录时，作品库里应该只出现一张卡。"""
        self.make_work("AI元数据扫描/s1/batch_001/1002_甲", 1002, 3)
        self.make_work("AI元数据扫描/s1/batch_001/1002_甲 (1)", 1002, 1)
        items, _facets = server._library_scan(force=True)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], 1002)
        self.assertEqual(items[0]["page_count"], 3)

    def test_incomplete_work_is_flagged(self):
        """有页文件但没 info.json 的目录要标成 incomplete，而不是直接消失。"""
        self.make_work("AI元数据扫描/s1/batch_001/1003_残缺", 1003, 1, info=False)
        items, _facets = server._library_scan(force=True)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0]["incomplete"])

    def test_hit_metadata_marks_source(self):
        self.make_work(
            "AI元数据扫描/s1/batch_001/1004_命中", 1004, 1,
            scan={"has_metadata": True, "exposure": {"level": "高", "field_count": 3}},
        )
        items, facets = server._library_scan(force=True)
        self.assertTrue(items[0]["hit"])
        self.assertEqual(items[0]["source"], "hit")
        self.assertEqual(facets["hit"]["yes"], 1)

    def test_plain_download_is_classified(self):
        self.make_work("1005_普通下载", 1005, 1)
        items, _facets = server._library_scan(force=True)
        self.assertEqual(items[0]["source"], "download")

    def test_empty_output_is_empty_list(self):
        items, facets = server._library_scan(force=True)
        self.assertEqual(items, [])
        self.assertEqual(facets["sources"], {})

    def test_second_scan_is_cached(self):
        self.make_work("1006_缓存", 1006, 1)
        first, _ = server._library_scan(force=True)
        second, _ = server._library_scan()  # 不加 force，应命中 8 秒缓存
        self.assertEqual(len(first), 1)
        self.assertIs(first, second)


if __name__ == "__main__":
    unittest.main(verbosity=2)
