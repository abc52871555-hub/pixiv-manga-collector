import json, os, shutil, socket, struct, subprocess, sys, time, unittest, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _pick_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


# 默认用临时端口，避免和正在运行的 8765 实例冲突；需要固定端口时可设环境变量。
PORT = int(os.environ.get("PIXIV_UI_TEST_PORT", "0") or 0) or _pick_port()
URL = f"http://127.0.0.1:{PORT}"
FIXTURE = os.path.join(os.path.dirname(ROOT), "输出", "__uitest__")
try:
    from playwright.sync_api import sync_playwright
except ImportError:  # 没装 playwright 就跳过
    sync_playwright = None

GRAPH = {"1": {"inputs": {"ckpt_name": "demo.safetensors"}}, "2": {"inputs": {"text": "1girl, test prompt"}},
         "3": {"inputs": {"text": "lowres"}}, "4": {"inputs": {"width": 832, "height": 1216}},
         "5": {"inputs": {"seed": 1, "steps": 20, "cfg": 5, "sampler_name": "euler", "scheduler": "normal", "positive": ["2", 0], "negative": ["3", 0]}}}


def make_png(path):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = (b"\x00" + bytes((138, 160, 184)) * 64) * 64
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"tEXt", b"prompt\x00" + json.dumps(GRAPH).encode()) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def setUpModule():
    if sync_playwright is None:
        raise unittest.SkipTest("未安装 playwright")
    folder = os.path.join(FIXTURE, "700000001_demo")
    os.makedirs(folder, exist_ok=True)
    make_png(os.path.join(folder, "700000001_p0.png"))
    with open(os.path.join(folder, "info.json"), "w", encoding="utf-8") as f:
        json.dump({"id": 700000001, "title": "测试作品", "author": {"id": 1, "name": "测试作者"}, "tags": ["AIイラスト"], "page_count": 1, "type": "illust"}, f, ensure_ascii=False)
    global server
    server = subprocess.Popen([sys.executable, "server.py", "--port", str(PORT)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        try:
            socket.create_connection(("127.0.0.1", PORT), 0.3).close()
            break
        except OSError:
            time.sleep(0.25)


def tearDownModule():
    if sync_playwright is None:
        return
    server.terminate()
    server.wait(5)
    shutil.rmtree(FIXTURE, ignore_errors=True)


SLIDERS = "([a,b,c,d])=>{for(const [id,v] of [['cardAlpha',a],['glassBlur',b],['maskBlur',c]]){const r=document.getElementById(id);r.value=v;r.dispatchEvent(new Event('input',{bubbles:true}))}}"
OPAQUE = """(root)=>[root,...root.querySelectorAll('*')].filter(n=>{const s=getComputedStyle(n);if(s.display==='none'||/^(IMG|svg|path|PROGRESS|INPUT)$/.test(n.tagName))return false;
const m=(s.backgroundColor.match(/[\\d.]+/g)||[]);const a=s.backgroundColor==='rgba(0, 0, 0, 0)'?0:(m.length>3?+m[3]:1);return a>0.15}).map(n=>n.className||n.tagName)"""


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def page(self, w=1280, h=720):
        g = self.browser.new_page(viewport={"width": w, "height": h})
        self.errors = []
        g.on("pageerror", lambda e: self.errors.append(str(e)))
        g.goto(URL)
        g.wait_for_timeout(1500)
        self.addCleanup(g.close)
        return g


class UI(Base):
    def test_top_buttons_behave_the_same(self):
        g = self.page()
        for btn in ("#settingsBtn", "#networkBtn", "#inspectLocalBtn"):
            g.click(btn)
            g.wait_for_timeout(250)
            self.assertFalse(g.evaluate("!!document.querySelector('dialog:modal')"), f"{btn} 不应是带遮罩的窗口")
            self.assertEqual(g.evaluate("document.querySelectorAll('dialog.top-panel[open]').length"), 1)
        g.click("#appearanceBtn")
        g.wait_for_timeout(250)
        self.assertEqual(g.evaluate("document.querySelectorAll('dialog.top-panel[open]').length"), 0, "打开别的面板要先收起")
        g.click("#settingsBtn")
        g.keyboard.press("Escape")
        g.wait_for_timeout(200)
        self.assertEqual(g.evaluate("document.querySelectorAll('dialog.top-panel[open]').length"), 0)
        self.assertEqual(self.errors, [])

    def test_library_first_open_has_stable_width(self):
        g = self.page()
        g.evaluate("window.__w=[];const d=document.getElementById('libraryDialog');const t=()=>{const w=Math.round(d.getBoundingClientRect().width);if(w)window.__w.push(w);if(window.__w.length<40)requestAnimationFrame(t)};requestAnimationFrame(t)")
        g.click("#libraryBtn")
        g.wait_for_timeout(700)
        self.assertEqual(len(set(g.evaluate("window.__w"))), 1, "下载库打开时宽度不应变化")

    def test_pages_have_same_effective_opacity(self):
        g = self.page()
        g.evaluate(SLIDERS, [50, 0, 0, 100])
        js = "([s,x,y])=>{const r=document.querySelector(s);let k=1;for(const n of document.elementsFromPoint(x,y)){if(!r.contains(n))continue;const c=getComputedStyle(n).backgroundColor,m=c.match(/[\\d.]+/g)||[];k*=1-(c==='rgba(0, 0, 0, 0)'?0:(m.length>3?+m[3]:1))}return +(1-k).toFixed(2)}"
        g.click("#libraryBtn")
        g.wait_for_timeout(900)
        lib = g.evaluate(js, ["#libraryDialog", 1000, 650])
        g.click(".tb-plus")
        g.wait_for_timeout(300)
        nav = g.evaluate(js, [".tb-nav", 1000, 650])
        self.assertEqual((lib, nav), (0.5, 0.5))

    def test_popups_follow_opacity_slider(self):
        g = self.page()
        g.evaluate(SLIDERS, [0, 0, 0, 0])
        for btn in ("#appearanceBtn", ".mk-btn", ".dl-btn", "#settingsBtn"):
            g.click(btn)
            g.wait_for_timeout(300)
            sel = {"#appearanceBtn": "#appearancePop", "#settingsBtn": "dialog.top-panel[open]"}.get(btn, ".dd:not([hidden])")
            self.assertEqual(g.evaluate(OPAQUE, g.locator(sel).first.element_handle()), [], f"{btn} 弹出层有元素没跟着透明度")
            g.keyboard.press("Escape")
            g.mouse.click(5, 400)

    def test_viewer_parses_comfy_prompt(self):
        g = self.page()
        g.click("#libraryBtn")
        g.wait_for_timeout(1500)
        g.locator(".library-card-cover").first.click()
        g.wait_for_timeout(2500)
        text = g.locator("#libViewerRight").inner_text()
        self.assertTrue("test prompt" in text and "demo.safetensors" in text, text[:200])

    def test_select_mode_changes_click_meaning(self):
        g = self.page()
        g.click("#libraryBtn")
        g.wait_for_timeout(1200)
        self.assertEqual(g.locator(".vx-only:visible").count(), 0)
        g.click("#libraryDialog .vx-pick")
        self.assertGreater(g.locator(".vx-only:visible").count(), 0)

    def test_narrow_windows_do_not_overflow(self):
        for w in (820, 560):
            g = self.page(w, 760)
            self.assertFalse(g.evaluate("document.documentElement.scrollWidth>innerWidth"), f"{w}px 出现横向滚动")

class UI2(Base):
    """第二批界面检查：遮罩模糊、合并的透明度、展开键、右键菜单设置页。"""

    def test_mask_blur_applies_to_dropdowns(self):
        g = self.page()
        g.evaluate(SLIDERS, [100, 0, 12, 100])
        info = "()=>{const m=document.querySelector('.float-mask');const s=getComputedStyle(m);return [s.opacity,s.backdropFilter]}"
        self.assertEqual(g.evaluate(info)[0], "0")
        for btn in ("#appearanceBtn", "#settingsBtn", ".dl-btn"):
            g.click(btn)
            g.wait_for_timeout(350)
            op, bf = g.evaluate(info)
            self.assertEqual(op, "1", btn)
            self.assertIn("blur(12px)", bf, btn)
            g.mouse.click(5, 400)
            g.keyboard.press("Escape")
            g.wait_for_timeout(300)

    def test_single_transparency_slider(self):
        g = self.page()
        g.click("#appearanceBtn")
        self.assertFalse(g.locator("#btnAlpha").is_visible())
        g.evaluate("()=>{const r=document.getElementById('cardAlpha');r.value=35;r.dispatchEvent(new Event('input',{bubbles:true}))}")
        self.assertEqual(g.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--ui-button-alpha')"), "0.35")

    def test_top_panel_can_expand(self):
        g = self.page()
        for btn, dlg in (("#inspectLocalBtn", "inputDialog"), ("#settingsBtn", "appSettings")):
            g.click(btn)
            g.wait_for_timeout(250)
            g.click(f"#{dlg} .panel-expand")
            g.wait_for_timeout(200)
            self.assertEqual(g.evaluate(f"Math.round(document.getElementById('{dlg}').getBoundingClientRect().width)"), 1280)
            g.click(f"#{dlg} .panel-expand")
            g.click(btn)

    def test_menu_prefs_are_grouped(self):
        g = self.page()
        g.click("#settingsBtn")
        g.wait_for_timeout(250)
        g.click("#appSettings >> text=右键菜单")
        g.wait_for_timeout(250)
        self.assertGreaterEqual(g.locator("#menuPrefsBrowse .menu-group").count(), 4)
        first = g.locator("#menuPrefsBrowse .menu-switch input").first
        before = first.is_checked()
        g.locator("#menuPrefsBrowse .menu-switch").first.click()
        self.assertNotEqual(first.is_checked(), before)


class UI3(Base):
    """第三批：入口统一、下载库自动加载、首次使用引导、失效设置收起。"""

    def test_entries_and_names(self):
        g = self.page()
        labels = g.locator(".topbar button").all_inner_texts()
        for want in ("逛逛", "下载库", "收藏", "网络与下载"):
            self.assertTrue(any(want in x for x in labels), f"顶栏缺少 {want}：{labels}")
        self.assertFalse(any("线路测试" in x for x in labels))
        g.click("#networkBtn")
        g.wait_for_timeout(250)
        self.assertEqual(g.locator("#settingsDialog h3:visible", has_text="AI 扫描").count(), 0)
        self.assertFalse(g.locator("#defaultBatch").is_visible())

    def test_topbar_entries_open_tabs(self):
        g = self.page()
        g.click("#favTopBtn")
        g.wait_for_timeout(500)
        self.assertTrue(g.locator(".tb-tab", has_text="收藏的作品").count() == 1)
        g.click("#browseTopEntryBtn")
        g.wait_for_timeout(500)
        self.assertTrue(g.locator(".tb-tab", has_text="逛逛").count() == 1)

    def test_first_run_card_when_not_connected(self):
        g = self.page()
        g.wait_for_timeout(2500)
        self.assertTrue(g.locator("#emptyState .first-run").is_visible())
        g.click("#emptyState [data-act=token]")
        g.wait_for_timeout(250)
        self.assertEqual(g.evaluate("document.querySelectorAll('dialog.top-panel[open]').length"), 1)

    def test_library_loads_more_on_scroll(self):
        extra = os.path.join(FIXTURE, "bulk")
        for i in range(130):
            d = os.path.join(extra, f"7100{i:05d}_w")
            os.makedirs(d, exist_ok=True)
            make_png(os.path.join(d, f"7100{i:05d}_p0.png"))
            with open(os.path.join(d, "info.json"), "w", encoding="utf-8") as f:
                json.dump({"id": int(f"7100{i:05d}"), "title": f"批量 {i}", "author": {"id": 1, "name": "A"}, "tags": [], "page_count": 1, "type": "illust"}, f, ensure_ascii=False)
        g = self.page()
        g.click("#libraryBtn")
        g.wait_for_selector(".library-card")
        g.wait_for_timeout(1500)
        first = g.evaluate("document.querySelectorAll('.library-card').length")
        self.assertLessEqual(first, 60)
        g.evaluate("()=>{document.getElementById('libMore').scrollIntoView({block:'end'})}")
        g.wait_for_timeout(2500)
        self.assertGreater(g.evaluate("document.querySelectorAll('.library-card').length"), first)


class UI4(Base):
    """第四批：右键菜单统一。"""

    def _ctx(self, g, target, expect):
        g.locator(target).first.click(button="right")
        g.wait_for_timeout(300)
        labels = g.locator(".vx-ctx button").all_inner_texts()
        self.assertTrue(labels, f"{target} 没有自定义右键菜单")
        for want in expect:
            self.assertTrue(any(want in x for x in labels), f"{target} 缺少「{want}」：{labels}")
        return labels

    def test_library_card_menu(self):
        g = self.page()
        g.click("#libraryBtn")
        g.wait_for_selector(".library-card")
        g.wait_for_timeout(800)
        self._ctx(g, ".library-card", ["看图", "打开作品文件夹", "复制到导出", "加入收藏", "复制 ID"])
        g.keyboard.press("ArrowDown")
        self.assertTrue(g.evaluate("document.activeElement.closest('.vx-ctx')!==null"), "方向键应能在菜单里移动")
        g.keyboard.press("Escape")
        self.assertEqual(g.locator(".vx-ctx").count(), 0)

    def test_tab_menu_has_close_right(self):
        g = self.page()
        g.click(".tb-plus")
        g.click(".tb-plus")
        g.locator(".tb-tab").nth(1).click(button="right")
        labels = g.locator(".vx-ctx button").all_inner_texts()
        self.assertIn("关闭右侧", labels)

    def test_favorites_and_bookmark_menus(self):
        g = self.page()
        g.evaluate("async()=>{await vxPost('/api/store',{key:'favs',value:{folders:['默认收藏夹','参考'],items:[{id:700000001,title:'测试作品',thumb_url:'/favicon.svg',author:{id:1,name:'作者'},folder:'默认收藏夹',added:1}],set:{}}});await vxPost('/api/store',{key:'marks',value:[{id:5,name:'示例书签',time:1,payload:{mode:'tag',tags:['a']},items:[]}]})}")
        g.reload()
        g.wait_for_timeout(1500)
        g.click(".tb-plus")
        g.click(".tb-cards >> text=收藏的作品")
        g.wait_for_timeout(1000)
        self._ctx(g, ".au-page:not(.tb-off) .au-card", ["移到「参考」", "移除收藏", "复制到导出", "在 Pixiv 打开"])
        g.keyboard.press("Escape")
        g.click(".mk-btn")
        g.wait_for_timeout(300)
        self._ctx(g, ".bm >> nth=0", ["打开", "改名", "删除书签"])


if __name__ == "__main__":
    unittest.main()
