"""本地图片检查、组件探测与自动安装的安全边界。

    python -m unittest discover -s tests -v
"""

import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402


def png_chunk(ctype, payload):
    crc = zlib.crc32(payload, zlib.crc32(ctype)) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)


def make_png(texts):
    """最小 PNG，只带若干 tEXt 块（不需要有效像素数据）。"""
    ihdr = struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)
    body = png_chunk(b"IHDR", ihdr)
    for keyword, text in texts:
        body += png_chunk(b"tEXt", keyword.encode() + b"\x00" + text.encode())
    return b"\x89PNG\r\n\x1a\n" + body + png_chunk(b"IEND", b"")


class LocalInspectTest(unittest.TestCase):
    def test_accepts_png_and_reports_filename(self):
        data = make_png([("parameters", "masterpiece, 1girl\nSteps: 20, Sampler: Euler a")])
        result = server.api_inspect_local("我的图.png", data)
        self.assertTrue(result["ok"])
        self.assertEqual(result["filename"], "我的图.png")
        self.assertEqual(result["bytes"], len(data))
        self.assertEqual(result["format"], "png")
        self.assertTrue(result["has_ai_markers"])

    def test_plain_png_without_metadata(self):
        result = server.api_inspect_local("plain.png", make_png([]))
        self.assertTrue(result["ok"])
        self.assertFalse(result["has_ai_markers"])
        self.assertFalse(result["damaged"])

    def test_rejects_non_image_extension(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_inspect_local("evil.exe", b"MZ")
        self.assertEqual(ctx.exception.status, 400)

    def test_rejects_empty_body(self):
        with self.assertRaises(server.PixivError):
            server.api_inspect_local("a.png", b"")

    def test_path_in_filename_is_stripped(self):
        result = server.api_inspect_local("C:/tmp/../x/猫.png", make_png([]))
        self.assertEqual(result["filename"], "猫.png")


class CapabilitiesTest(unittest.TestCase):
    def test_shape(self):
        cap = server.api_capabilities()
        self.assertTrue(cap["ok"])
        self.assertIsInstance(cap["items"], list)
        keys = [item["key"] for item in cap["items"]]
        self.assertIn("pywebview", keys)
        self.assertIn("pillow", keys)
        self.assertIsInstance(cap["auto_login_ready"], bool)
        for item in cap["items"]:
            self.assertIn("installed", item)
            self.assertIn("installable", item)

    def test_module_available_helper(self):
        self.assertTrue(server._module_available("json"))
        self.assertFalse(server._module_available("definitely-not-a-module-xyz"))


class DepsGuardTest(unittest.TestCase):
    def test_rejects_arbitrary_package(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_deps_install({"package": "requests; rm -rf /"})
        self.assertEqual(ctx.exception.status, 400)

    def test_rejects_empty_package(self):
        with self.assertRaises(server.PixivError):
            server.api_deps_install({})

    def test_unknown_task_is_404(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_deps_status("nope")
        self.assertEqual(ctx.exception.status, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
