"""「只取这些 ID」、一键停止、启动自动连接。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


class FakeBudget:
    def __init__(self, limit=100):
        self.remaining = limit

    def left(self):
        return self.remaining

    def take(self):
        self.remaining -= 1


class FakeDetailClient:
    refresh_token = "fake"

    def __init__(self, failing=()):
        self.failing = set(failing)
        self.calls = []

    def illust_detail(self, illust_id, budget=None):
        self.calls.append(illust_id)
        if budget is not None:
            budget.take()
        if illust_id in self.failing:
            raise server.PixivError("作品不存在", 404)
        return {
            "id": illust_id,
            "title": f"作品 {illust_id}",
            "type": "illust",
            "page_count": 2,
            "x_restrict": 0,
            "total_bookmarks": 7,
            "tags": [{"name": "タグ"}],
            "user": {"id": 3, "name": "作者", "account": "author"},
            "meta_pages": [
                {"image_urls": {"original": "https://i.pximg.net/a.jpg"}},
                {"image_urls": {"original": "https://i.pximg.net/b.jpg"}},
            ],
        }


class FakeJob:
    def __init__(self, job_id, running=True):
        self.id = job_id
        self.cancel_event = threading.Event()
        self._running = running
        self.logs = []

    def is_running(self):
        return self._running

    def _log(self, level, text):
        self.logs.append((level, text))


class FakeScan:
    def __init__(self, running=True):
        self._running = running
        self.stopped = False

    def is_running(self):
        return self._running

    def stop(self):
        self.stopped = True


class IdsPreviewTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        library_index.close_index()
        self._tmp.cleanup()

    def test_returns_exact_ids_in_order(self):
        client = FakeDetailClient()
        data = server.preview_by_ids(client, {"ids": "111, 222, 333"}, FakeBudget(), [])
        self.assertEqual([item["id"] for item in data["items"]], [111, 222, 333])
        self.assertTrue(data["exhausted"])
        self.assertEqual(data["next_cursor"], "")
        self.assertEqual(client.calls, [111, 222, 333])

    def test_single_failure_does_not_break_others(self):
        client = FakeDetailClient(failing={222})
        warnings = []
        data = server.preview_by_ids(client, {"ids": [111, 222, 333]}, FakeBudget(), warnings)
        self.assertEqual([item["id"] for item in data["items"]], [111, 333])
        self.assertEqual(data["errors"][0]["id"], 222)
        self.assertTrue(any("获取失败" in text for text in warnings))

    def test_requires_ids(self):
        with self.assertRaises(server.PixivError):
            server.preview_by_ids(FakeDetailClient(), {"ids": ""}, FakeBudget(), [])

    def test_budget_limit_stops_early(self):
        data = server.preview_by_ids(
            FakeDetailClient(), {"ids": [1, 2, 3]}, FakeBudget(limit=1), []
        )
        self.assertEqual(len(data["items"]), 1)

    def test_skip_existing_filters_downloaded(self):
        work_dir = os.path.join(server.STATE.output_dir, "作品", "111_作品")
        os.makedirs(work_dir, exist_ok=True)
        with open(os.path.join(work_dir, "111_p00.jpg"), "wb") as handle:
            handle.write(b"x")
        library_index.close_index()
        data = server.preview_by_ids(
            FakeDetailClient(), {"ids": [111, 222], "skip_existing": True}, FakeBudget(), []
        )
        self.assertEqual([item["id"] for item in data["items"]], [222])


class StopAllTest(unittest.TestCase):
    def setUp(self):
        self._old_scan = server.STATE.active_scan
        self._old_jobs = dict(server.STATE.jobs)
        self._old_active = server.STATE.active_job
        server.STATE.jobs = {}
        server.STATE.active_job = None
        server.STATE.active_scan = None

    def tearDown(self):
        server.STATE.active_scan = self._old_scan
        server.STATE.jobs = self._old_jobs
        server.STATE.active_job = self._old_active

    def test_stops_scan_and_jobs(self):
        scan = FakeScan()
        job_a = FakeJob("a")
        job_b = FakeJob("b", running=False)
        server.STATE.active_scan = scan
        server.STATE.jobs = {"a": job_a, "b": job_b}
        server.STATE.active_job = job_a
        result = server.api_stop_all()
        self.assertTrue(scan.stopped)
        self.assertTrue(job_a.cancel_event.is_set())
        self.assertFalse(job_b.cancel_event.is_set(), "已结束的任务不该被再取消一次")
        self.assertIn("scan", result["stopped"])
        self.assertIn("job:a", result["stopped"])
        self.assertEqual(result["count"], 2)

    def test_nothing_running(self):
        result = server.api_stop_all()
        self.assertEqual(result["stopped"], [])
        self.assertEqual(result["count"], 0)


class AutoLoginTest(unittest.TestCase):
    def setUp(self):
        self._old_client = server.STATE.client
        self._old_state = dict(server.STATE.auto_login)

    def tearDown(self):
        server.STATE.client = self._old_client
        server.STATE.auto_login = self._old_state

    def test_success_sets_state(self):
        class Client:
            def login(self, token):
                return {"name": "测试用户", "account": "tester"}

        server.STATE.client = Client()
        server._auto_login_with_saved_key({"refresh_token": "abc"})
        self.assertEqual(server.STATE.auto_login["state"], "ok")
        self.assertIn("测试用户", server.STATE.auto_login["message"])

    def test_failure_sets_state_and_keeps_server_usable(self):
        class Client:
            def login(self, token):
                raise server.PixivError("token 失效", 401)

        server.STATE.client = Client()
        server._auto_login_with_saved_key({"refresh_token": "abc"})
        self.assertEqual(server.STATE.auto_login["state"], "fail")
        self.assertIn("失效", server.STATE.auto_login["message"])

    def test_no_token(self):
        server._auto_login_with_saved_key({})
        self.assertEqual(server.STATE.auto_login["state"], "none")


if __name__ == "__main__":
    unittest.main(verbosity=2)
