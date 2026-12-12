"""library_index 的单元测试：只用标准库 unittest，不引入额外依赖。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
from library_index import LibraryIndex, brute_force_ids, iter_work_dirs  # noqa: E402


def touch(path, data=b"x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(data)


class IndexTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self._tmp.name, "output")
        os.makedirs(self.root, exist_ok=True)
        self.idx = LibraryIndex(self.root, ttl=0)

    def tearDown(self):
        self.idx.close()
        self._tmp.cleanup()

    def make_work(self, rel, work_id, pages=1, info=True, scan=False, ext="jpg"):
        base = os.path.join(self.root, rel.replace("/", os.sep))
        for index in range(pages):
            touch(os.path.join(base, f"{work_id}_p{index:02d}.{ext}"), b"y" * 10)
        if info:
            touch(os.path.join(base, "info.json"), b"{}")
        if scan:
            touch(os.path.join(base, "metadata_scan.json"), b"{}")
        return base


class TestDiscovery(IndexTestCase):
    def test_top_level_work(self):
        self.make_work("1201_顶层作品", 1201, pages=3)
        self.assertEqual(self.idx.downloaded_ids(), {1201})

    def test_nested_work_is_found(self):
        """核心回归：作品嵌在扫描批次里也必须能被看见。"""
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1301_嵌套作品", 1301, pages=2)
        self.assertEqual(self.idx.downloaded_ids(), {1301})

    def test_deep_nesting_any_depth(self):
        self.make_work("a/b/c/d/e/1401_深", 1401)
        self.assertEqual(self.idx.downloaded_ids(), {1401})

    def test_mixed_layouts_together(self):
        self.make_work("1501_顶层", 1501)
        self.make_work("AI元数据扫描/s1/batch_001/1502_批次", 1502)
        self.make_work("作品/1503_规范位", 1503)
        self.assertEqual(self.idx.downloaded_ids(), {1501, 1502, 1503})

    def test_session_like_dir_is_not_a_work(self):
        # 20261101-101109_6f1a22 以数字开头，但不是 {id}_{标题} 形式
        os.makedirs(os.path.join(self.root, "AI元数据扫描", "20261101-101109_6f1a22", "batch_001"))
        self.assertEqual(self.idx.downloaded_ids(), set())

    def test_numeric_dir_without_images_is_not_a_work(self):
        os.makedirs(os.path.join(self.root, "1701_空目录"))
        self.assertEqual(self.idx.downloaded_ids(), set())
        # 而且要继续往里找
        self.make_work("1701_空目录/1702_里面还有", 1702)
        self.assertEqual(self.idx.downloaded_ids(), {1702})

    def test_id_only_dir_name(self):
        self.make_work("1801", 1801, pages=2)
        self.assertEqual(self.idx.downloaded_ids(), {1801})

    def test_page_files_must_match_dir_id(self):
        base = os.path.join(self.root, "1901_错配")
        touch(os.path.join(base, "1999_p00.jpg"))
        self.assertEqual(self.idx.downloaded_ids(), set())

    def test_unknown_extension_ignored(self):
        base = os.path.join(self.root, "2001_怪后缀")
        touch(os.path.join(base, "2001_p00.jp2"))
        touch(os.path.join(base, "2001_p01.jpg"))
        self.assertEqual(self.idx.page_files(2001), 1)


class TestStats(IndexTestCase):
    def test_pages_and_sizes(self):
        base = self.make_work("2101_统计", 2101, pages=4)
        data = self.idx.get(2101)
        self.assertEqual(data["pages"], 4)
        self.assertEqual(data["page_files"], 4)
        self.assertEqual(data["has_info"], 1)
        self.assertEqual(data["depth"], 1)
        self.assertGreater(data["size_bytes"], 0)
        self.assertEqual(data["path"], base)

    def test_gap_in_page_numbers(self):
        base = os.path.join(self.root, "2201_缺页")
        touch(os.path.join(base, "2201_p00.jpg"))
        touch(os.path.join(base, "2201_p05.jpg"))
        data = self.idx.get(2201)
        self.assertEqual(data["page_files"], 2)
        self.assertEqual(data["pages"], 6)  # 最大页序 + 1，缺页由 page_files 暴露

    def test_scan_flag(self):
        self.make_work("2301_扫过", 2301, scan=True)
        self.assertEqual(self.idx.get(2301)["has_scan"], 1)

    def test_title_from_dir_name(self):
        self.make_work("2401_某个标题", 2401)
        self.assertEqual(self.idx.get(2401)["title"], "某个标题")


class TestDuplicates(IndexTestCase):
    def test_richest_copy_wins(self):
        self.make_work("AI元数据扫描/s1/batch_001/2501_少页 (1)", 2501, pages=1)
        self.make_work("AI元数据扫描/s1/batch_001/2501_全页", 2501, pages=5)
        data = self.idx.get(2501)
        self.assertEqual(data["page_files"], 5)
        self.assertIn("全页", data["dir_rel"])
        dupes = self.idx.duplicates()
        self.assertEqual(len(dupes), 1)
        self.assertIn("少页 (1)", dupes[0]["dir_rel"])

    def test_same_id_still_counts_once(self):
        self.make_work("a/2601_x", 2601, pages=2)
        self.make_work("b/2601_x", 2601, pages=2)
        self.assertEqual(self.idx.downloaded_ids(), {2601})
        self.assertEqual(self.idx.summary()["works"], 1)
        self.assertEqual(self.idx.summary()["dupes"], 1)


class TestRefresh(IndexTestCase):
    def test_new_dir_appears_after_invalidate(self):
        self.assertEqual(self.idx.downloaded_ids(), set())
        self.make_work("2701_新", 2701)
        self.idx.invalidate()
        self.assertEqual(self.idx.downloaded_ids(), {2701})

    def test_ttl_serves_cache(self):
        idx = LibraryIndex(self.root, ttl=60)
        try:
            self.make_work("2801_a", 2801)
            self.assertEqual(idx.downloaded_ids(), {2801})
            self.make_work("2802_b", 2802)
            # TTL 内不重扫，故意看不到新作品
            self.assertNotIn(2802, idx.downloaded_ids())
            idx.invalidate()
            self.assertIn(2802, idx.downloaded_ids())
        finally:
            idx.close()

    def test_deleted_dir_is_pruned(self):
        base = self.make_work("2901_要删", 2901)
        self.assertEqual(self.idx.downloaded_ids(), {2901})
        for name in os.listdir(base):
            os.remove(os.path.join(base, name))
        os.rmdir(base)
        self.idx.invalidate()
        self.assertEqual(self.idx.downloaded_ids(), set())

    def test_forget_removes_record(self):
        self.make_work("3001_忘记", 3001)
        idx = LibraryIndex(self.root, ttl=60)
        try:
            self.assertEqual(idx.downloaded_ids(), {3001})
            idx.forget(3001)
            self.assertNotIn(3001, idx.downloaded_ids())
        finally:
            idx.close()

    def test_forget_is_not_a_permanent_ignore(self):
        """磁盘还在就还会回来：索引只是缓存，不是黑白名单。"""
        self.make_work("3002_还在", 3002)
        idx = LibraryIndex(self.root, ttl=60)
        try:
            idx.downloaded_ids()
            idx.forget(3002)
            self.assertNotIn(3002, idx.downloaded_ids())
            idx.refresh(force=True)
            self.assertIn(3002, idx.downloaded_ids())
        finally:
            idx.close()

    def test_missing_root_is_empty_not_crash(self):
        idx = LibraryIndex(os.path.join(self._tmp.name, "不存在"), ttl=0)
        try:
            self.assertEqual(idx.downloaded_ids(), set())
            self.assertEqual(idx.summary()["works"], 0)
        finally:
            idx.close()

    def test_rebuild_is_idempotent(self):
        self.make_work("3101_a", 3101, pages=2)
        first = self.idx.refresh()
        second = self.idx.refresh(force=True)
        self.assertEqual(first["works"], second["works"])
        self.assertEqual(first["pages"], second["pages"])

    def test_reopen_same_db_reuses_rows(self):
        self.make_work("3201_a", 3201, pages=2)
        self.idx.refresh()
        db = self.idx.db_path
        self.idx.close()
        again = LibraryIndex(self.root, db_path=db, ttl=0)
        try:
            self.assertEqual(again.downloaded_ids(), {3201})
        finally:
            again.close()


class TestAddDir(IndexTestCase):
    """下载完单个作品后单条入库，不必为它重扫全库。"""

    def test_add_dir_registers_without_rescan(self):
        idx = LibraryIndex(self.root, ttl=60)
        try:
            self.assertEqual(idx.downloaded_ids(), set())
            base = self.make_work("AI元数据扫描/s/batch_001/3601_刚下完", 3601, pages=3)
            self.assertEqual(idx.add_dir(base), 3601)
            self.assertIn(3601, idx.downloaded_ids())
            self.assertEqual(idx.page_files(3601), 3)
        finally:
            idx.close()

    def test_add_dir_ignores_non_work_directory(self):
        os.makedirs(os.path.join(self.root, "AI元数据扫描", "s", "batch_001"))
        self.assertIsNone(self.idx.add_dir(os.path.join(self.root, "AI元数据扫描")))
        self.assertIsNone(self.idx.add_dir(os.path.join(self.root, "AI元数据扫描", "s", "batch_001")))

    def test_retitled_copy_moves_main_record(self):
        """Pixiv 改标题会生成 {@code {id}_新标题} 目录，主记录应跟着换、旧的记成副本。"""
        old = self.make_work("作品/3701_旧标题", 3701, pages=2)
        idx = LibraryIndex(self.root, ttl=60)
        try:
            idx.refresh()
            self.assertEqual(idx.get(3701)["dir_name"], "3701_旧标题")
            new = self.make_work("作品/3701_新标题", 3701, pages=2)
            self.assertEqual(idx.add_dir(new), 3701)
            self.assertEqual(idx.get(3701)["dir_name"], "3701_新标题")
            dupes = idx.duplicates()
            self.assertTrue(any("旧标题" in item["dir_rel"] for item in dupes))
        finally:
            idx.close()


class TestFallback(IndexTestCase):
    def test_brute_force_matches_index(self):
        self.make_work("3301_a", 3301)
        self.make_work("AI元数据扫描/s/batch_001/3302_b", 3302, pages=2)
        self.make_work("作品/3303_c", 3303, pages=3)
        self.assertEqual(brute_force_ids(self.root), self.idx.downloaded_ids())

    def test_iter_work_dirs_yields_absolute_paths(self):
        base = self.make_work("AI元数据扫描/s/batch_001/3401_x", 3401)
        found = list(iter_work_dirs(self.root))
        self.assertEqual(len(found), 1)
        work_id, path, depth = found[0]
        self.assertEqual(work_id, 3401)
        self.assertEqual(path, base)
        self.assertEqual(depth, 4)

    def test_work_dir_returns_none_when_missing_on_disk(self):
        self.make_work("3501_a", 3501)
        self.idx.downloaded_ids()
        stored = self.idx.work_dir(3501)
        self.assertTrue(os.path.isdir(stored))
        self.assertIsNone(self.idx.work_dir(999999))


if __name__ == "__main__":
    unittest.main(verbosity=2)
