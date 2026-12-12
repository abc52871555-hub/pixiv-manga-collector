"""作品目录布局迁移：先出计划、只搬不删、重复副本只补缺失文件。

    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_layout  # noqa: E402


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def make_work(self, rel, work_id, pages, info=True):
        base = os.path.join(self.root, rel.replace("/", os.sep))
        os.makedirs(base, exist_ok=True)
        for index in range(pages):
            with open(os.path.join(base, f"{work_id}_p{index:02d}.jpg"), "wb") as handle:
                handle.write(f"p{index}".encode())
        if info:
            with open(os.path.join(base, "info.json"), "w", encoding="utf-8") as handle:
                json.dump({"id": work_id}, handle)
        return base

    def make_session(self, name="20261101-101109_6f1a22"):
        session = os.path.join(self.root, library_layout.SCAN_DIR_NAME, name)
        os.makedirs(session, exist_ok=True)
        with open(os.path.join(session, "report.json"), "w", encoding="utf-8") as handle:
            json.dump({"works": []}, handle)
        return session

    # -- 计划 ---------------------------------------------------------

    def test_plan_moves_nested_work_to_shelf(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1001_甲", 1001, 2)
        plan = library_layout.plan(self.root)
        self.assertEqual(len(plan["moves"]), 1)
        move = plan["moves"][0]
        self.assertEqual(move["src_rel"], "AI元数据扫描/20261101-101109_6f1a22/batch_001/1001_甲".replace("/", "/"))
        self.assertEqual(move["dst_rel"], "作品/1001_甲")

    def test_hit_copies_stay_put(self):
        self.make_session()
        self.make_work(
            "AI元数据扫描/20261101-101109_6f1a22/命中作品/1002_命中", 1002, 1,
        )
        plan = library_layout.plan(self.root)
        self.assertEqual(plan["moves"], [])
        self.assertEqual(len(plan["skipped"]), 1)

    def test_work_already_on_shelf_is_skipped(self):
        self.make_work("作品/1003_已在货架", 1003, 1)
        plan = library_layout.plan(self.root)
        self.assertEqual(plan["moves"], [])
        self.assertEqual(len(plan["already"]), 1)

    def test_richest_copy_is_kept(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1004_甲", 1004, 1)
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_002/1004_甲", 1004, 5)
        plan = library_layout.plan(self.root)
        group = plan["duplicates"][0]
        self.assertEqual(group["keep"]["src_rel"], "AI元数据扫描/20261101-101109_6f1a22/batch_002/1004_甲".replace("/", "/"))
        # 副本不能也搬过去：两个 move 会撞同一个目标
        moved = {move["src_rel"] for move in plan["moves"]}
        self.assertEqual(len(moved), 1)
        self.assertIn(group["keep"]["src_rel"], moved)

    def test_duplicate_copy_reports_missing_files(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1005_甲", 1005, 1)
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_002/1005_甲", 1005, 3)
        plan = library_layout.plan(self.root)
        extras = plan["duplicates"][0]["extras"]
        self.assertEqual(len(extras), 1)
        self.assertEqual(extras[0]["extra_files"], [])

    # -- 执行 ---------------------------------------------------------

    def test_dry_run_touches_nothing(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1006_甲", 1006, 1)
        plan = library_layout.plan(self.root)
        result = library_layout.apply(plan, dry_run=True)
        self.assertEqual(result["moved"], 1)
        self.assertTrue(os.path.isdir(os.path.join(self.root, "AI元数据扫描")))
        self.assertFalse(os.path.isdir(os.path.join(self.root, "作品")))

    def test_apply_moves_work_and_writes_manifest(self):
        session = self.make_session()
        source = self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1007_甲", 1007, 2)
        plan = library_layout.plan(self.root)
        result = library_layout.apply(plan, dry_run=False, merge=True)
        self.assertEqual(result["moved"], 1)
        self.assertEqual(result["errors"], [])
        target = os.path.join(self.root, "作品", "1007_甲")
        self.assertTrue(os.path.isdir(target))
        self.assertFalse(os.path.isdir(source))
        self.assertEqual(len(os.listdir(target)), 3)   # 2 页 + info.json
        self.assertTrue(result["manifest"])
        with open(result["manifest"], encoding="utf-8") as handle:
            manifest = json.load(handle)
        self.assertEqual(manifest["moved"], 1)
        # 会话目录里的报告必须留着，空的 batch 目录才清理
        self.assertTrue(os.path.isfile(os.path.join(session, "report.json")))
        self.assertFalse(os.path.exists(os.path.join(session, "batch_001")))

    def test_merge_fills_gaps_without_overwriting(self):
        self.make_session()
        small = self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1008_甲", 1008, 1)
        large = self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_002/1008_甲", 1008, 3)
        with open(os.path.join(small, "extra.txt"), "w", encoding="utf-8") as handle:
            handle.write("only in small")
        plan = library_layout.plan(self.root)
        result = library_layout.apply(plan, dry_run=False, merge=True)
        self.assertEqual(len(result["errors"]), 0)
        target = os.path.join(self.root, "作品", "1008_甲")
        self.assertTrue(os.path.isdir(target))
        # 小副本里独有的文件补过来了
        self.assertTrue(os.path.isfile(os.path.join(target, "extra.txt")))
        # 页数多的那份是主目录，三页都在
        pages = [name for name in os.listdir(target) if name.endswith(".jpg")]
        self.assertEqual(len(pages), 3)
        # 主目录被搬走了，多余的小副本留在原处（它没被删，用户可以自己清理）
        self.assertFalse(os.path.isdir(large))
        self.assertTrue(os.path.isdir(small))

    def test_second_run_is_noop(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1009_甲", 1009, 1)
        plan = library_layout.plan(self.root)
        library_layout.apply(plan, dry_run=False, merge=True)
        again = library_layout.plan(self.root)
        self.assertEqual(again["moves"], [])
        self.assertEqual(len(again["already"]), 1)

    def test_verify_reports_no_scattered_works(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/1010_甲", 1010, 1)
        plan = library_layout.plan(self.root)
        library_layout.apply(plan, dry_run=False, merge=True)
        check = library_layout.verify(self.root)
        self.assertEqual(check["works"], 1)
        self.assertEqual(check["scattered"], [])

    # -- 迁移后的一致性 -------------------------------------------------

    def test_origin_is_stamped_into_info_json(self):
        """路径变了以后，作品库还得知道这个作品是从哪个会话/批次来的。"""
        self.make_session()
        old_rel = "AI元数据扫描/20261101-101109_6f1a22/batch_002/1011_甲"
        self.make_work(old_rel, 1011, 1)
        plan = library_layout.plan(self.root)
        library_layout.apply(plan, dry_run=False, merge=True)
        with open(os.path.join(self.root, "作品", "1011_甲", "info.json"), encoding="utf-8") as handle:
            info = json.load(handle)
        self.assertEqual(info["origin"]["source"], "scan")
        self.assertEqual(info["origin"]["session"], "20261101-101109_6f1a22")
        self.assertEqual(info["origin"]["batch"], "batch_002")
        self.assertEqual(info["origin"]["path_before_migration"], old_rel)

    def test_report_dir_is_rewritten(self):
        """报告里的 dir 还指着旧路径的话，历史命中点开会 404。"""
        session = self.make_session()
        old_rel = "AI元数据扫描/20261101-101109_6f1a22/batch_001/1012_甲"
        self.make_work(old_rel, 1012, 1)
        report_path = os.path.join(session, "report.json")
        with open(report_path, "w", encoding="utf-8") as handle:
            json.dump({"works": [{"id": 1012, "dir": old_rel, "has_metadata": True}]}, handle)

        plan = library_layout.plan(self.root)
        result = library_layout.apply(plan, dry_run=False, merge=True)
        self.assertGreaterEqual(result["synced_json"], 1)
        with open(report_path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertEqual(data["works"][0]["dir"], "作品/1012_甲")

    def test_metadata_scan_dir_is_rewritten(self):
        self.make_session()
        old_rel = "AI元数据扫描/20261101-101109_6f1a22/batch_001/1013_甲"
        base = self.make_work(old_rel, 1013, 1)
        with open(os.path.join(base, "metadata_scan.json"), "w", encoding="utf-8") as handle:
            json.dump({"id": 1013, "dir": old_rel, "has_metadata": False}, handle)

        plan = library_layout.plan(self.root)
        library_layout.apply(plan, dry_run=False, merge=True)
        with open(os.path.join(self.root, "作品", "1013_甲", "metadata_scan.json"), encoding="utf-8") as handle:
            record = json.load(handle)
        self.assertEqual(record["dir"], "作品/1013_甲")


class ParkAndRepairTest(LayoutTest):
    """重复副本挪到一边、缺报告的会话重建。"""

    def test_park_moves_duplicate_copy_aside(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/2001_甲", 2001, 1)
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_002/2001_甲", 2001, 4)
        plan = library_layout.plan(self.root)
        result = library_layout.park_duplicates(plan, self.root, dry_run=False)
        self.assertEqual(result["parked"], 1)
        parked = os.path.join(self.root, library_layout.DUPLICATE_DIR_NAME, "2001_甲")
        self.assertTrue(os.path.isdir(parked))
        self.assertEqual(result["errors"], [])

    def test_park_does_not_overwrite_same_name(self):
        self.make_session()
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_001/2002_甲", 2002, 1)
        self.make_work("AI元数据扫描/20261101-101109_6f1a22/batch_002/2002_甲", 2002, 2)
        parked_dir = os.path.join(self.root, library_layout.DUPLICATE_DIR_NAME, "2002_甲")
        os.makedirs(parked_dir, exist_ok=True)
        plan = library_layout.plan(self.root)
        library_layout.park_duplicates(plan, self.root, dry_run=False)
        self.assertTrue(os.path.isdir(parked_dir))
        self.assertTrue(os.path.isdir(parked_dir + "_2"))

    def test_cleanup_keeps_session_directory(self):
        """批次目录可以清，会话目录不能：那是历史记录的载体。"""
        session = self.make_session("20261101-777777_keep")
        batch = os.path.join(session, "batch_001")
        os.makedirs(batch, exist_ok=True)
        removed = library_layout._cleanup_empty(batch, self.root, stop_at=os.path.dirname(session))
        self.assertEqual(removed, ["AI元数据扫描/20261101-777777_keep/batch_001"])
        self.assertTrue(os.path.isdir(session), "会话目录被误删了")

    def _write_origin(self, work_dir, session, batch):
        path = os.path.join(work_dir, "info.json")
        info = {}
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as handle:
                info = json.load(handle)
        info["origin"] = {"source": "scan", "session": session, "batch": batch}
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(info, handle, ensure_ascii=False)

    def test_repair_reports_rebuilds_missing_session(self):
        session = self.make_session("20261101-999999_dead")
        report_path = os.path.join(session, "report.json")
        os.remove(report_path)
        work = self.make_work("作品/2003_甲", 2003, 2)
        self._write_origin(work, "20261101-999999_dead", "batch_003")

        result = library_layout.repair_reports(self.root, dry_run=False)
        self.assertEqual(result["created"], ["20261101-999999_dead"])
        with open(report_path, encoding="utf-8") as handle:
            data = json.load(handle)
        self.assertTrue(data["synthesized"])
        self.assertEqual([work["id"] for work in data["works"]], [2003])
        self.assertEqual(data["works"][0]["batch"], "batch_003")

    def test_repair_reports_skips_existing(self):
        session = self.make_session("20261101-888888_live")
        work = self.make_work("作品/2004_甲", 2004, 1)
        self._write_origin(work, "20261101-888888_live", "batch_001")
        result = library_layout.repair_reports(self.root, dry_run=False)
        self.assertEqual(result["created"], [])
        self.assertIn("20261101-888888_live", result["skipped"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
