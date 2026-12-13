"""界面外观资产：5 个滑块、字体选择器、字体文件、玻璃/遮罩模糊规则。

    python -m unittest discover -s tests -v
"""

import io
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")


def read(name):
    with io.open(os.path.join(WEB, name), encoding="utf-8") as handle:
        return handle.read()


class UiAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("index.html")
        cls.css = read("library.css")
        cls.style_css = read("style.css")
        cls.js = read("app.js")

    def test_five_sliders_exist(self):
        for slider_id in ("bgBlur", "glassBlur", "maskBlur", "cardAlpha", "btnAlpha"):
            self.assertIn(f'id="{slider_id}"', self.html, f"缺少滑块 {slider_id}")
            self.assertIn(f'id="{slider_id}Val"', self.html, f"缺少数值 {slider_id}Val")

    def test_alpha_sliders_allow_zero(self):
        for slider_id in ("cardAlpha", "btnAlpha"):
            pattern = re.compile(r'id="%s"[^>]*min="0"' % slider_id)
            self.assertRegex(self.html, pattern, f"{slider_id} 的 min 应为 0")

    def test_font_selector(self):
        self.assertIn('id="fontMenu"', self.html)
        self.assertIn('data-font="kuaile"', self.html)
        self.assertIn("font-kuaile", self.js)
        self.assertIn("ZCOOL KuaiLe", self.css)

    def test_font_file_is_ttf(self):
        path = os.path.join(WEB, "fonts", "ZCOOLKuaiLe-Regular.ttf")
        self.assertTrue(os.path.isfile(path), "字体文件不存在")
        with open(path, "rb") as handle:
            head = handle.read(4)
        self.assertEqual(head, b"\x00\x01\x00\x00", "不是 TrueType 字体")
        self.assertGreater(os.path.getsize(path), 200 * 1024)

    def test_glass_and_mask_vars(self):
        for var in ("--ui-glass-blur", "--ui-mask-blur", "--ui-bg-blur", "--ui-card-alpha", "--ui-button-alpha"):
            self.assertIn(var, self.css, f"CSS 缺少 {var}")
            self.assertIn(var, self.js, f"JS 没有设置 {var}")
        self.assertIn(".key-dialog::backdrop", self.css)

    def test_zero_value_bug_fixed(self):
        # 旧写法 (Number(...) || 100) 会把 0 变成 100
        self.assertNotIn("Number(els.cardAlpha.value) || 100", self.js)
        self.assertNotIn("Number(els.btnAlpha.value) || 100", self.js)

    def test_r18g_filter_controls(self):
        # 主界面：排除 R-18G 勾选框，默认勾上
        self.assertRegex(self.html, r'id="excludeR18G"[^>]*checked')
        self.assertIn("excludeR18GEnabled", self.js)
        self.assertIn("exclude_r18g", self.js)
        self.assertIn("is_r18g", self.js)

    def test_browse_r18_selector(self):
        self.assertIn('id="browseR18"', self.html)
        for mode in ("all", "no", "only"):
            self.assertIn(f'data-r18="{mode}"', self.html)
        self.assertIn("setBrowseR18", self.js)
        self.assertIn("pixiv-browse-r18", self.js)

    def test_custom_font_menu(self):
        # 不再使用原生 select
        self.assertNotIn('id="uiFont"', self.html)
        self.assertIn('id="fontBtn"', self.html)
        self.assertIn('id="fontMenu"', self.html)
        self.assertIn('data-font="kuaile"', self.html)

    def test_new_result_tools(self):
        self.assertIn('id="mainScanBtn"', self.html)
        self.assertIn('id="refreshResultsBtn"', self.html)
        self.assertIn('id="scanConfirm"', self.html)
        self.assertIn('id="browseBlockedBtn"', self.html)
        self.assertIn("pixiv-blocked-authors", self.js)
        self.assertIn("maybeAutoLoadSimilar", self.js)
        self.assertIn("prepareAiScan", self.js)
        self.assertIn("dropBlockedAuthors", self.js)

    def test_app_settings_panel(self):
        self.assertIn('id="settingsBtn"', self.html)
        self.assertIn('id="appSettings"', self.html)
        self.assertIn('id="menuPrefsBrowse"', self.html)
        self.assertIn('id="menuPrefsMain"', self.html)
        self.assertIn('data-settings-tab="menus"', self.html)
        self.assertIn('id="settingsMenus"', self.html)
        # 账号 / 背景不再用顶栏弹层，账号完全进设置
        self.assertNotIn('id="accountPop"', self.html)
        self.assertNotIn('id="bgBtn"', self.html)
        self.assertNotIn('id="account"', self.html)
        self.assertIn('id="accountState"', self.html)
        self.assertIn("pixiv-context-menus", self.js)
        self.assertIn("addWorkIdToGrab", self.js)
        self.assertIn("addWorkTagsToGrab", self.js)
        # 两个菜单分别定义
        self.assertIn("BROWSE_MENU_DEFS", self.js)
        self.assertIn("MAIN_MENU_DEFS", self.js)

    def test_appearance_panel(self):
        self.assertIn('id="appearanceBtn"', self.html)
        self.assertIn('id="appearancePop"', self.html)
        self.assertIn('id="presetList"', self.html)
        self.assertIn('id="appearanceReset"', self.html)
        self.assertIn('saveAppearancePreset', self.js)
        self.assertIn('setupAppearancePanel', self.js)

    def test_merged_works_tab(self):
        self.assertIn('id="tabWorks"', self.html)
        self.assertNotIn('id="tabTag"', self.html)
        self.assertNotIn('id="tabSimilar"', self.html)
        self.assertIn('syncWorksModeFromIds', self.js)

    def test_top_download_and_no_exact(self):
        self.assertIn('id="downloadTopBtn"', self.html)
        self.assertNotIn('id="idActionSwitch"', self.html)
        self.assertNotIn('id="idActionExact"', self.html)

    def test_top_progress_and_ai_filter(self):
        self.assertIn('id="topProgress"', self.html)
        self.assertIn('id="onlyAiToggle"', self.html)
        self.assertIn('id="filterEmpty"', self.html)
        self.assertIn('visibleMainItems', self.js)
        self.assertNotIn('id="topProgress" hidden', self.html)
        self.assertNotIn('id="downloadBtn"', self.html)
        self.assertEqual(self.html.count('id="onlyAiToggle"'), 1)

    def test_blur_covers_background_and_header(self):
        self.assertIn('blur(max(var(--ui-bg-blur', self.css)
        self.assertIn('.rail-head, .segment, .topbar', self.css)
        self.assertIn('var(--ui-glass-blur', self.style_css)
        self.assertIn('z-index: 45', self.style_css)

    def test_translucent_buttons_keep_tab_shape(self):
        # 标签页本来就是文字 + 下划线，不能被按钮透明度变成方块
        self.assertNotIn('.chip, .tab,', self.css)
        self.assertIn('.ws-head { border-radius', self.style_css)

    def test_tag_string_actions(self):
        self.assertNotIn('id="tagPresets"', self.html)
        self.assertIn('id="clearTagsBtn"', self.html)
        self.assertIn('保存标签串', self.html)

    def test_browse_page_mode(self):
        self.assertIn('id="browseModeSelect"', self.html)
        self.assertIn('id="browsePageSizeSelect"', self.html)
        self.assertIn('id="browsePager"', self.html)
        self.assertIn('persistBrowsePagePrefs', self.js)

    def test_page_mode(self):
        self.assertIn('id="pageModeSelect"', self.html)
        self.assertIn('id="pageSizeSelect"', self.html)
        self.assertIn('id="gridPager"', self.html)
        self.assertIn('id="topCancelBtn"', self.html)
        self.assertIn('id="topRetryBtn"', self.html)
        self.assertIn('.dock { display: none', self.style_css)
        self.assertIn('renderGridPager', self.js)

    def test_main_scan_is_ai_only(self):
        self.assertIn('id="mainScanBtn"', self.html)
        self.assertIn('扫描 AI 数据', self.html)
        self.assertIn('mainScanAuto', self.js)
        self.assertIn('item.is_ai', self.js)

    def test_main_menu_has_browse_actions(self):
        for key in ('bookmarkPublic', 'bookmarkPrivate', 'follow', 'block', 'copyTags'):
            self.assertIn(key, self.js)

    def test_related_ai_scan_supported(self):
        self.assertIn('/api/related/start', self.js)
        self.assertIn('item.is_ai', self.js)

    def test_scan_button_moved_to_header(self):
        scan_index = self.html.index('id="scanBtn"')
        tools_index = self.html.index('class="ws-tools"')
        self.assertGreater(scan_index, tools_index)
        self.assertNotIn('id="scanBtn"', self.html[scan_index + 20:])

    def test_p0_consistency(self):
        # 拉黑/筛选要同时作用到后端
        self.assertIn("blockedAuthorPayload", self.js)
        self.assertIn("blocked_author_ids", self.js)
        # AI 扫描确认列表要变成实际第一批
        self.assertIn("seed_ids", self.js)
        self.assertIn("pendingIds", self.js)
        # 逛逛关窗暂停
        self.assertIn("paused", self.js)


if __name__ == "__main__":
    unittest.main(verbosity=2)
