import os, sys, tempfile, unittest, zlib
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import server


class ScanFlowTests(unittest.TestCase):
    def test_config_accepts_new_options(self):
        cfg = server.normalize_scan_config({"mode": "tag", "tags": ["a"], "hits_goal": 3, "keep_misses": False})
        self.assertEqual((cfg["hits_goal"], cfg["keep_misses"], cfg["full_hits"]), (3, False, True))

    def test_goal_stops_scan(self):
        job = server.ScanJob("t", {"hits_goal": 2, "max_inspect": 9})
        self.assertFalse(job._goal_reached())
        job.hits_total = 2
        self.assertTrue(job._goal_reached())

    def test_drop_misses_only_removes_misses_inside_batch(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(server.STATE, "output_dir", root), \
                mock.patch.object(server, "_forget_work_dir"):
            for rel in ("batch/1", "batch/2", "other/3"):
                os.makedirs(os.path.join(root, rel))
            records = [{"id": 1, "dir": "batch/1", "has_metadata": False},
                       {"id": 2, "dir": "batch/2", "has_metadata": True},
                       {"id": 3, "dir": "other/3", "has_metadata": False}]
            server.ScanJob("t", {})._drop_misses(records, os.path.join(root, "batch"))
            self.assertEqual([os.path.isdir(os.path.join(root, r)) for r in ("batch/1", "batch/2", "other/3")],
                             [False, True, True])


if __name__ == "__main__":
    unittest.main()


class BatchTests(unittest.TestCase):
    def test_full_download_lands_in_same_dir_and_misses_are_removed(self):
        def fake_run(job):
            self.assertFalse(job.classify)
            for work in job._items:
                folder = server.DownloadJob._work_dir(job, work) if hasattr(server.DownloadJob, "_work_dir") else None
                folder = folder or os.path.join(job.output_dir, str(work["id"]))
                os.makedirs(folder, exist_ok=True)
                for page in range(job.pages_limit or 3):
                    open(os.path.join(folder, f"{work['id']}_p{page}.png"), "wb").close()
                work.update(state="done", dir=folder)
            job.done_works = len(job._items)

        with tempfile.TemporaryDirectory() as root, mock.patch.object(server.STATE, "output_dir", root), \
                mock.patch.object(server.DownloadJob, "run", fake_run), \
                mock.patch.object(server, "_forget_work_dir"), \
                mock.patch.object(server, "_inspect_image",
                                  lambda path: {"ok": True, "has_ai_markers": os.path.basename(path).startswith("1_")}):
            job = server.ScanJob("t", {"keep_misses": False, "full_hits": True})
            job.session_dir = os.path.join(root, "s")
            job.report_path = os.path.join(job.session_dir, "report.json")
            job._run_batch([{"id": 1, "title": "hit"}, {"id": 2, "title": "miss"}])
            hit = os.path.join(job.session_dir, "命中作品", "1")
            self.assertEqual(len([n for n in os.listdir(hit) if n.endswith(".png")]), 3)
            self.assertFalse(os.path.exists(os.path.join(job.session_dir, "batch_001", "2")))


class FamilyTests(unittest.TestCase):
    def check(self, text, family):
        self.assertEqual(server.detect_model_family({"parameters": text})[0], family, text)

    def test_families(self):
        self.check('1girl, Steps: 30, Model hash: ab12, Model: waiIllustriousSDXL_v14, Version: x', "sdxl")
        self.check('{"inputs":{"unet_name":"anima-base-v1.0.safetensors"}}', "anima")
        self.check('{"inputs":{"ckpt_name":"animagineXL40.safetensors"}}', "sdxl")
        self.check('ponytail, sdxl style, Steps: 20, Model: somethingElse', "unknown")


class HeadOnlyTests(unittest.TestCase):
    def test_reads_parameters_from_file_head(self):
        def chunk(kind, body):
            return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")
        text = b"parameters\x001girl\nNegative prompt: x\nSteps: 20, Sampler: Euler, CFG scale: 5, Seed: 1, Model: illustriousXL"
        head = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", bytes(13)) + chunk(b"tEXt", text)
                + (999999).to_bytes(4, "big") + b"IDAT" + bytes(100))
        result = server._inspect_bytes(server._png_text_only(head), ".png")
        self.assertTrue(result["has_ai_markers"], result)
        self.assertIsNone(server._png_text_only(head[:40]))


class SummaryTests(unittest.TestCase):
    def test_comfy_graph_is_summarized(self):
        import json, metadata_inspect as mi
        graph = {"1": {"inputs": {"ckpt_name": "m.safetensors"}, "class_type": "CheckpointLoaderSimple"},
                 "2": {"inputs": {"text": "1girl, sky"}, "class_type": "CLIPTextEncode"},
                 "3": {"inputs": {"text": "lowres"}, "class_type": "CLIPTextEncode"},
                 "4": {"inputs": {"width": 832, "height": 1216}, "class_type": "EmptyLatentImage"},
                 "5": {"inputs": {"seed": 7, "steps": 20, "cfg": 5, "sampler_name": "euler", "scheduler": "normal", "positive": ["2", 0], "negative": ["3", 0]}, "class_type": "KSampler"}}
        out = mi.summarize_params({"prompt": json.dumps(graph)})
        self.assertEqual((out["positive"], out["negative"], out["model"], out["size"], out["steps"]), ("1girl, sky", "lowres", "m.safetensors", "832x1216", "20"))
