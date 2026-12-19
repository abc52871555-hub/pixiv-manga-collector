"""外观预设：保存 / 列表 / 应用 / 删除 / 上限 3 个，背景图随预设复制。"""

import json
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

    def _user_presets(self):
        return [p for p in server.api_ui_presets_list()["presets"] if not p.get("builtin")]

    def test_builtin_mist_is_listed_and_protected(self):
        data = server.api_ui_presets_list()
        self.assertEqual(data["defaultId"], server.BUILTIN_UI_PRESET_ID)
        builtin = [p for p in data["presets"] if p.get("builtin")]
        self.assertEqual(len(builtin), 1)
        self.assertEqual(builtin[0]["name"], "雾")
        self.assertTrue(builtin[0]["hasBg"])
        self.assertEqual(builtin[0]["settings"]["cardAlpha"], 0.59)
        with self.assertRaises(server.PixivError) as ctx:
            server.api_ui_presets_delete({"id": builtin[0]["id"]})
        self.assertEqual(ctx.exception.status, 400)

    def test_legacy_20_bundled_mist_is_hidden(self):
        folder = os.path.join(server._preset_root(), "5fe3a741")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as handle:
            json.dump({"id": "5fe3a741", "name": "雾", "settings": {"blur": 4}}, handle)
        self.assertEqual(self._user_presets(), [])
        self.assertEqual(len([p for p in server.api_ui_presets_list()["presets"] if p.get("builtin")]), 1)

    def test_save_and_list(self):
        server.api_ui_background_set(PNG, "a.png")
        result = self._save("夜间")
        self.assertTrue(result["ok"])
        presets = server.api_ui_presets_list()["presets"]
        self.assertEqual(len(presets), 2)
        night = next(p for p in presets if p["name"] == "夜间")
        self.assertTrue(night["hasBg"])
        self.assertEqual(night["settings"]["font"], "kuaile")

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
        self.assertEqual([p for p in data["presets"] if not p.get("builtin")], [])
        self.assertEqual(self._user_presets(), [])

    def test_limit_three(self):
        for index in range(3):
            self._save(f"预设{index}")
        with self.assertRaises(server.PixivError) as ctx:
            self._save("第四个")
        self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(len(self._user_presets()), 3)

    def test_settings_are_sanitized(self):
        result = self._save("坏值", {"blur": 999, "glassBlur": -3, "cardAlpha": 9,
                                     "font": "unknown"})
        preset = next(p for p in server.api_ui_presets_list()["presets"] if p["name"] == "坏值")
        settings = preset["settings"]
        self.assertEqual(settings["blur"], 24)
        self.assertEqual(settings["glassBlur"], 0)
        self.assertEqual(settings["cardAlpha"], 1.0)
        self.assertEqual(settings["font"], "default")
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
