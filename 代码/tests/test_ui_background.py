"""界面背景图（输出/.ui）与「关注作者」标记。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG_BYTES = b"\xff\xd8\xff" + b"\x00" * 32


class UiBackgroundTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        self._tmp.cleanup()

    def test_save_png_and_find(self):
        result = server.api_ui_background_set(PNG_BYTES, "a.png")
        self.assertTrue(result["ok"])
        self.assertEqual(result["ext"], ".png")
        path = server.find_ui_background()
        self.assertTrue(path.endswith("background.png"))
        with open(path, "rb") as handle:
            self.assertEqual(handle.read(), PNG_BYTES)

    def test_replaces_old_background(self):
        server.api_ui_background_set(PNG_BYTES, "a.png")
        server.api_ui_background_set(JPG_BYTES, "b.jpg")
        found = [n for n in os.listdir(os.path.join(self._tmp.name, ".ui")) if n.startswith("background.")]
        self.assertEqual(found, ["background.jpg"])

    def test_rejects_non_image(self):
        with self.assertRaises(server.PixivError) as ctx:
            server.api_ui_background_set(b"hello world", "a.txt")
        self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(server.find_ui_background(), "")

    def test_rejects_empty(self):
        with self.assertRaises(server.PixivError):
            server.api_ui_background_set(b"", "")

    def test_clear(self):
        server.api_ui_background_set(PNG_BYTES, "a.png")
        result = server.api_ui_background_clear()
        self.assertTrue(result["ok"])
        self.assertEqual(result["removed"], 1)
        self.assertEqual(server.find_ui_background(), "")

    def test_author_followed_flag(self):
        followed = server.illust_author({"user": {"id": 5, "name": "A", "account": "a", "is_followed": True}})
        plain = server.illust_author({"user": {"id": 6, "name": "B", "account": "b"}})
        self.assertTrue(followed["followed"])
        self.assertFalse(plain["followed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
