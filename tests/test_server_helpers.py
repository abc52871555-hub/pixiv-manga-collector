"""server.py 里几个纯函数的行为测试（不启动 HTTP 服务、不联网）。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
