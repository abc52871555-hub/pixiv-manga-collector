"""外观预设：保存 / 列表 / 应用 / 删除 / 上限 3 个，背景图随预设复制。"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import server  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


class PresetTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        self._tmp.cleanup()

    def _save(self, name, settings=None):
        return server.api_ui_presets_save({
            "name": name,
            "settings": settings or {"blur": 6, "glassBlur": 3, "maskBlur": 2,
                                     "cardAlpha": 0.6, "btnAlpha": 0.8, "font": "kuaile"},
        })

    def test_save_and_list(self):
        server.api_ui_background_set(PNG, "a.png")
        result = self._save("夜间")
        self.assertTrue(result["ok"])
        presets = server.api_ui_presets_list()["presets"]
        self.assertEqual(len(presets), 1)
        self.assertEqual(presets[0]["name"], "夜间")
        self.assertTrue(presets[0]["hasBg"])
        self.assertEqual(presets[0]["settings"]["font"], "kuaile")

    def test_apply_restores_settings_and_background(self):
        server.api_ui_background_set(PNG, "a.png")
        preset_id = self._save("夜间")["id"]
        server.api_ui_background_clear()
        self.assertEqual(server.find_ui_background(), "")
        data = server.api_ui_presets_apply({"id": preset_id})
        self.assertTrue(data["ok"])
        self.assertEqual(data["settings"]["blur"], 6)
        self.assertTrue(server.find_ui_background())

    def test_delete(self):
        preset_id = self._save("随时删")["id"]
        data = server.api_ui_presets_delete({"id": preset_id})
        self.assertEqual(data["presets"], [])
        self.assertEqual(server.api_ui_presets_list()["presets"], [])

    def test_limit_three(self):
        for index in range(3):
            self._save(f"预设{index}")
        with self.assertRaises(server.PixivError) as ctx:
            self._save("第四个")
        self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(len(server.api_ui_presets_list()["presets"]), 3)

    def test_settings_are_sanitized(self):
        result = self._save("坏值", {"blur": 999, "glassBlur": -3, "cardAlpha": 9,
                                     "font": "unknown"})
        settings = server.api_ui_presets_list()["presets"][0]["settings"]
        self.assertEqual(settings["blur"], 24)
        self.assertEqual(settings["glassBlur"], 0)
        self.assertEqual(settings["cardAlpha"], 1.0)
        self.assertEqual(settings["font"], "default")
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
