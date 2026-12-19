"""server.py 里几个纯函数的行为测试（不启动 HTTP 服务、不联网）。

    python -m unittest discover -s tests -v
"""

import json
import os
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}


class TestRetryDelay(unittest.TestCase):
    """429 的等待时长：服务端说了算，但不能无限等。"""

    def test_backoff_without_header(self):
        self.assertEqual(server.PixivClient._retry_delay(FakeResponse(429), 0), 0.8)
        self.assertEqual(server.PixivClient._retry_delay(FakeResponse(500), 2), 3.2)

    def test_honours_retry_after(self):
        delay = server.PixivClient._retry_delay(FakeResponse(429, {"Retry-After": "5"}), 0)
        self.assertEqual(delay, 5.0)

    def test_retry_after_beats_small_backoff(self):
        """服务端让等 5 秒就等 5 秒，不能因为指数退避只有 0.8 秒就提前打过去。"""
        delay = server.PixivClient._retry_delay(FakeResponse(429, {"Retry-After": "5"}), 0)
        self.assertGreater(delay, 0.8)

    def test_huge_retry_after_gives_up(self):
        """要求等太久就别重试了，让上层把 429 抛给用户。"""
        delay = server.PixivClient._retry_delay(FakeResponse(429, {"Retry-After": "300"}), 0)
        self.assertIsNone(delay)

    def test_garbage_header_falls_back(self):
        delay = server.PixivClient._retry_delay(FakeResponse(429, {"Retry-After": "soon"}), 1)
        self.assertEqual(delay, 1.6)

    def test_negative_header_falls_back(self):
        delay = server.PixivClient._retry_delay(FakeResponse(429, {"Retry-After": "-5"}), 0)
        self.assertEqual(delay, 0.8)

    def test_retryable_errors_are_only_transient(self):
        names = {cls.__name__ for cls in server.PixivClient.RETRYABLE_ERRORS}
        self.assertIn("ConnectionError", names)
        self.assertIn("Timeout", names)
        self.assertNotIn("SSLError", names)
        self.assertNotIn("InvalidURL", names)


class TestAtomicWrite(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_writes_and_reports_success(self):
        path = os.path.join(self.root, "sub", "report.json")
        self.assertTrue(server.ScanJob._atomic_write_text(path, '{"a": 1}'))
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), '{"a": 1}')

    def test_no_tmp_files_left_behind(self):
        path = os.path.join(self.root, "report.json")
        server.ScanJob._atomic_write_text(path, "x")
        leftovers = [name for name in os.listdir(self.root) if name.startswith(".tmp-")]
        self.assertEqual(leftovers, [])

    def test_failure_is_reported_not_swallowed(self):
        """写不进去要返回 False：以前是静默吞掉，前端还以为保存成功了。"""
        blocker = os.path.join(self.root, "blocker")
        with open(blocker, "w", encoding="utf-8") as handle:
            handle.write("i am a file")
        path = os.path.join(blocker, "child", "report.json")
        self.assertFalse(server.ScanJob._atomic_write_text(path, "x"))

    def test_concurrent_writes_do_not_interleave(self):
        """同一个路径被多线程写时，落盘内容必须完整属于其中一份。"""
        path = os.path.join(self.root, "shared.json")
        payloads = [f'{{"writer": {index}, "pad": "{"x" * 500}"}}' for index in range(8)]

        def write(payload):
            server.ScanJob._atomic_write_text(path, payload)

        threads = [threading.Thread(target=write, args=(payload,)) for payload in payloads]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        with open(path, encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn(content, payloads)
        leftovers = [name for name in os.listdir(self.root) if name.startswith(".tmp-")]
        self.assertEqual(leftovers, [])


class TestLimits(unittest.TestCase):
    def test_limits_are_sane(self):
        self.assertGreater(server.MAX_REQUEST_BODY, 1024)
        self.assertLessEqual(server.LIBRARY_THUMB_FALLBACK_MAX, server.LIBRARY_FILE_MAX)
        self.assertIsNotNone(server.Handler.timeout)

    def test_thumb_fallback_rejects_oversized(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "big.jpg")
            with open(path, "wb") as handle:
                handle.write(b"0" * (server.LIBRARY_THUMB_FALLBACK_MAX + 1))
            with self.assertRaises(server.PixivError) as ctx:
                server._thumb_fallback(path)
            self.assertEqual(ctx.exception.status, 413)

    def test_thumb_fallback_returns_small_file(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "small.jpg")
            with open(path, "wb") as handle:
                handle.write(b"abc")
            data, content_type = server._thumb_fallback(path)
            self.assertEqual(data, b"abc")
            self.assertEqual(content_type, "image/jpeg")


class TestScanReportPruning(unittest.TestCase):
    """删作品要同步报告，否则下次扫描还以为"已经扫过了"。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self.root
        self.session = os.path.join(self.root, server.AI_SCAN_DIR_NAME, "20261201-000000_abc")
        os.makedirs(self.session, exist_ok=True)
        self.report = os.path.join(self.session, "report.json")
        payload = {
            "works": [
                {"id": 111, "has_metadata": True},
                {"id": 222, "has_metadata": False},
                {"id": 333, "has_metadata": True},
            ],
            "stats": {"inspected": 3, "hits": 2},
        }
        with open(self.report, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        # 索引把 .library.db 打开着，Windows 上不关掉就删不了临时目录
        library_index.close_index()
        self._tmp.cleanup()

    def _load(self):
        with open(self.report, encoding="utf-8") as handle:
            return json.load(handle)

    def test_removes_deleted_work_and_fixes_stats(self):
        changed = server._prune_scan_reports([111, 333])
        self.assertEqual(changed, 1)
        data = self._load()
        self.assertEqual([work["id"] for work in data["works"]], [222])
        self.assertEqual(data["stats"]["inspected"], 1)
        self.assertEqual(data["stats"]["hits"], 0)

    def test_no_match_leaves_report_untouched(self):
        before = os.path.getmtime(self.report)
        changed = server._prune_scan_reports([999])
        self.assertEqual(changed, 0)
        self.assertEqual(len(self._load()["works"]), 3)
        self.assertEqual(os.path.getmtime(self.report), before)

    def test_empty_input_is_noop(self):
        self.assertEqual(server._prune_scan_reports([]), 0)
        self.assertEqual(server._prune_scan_reports(None), 0)


class TestMaybeSkip(unittest.TestCase):
    """已存在判定：只看页文件够不够，不再要求 info.json。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self.root
        work_dir = os.path.join(self.root, "777_无info")
        os.makedirs(work_dir, exist_ok=True)
        for index in range(3):
            with open(os.path.join(work_dir, f"777_p{index:02d}.jpg"), "wb") as handle:
                handle.write(b"x")

        class FakeJob:
            lock = threading.RLock()
            skip_existing = True
            skipped_works = 0
            _log = staticmethod(lambda *args, **kwargs: None)

        self.job = FakeJob()

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        library_index.close_index()
        self._tmp.cleanup()

    def test_skips_when_pages_complete_even_without_info_json(self):
        item = {"id": 777, "state": "queued", "dir": "", "pages": 0, "pages_done": 0}
        self.assertTrue(server.DownloadJob._maybe_skip(self.job, item, 3))
        self.assertEqual(item["state"], "skipped")

    def test_does_not_skip_when_pages_missing(self):
        item = {"id": 777, "state": "queued", "dir": "", "pages": 0, "pages_done": 0}
        self.assertFalse(server.DownloadJob._maybe_skip(self.job, item, 5))
        self.assertEqual(item["state"], "queued")


class TestUgoira(unittest.TestCase):
    """动图（ugoira）：zip 解析成页、合成 gif、没有页文件也算已存在。"""

    def _illust(self, work_type="ugoira"):
        detail = {"id": 888, "type": work_type}
        if work_type == "ugoira":
            detail["ugoira_meta"] = {
                "originalSrc": "https://i.pximg.net/a.zip",
                "src": "https://i.pximg.net/b.zip",
                "frames": [{"delay": 50}, {"delay": 60}],
            }
        else:
            detail["meta_single_page"] = {"original_image_url": "https://i.pximg.net/c.jpg"}
        return detail

    def test_build_pages_returns_zip_with_delays(self):
        pages = server.build_pages(self._illust())
        self.assertEqual(len(pages), 1)
        self.assertEqual(pages[0]["kind"], "ugoira")
        self.assertTrue(pages[0]["original"].endswith(".zip"))
        self.assertEqual(pages[0]["delays"], [50, 60])

    def test_normal_work_is_unchanged(self):
        pages = server.build_pages(self._illust("illust"))
        self.assertEqual(len(pages), 1)
        self.assertNotIn("kind", pages[0])

    def test_ugoira_counts_as_one_page(self):
        with tempfile.TemporaryDirectory() as root:
            with open(os.path.join(root, "888_ugoira.gif"), "wb") as handle:
                handle.write(b"x")
            self.assertEqual(server.count_page_files(root, 888), 1)
            self.assertTrue(server.ugoira_ready(root, 888))

    def test_convert_ugoira_builds_gif(self):
        import io
        import zipfile

        from PIL import Image

        with tempfile.TemporaryDirectory() as root:
            zip_path = os.path.join(root, "888_ugoira.zip")
            with zipfile.ZipFile(zip_path, "w") as archive:
                for index, color in enumerate(((255, 0, 0), (0, 255, 0))):
                    buffer = io.BytesIO()
                    Image.new("RGB", (8, 8), color).save(buffer, format="PNG")
                    archive.writestr(f"00000{index}.png", buffer.getvalue())

            class FakeJob:
                _log = staticmethod(lambda *args, **kwargs: None)

            item = {"_pages": [{"kind": "ugoira", "delays": [40, 80]}]}
            server.DownloadJob._convert_ugoira(FakeJob(), 888, item, root)
            gif_path = os.path.join(root, "888_ugoira.gif")
            self.assertTrue(os.path.isfile(gif_path))
            with Image.open(gif_path) as gif:
                self.assertEqual(getattr(gif, "n_frames", 1), 2)


class TestRateLimiter(unittest.TestCase):
    """下载限速：0 表示不限，设置后按字节数等待（参考 gallery-dl --limit-rate）。"""

    def test_zero_means_unlimited(self):
        limiter = server.RateLimiter(0)
        self.assertFalse(limiter.enabled)
        started = time.monotonic()
        limiter.consume(10 * 1024 * 1024)
        self.assertLess(time.monotonic() - started, 0.05)

    def test_limit_slows_large_chunk(self):
        limiter = server.RateLimiter(100)          # 100 KB/s
        self.assertTrue(limiter.enabled)
        started = time.monotonic()
        limiter.consume(150 * 1024)                # 1.5 秒的量，允许 0.25 秒突发
        elapsed = time.monotonic() - started
        self.assertGreater(elapsed, 0.5)
        self.assertLess(elapsed, 2.5)

    def test_shared_between_threads(self):
        """并发下载共用同一个限速器：两次 100KB 合计要等 2 秒的量。"""
        limiter = server.RateLimiter(100)
        started = time.monotonic()
        threads = [
            threading.Thread(target=limiter.consume, args=(100 * 1024,))
            for _ in range(2)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertGreater(time.monotonic() - started, 0.8)

    def test_garbage_value_is_unlimited(self):
        limiter = server.RateLimiter("not-a-number")
        self.assertFalse(limiter.enabled)

    def test_settings_clamp(self):
        settings = server.normalize_settings({"download_limit_kbps": -5})
        self.assertEqual(settings["download_limit_kbps"], 0)
        settings = server.normalize_settings({"download_limit_kbps": 999999})
        self.assertEqual(settings["download_limit_kbps"], 102400)


class TestResidueView(unittest.TestCase):
    def test_shared_exposure_description(self):
        result = server.describe_exposure(
            {"png:text:parameters": "Steps: 20"}, ["NovelAI", "parameters"], 2,
        )
        self.assertEqual(result["level"], "高")
        self.assertEqual(result["field_count"], 1)
        self.assertEqual(result["files"], 2)
        self.assertIn("提示词", result["summary"])

    def test_illust_detail_raw_keeps_wrapper(self):
        class FakeClient:
            refresh_token = "fake"

            def ensure_token(self):
                return None

            def illust_detail_raw(self, illust_id, budget=None):
                return {"illust": {"id": illust_id, "title": "raw"}}

        old_client = server.STATE.client
        try:
            server.STATE.client = FakeClient()
            data = server.api_illust_raw("123")
        finally:
            server.STATE.client = old_client
        self.assertTrue(data["ok"])
        self.assertEqual(data["data"]["illust"]["id"], 123)


if __name__ == "__main__":
    unittest.main(verbosity=2)
