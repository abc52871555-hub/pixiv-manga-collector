"""下载后分类：检查数据残留，把有残留的作品挪到 输出/有数据/。

    python -m unittest discover -s tests -v
"""

import json
import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


def png_chunk(ctype, payload):
    crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def make_png(texts):
    ihdr = struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)
    body = png_chunk(b"IHDR", ihdr)
    for keyword, text in texts:
        body += png_chunk(b"tEXt", keyword.encode() + b"\x00" + text.encode())
    body += png_chunk(b"IDAT", zlib.compress(b"\x00" + b"\x80\x60\x40" * 8))
    return b"\x89PNG\r\n\x1a\n" + body + png_chunk(b"IEND", b"")


class ClassifyTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        self._old_inspect = server._inspect_work_dir
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))
        self.work = os.path.join(self._tmp.name, "作品", "111_测试作品")
        os.makedirs(self.work, exist_ok=True)
        with open(os.path.join(self.work, "111_p00.png"), "wb") as handle:
            handle.write(make_png([("parameters", "1girl, Steps: 20")]))
        with open(os.path.join(self.work, "111_p01.png"), "wb") as handle:
            handle.write(make_png([]))
        self.job = server.DownloadJob("t", [{"id": 111, "title": "测试作品"}])
        self.job._items = [{"id": 111, "state": "done", "dir": self.work}]

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        server._inspect_work_dir = self._old_inspect
        library_index.close_index()
        self._tmp.cleanup()

    def test_inspect_work_dir_detects_residue(self):
        result = server._inspect_work_dir(self.work)
        self.assertTrue(result["has_metadata"])
        self.assertTrue(any("parameters" in m for m in result["markers"]))
        self.assertGreaterEqual(result["pages_checked"], 1)

    def test_inspect_work_dir_clean_folder(self):
        clean = os.path.join(self._tmp.name, "作品", "222_干净")
        os.makedirs(clean, exist_ok=True)
        with open(os.path.join(clean, "222_p00.png"), "wb") as handle:
            handle.write(make_png([]))
        result = server._inspect_work_dir(clean)
        self.assertFalse(result["has_metadata"])

    def test_classify_moves_residue_work(self):
        self.job._classify_works()
        target = os.path.join(self._tmp.name, server.RESIDUE_DIR_NAME, "111_测试作品")
        self.assertTrue(os.path.isdir(target), "有残留的作品应该被移动到 有数据/")
        self.assertFalse(os.path.isdir(self.work))
        self.assertEqual(self.job._items[0]["dir"], target)
        report = json.load(open(os.path.join(target, "metadata_scan.json"), encoding="utf-8"))
        self.assertTrue(report["has_metadata"])
        self.assertTrue(any("parameters" in m for m in report["markers"]))
        self.assertTrue(report["exposure"]["field_count"] >= 1)

    def test_classify_keeps_clean_work(self):
        server._inspect_work_dir = lambda work_dir, max_pages=3: {
            "has_metadata": False, "markers": [], "pages_checked": 1, "field_count": 0,
        }
        self.job._classify_works()
        self.assertTrue(os.path.isdir(self.work), "干净作品应该留在 作品/")
        self.assertFalse(os.path.exists(os.path.join(self._tmp.name, server.RESIDUE_DIR_NAME)))
        self.assertFalse(os.path.exists(os.path.join(self.work, "metadata_scan.json")))

    def test_classify_moves_all_works(self):
        second = os.path.join(self._tmp.name, "作品", "333_第二个")
        os.makedirs(second, exist_ok=True)
        with open(os.path.join(second, "333_p00.png"), "wb") as handle:
            handle.write(make_png([("prompt", "masterpiece")]))
        self.job._items.append({"id": 333, "state": "done", "dir": second})
        self.job._classify_works()
        root = os.path.join(self._tmp.name, server.RESIDUE_DIR_NAME)
        self.assertTrue(os.path.isdir(os.path.join(root, "111_测试作品")))
        self.assertTrue(os.path.isdir(os.path.join(root, "333_第二个")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
