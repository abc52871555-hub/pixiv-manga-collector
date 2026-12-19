import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server, dlq


class MemoTests(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        p = mock.patch.object(server.STATE, "output_dir", self.root); p.start(); self.addCleanup(p.stop)

    def test_memory_keeps_full_check(self):
        dlq.remember(server, {101: False}, 0)
        dlq.remember(server, {102: True}, 1)
        dlq.remember(server, {102: False}, 0)  # 快速检查不能覆盖完整检查的结论
        got = dlq.recall(server, [101, 102, 103])
        self.assertEqual(got, {"101": [0, 0], "102": [1, 1]})

    def test_export_is_flat_and_idempotent(self):
        folder = os.path.join(self.root, "a")
        os.makedirs(folder)
        open(os.path.join(folder, "555_p0.png"), "wb").write(b"x" * 10)
        with mock.patch.object(server, "find_work_dir", lambda i: folder if i == 555 else None):
            first = dlq.export(server, [555, 556])
            second = dlq.export(server, [555])
        self.assertEqual((first["copied"], first["missing"], second["copied"], second["skipped"]), (1, [556], 0, 1))
        self.assertTrue(os.path.exists(os.path.join(self.root, "导出", "555_p0.png")))

    def test_download_gate_skips_duplicates(self):
        with mock.patch.object(server.STATE, "jobs", {}), mock.patch.object(server.DownloadJob, "run", lambda j: j.cancel_event.wait(3)), \
                mock.patch.object(server, "scan_downloaded_ids", lambda: {7}), mock.patch.object(server.STATE.client, "refresh_token", "x", create=True):
            items = [{"id": i, "title": "t", "page_count": 1} for i in (5, 6, 7)]
            a = server.api_download({"items": items[:1]})
            b = server.api_download({"items": items})
            self.assertEqual((a["new"], b["new"], b["queued"], b["already"]), (1, 1, 1, 1))
            dlq.stop_all(server)


if __name__ == "__main__":
    unittest.main()
