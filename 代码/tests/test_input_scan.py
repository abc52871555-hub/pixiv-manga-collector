"""输入文件夹扫描：目录布局、快速标记、详情与路径安全。

    python -m unittest discover -s tests -v
"""

import os
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


def png_chunk(ctype, payload):
    crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def make_png(texts, size=8):
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    raw = b"\x00" + b"\x80\x60\x40" * size
    body = png_chunk(b"IHDR", ihdr)
    for keyword, text in texts:
        body += png_chunk(b"tEXt", keyword.encode() + b"\x00" + text.encode())
    body += png_chunk(b"IDAT", zlib.compress(raw * size))
    return b"\x89PNG\r\n\x1a\n" + body + png_chunk(b"IEND", b"")


class InputScanTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_input = server.INPUT_DIR
        server.INPUT_DIR = self._tmp.name
        with server._INPUT_CACHE_LOCK:
            server._INPUT_CACHE.clear()

    def tearDown(self):
        server.INPUT_DIR = self._old_input
        with server._INPUT_CACHE_LOCK:
            server._INPUT_CACHE.clear()
        self._tmp.cleanup()

    def _write(self, rel, data):
        path = os.path.join(self._tmp.name, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def test_walk_finds_images_recursively_and_skips_others(self):
        self._write("a.png", make_png([]))
        self._write("sub/b.jpg", b"\xff\xd8\xff\xe0" + b"0" * 16)
        self._write("sub/deep/c.webp", b"RIFF\x00\x00\x00\x00WEBP")
        self._write("notes.txt", b"hello")
        self._write(".hidden.png", make_png([]))
        found = [rel for rel, _full in server._input_walk()]
        self.assertIn("a.png", found)
        self.assertIn("sub/b.jpg", found)
        self.assertIn("sub/deep/c.webp", found)
        self.assertNotIn("notes.txt", found)
        self.assertNotIn(".hidden.png", found)

    def test_scan_flags_ai_and_sorts_it_first(self):
        self._write("plain.png", make_png([]))
        self._write("ai.png", make_png([("parameters", "1girl, Steps: 28, Sampler: Euler a")]))
        data = server.api_input_scan()
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["ai_count"], 1)
        self.assertEqual(data["items"][0]["rel"], "ai.png")
        self.assertTrue(data["items"][0]["has_ai"])
        self.assertFalse(data["items"][1]["has_ai"])

    def test_scan_reports_file_size_and_thumb_url(self):
        self._write("plain.png", make_png([]))
        item = server.api_input_scan()["items"][0]
        self.assertGreater(item["size"], 0)
        self.assertIn("/api/input/thumb?p=", item["thumb"])
        # <img> 发不了 header，所以地址里必须带一次性 token
        self.assertIn("k=" + server.STATE.api_token, item["thumb"])

    def test_detail_returns_fields_and_evidence(self):
        self._write("ai.png", make_png([("parameters", "masterpiece, Steps: 20")]))
        result = server.api_input_detail("ai.png")
        self.assertTrue(result["ok"])
        self.assertTrue(result["has_ai_markers"])
        self.assertIn("png:text:parameters", result["fields"])
        self.assertIn("Steps: 20", result["evidence"])
        self.assertEqual(result["filename"], "ai.png")

    def test_detail_rejects_traversal(self):
        self._write("ok.png", make_png([]))
        with self.assertRaises(server.PixivError) as ctx:
            server.api_input_detail("../../server.py")
        self.assertEqual(ctx.exception.status, 400)

    def test_scan_of_empty_folder(self):
        data = server.api_input_scan()
        self.assertEqual(data["count"], 0)
        self.assertEqual(data["items"], [])
        self.assertFalse(data["truncated"])

    def test_scan_is_cached_between_calls(self):
        self._write("plain.png", make_png([]))
        first = server.api_input_scan()
        second = server.api_input_scan()
        self.assertEqual(first["count"], second["count"])
        self.assertTrue(second["items"][0].get("cached"))

    def test_force_rescan_drops_cache(self):
        self._write("plain.png", make_png([]))
        server.api_input_scan()
        forced = server.api_input_scan(force=True)
        self.assertFalse(forced["items"][0].get("cached"))


class InputLayoutTest(unittest.TestCase):
    def test_media_url_carries_token(self):
        url = server._input_media_url("thumb", "子目录/a b.png")
        self.assertTrue(url.startswith("/api/input/thumb?p="))
        self.assertIn("%E5%AD%90", url)      # 中文被百分号编码
        self.assertIn("%20", url)            # 空格被编码
        self.assertIn(server.STATE.api_token, url)

    def test_three_folder_layout_constants(self):
        # 代码放在 代码/ 下时，输入输出应指向它的上级目录
        if os.path.basename(server.BASE_DIR) == "代码":
            self.assertTrue(server.THREE_FOLDER_LAYOUT)
            parent = os.path.dirname(server.BASE_DIR)
            self.assertEqual(server.os.path.dirname(server.INPUT_DIR), parent)
            self.assertEqual(server.os.path.dirname(server.OUTPUT_DIR), parent)
        else:
            self.assertFalse(server.THREE_FOLDER_LAYOUT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
