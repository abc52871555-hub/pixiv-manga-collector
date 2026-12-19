import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server, dlq


class QueueTests(unittest.TestCase):
    def test_parallel_limit_and_pause(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(server.STATE, "output_dir", root), \
                mock.patch.object(server.STATE, "jobs", {}), \
                mock.patch.object(server.DownloadJob, "run", lambda job: job.cancel_event.wait(5)):
            for i in "abc":
                dlq.make(server, i, [{"id": 1}], {})
            rows = {r["id"]: r["state"] for r in dlq.api(server, {})["jobs"]}
            self.assertEqual(sorted(rows.values()), ["queued", "running", "running"])
            rows = {r["id"]: r["state"] for r in dlq.api(server, {"action": "pause", "id": "c"})["jobs"]}
            self.assertEqual(rows["c"], "paused")
            dlq.stop_all(server)
            time.sleep(0.2)
