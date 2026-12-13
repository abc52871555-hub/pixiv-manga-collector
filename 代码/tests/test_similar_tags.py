"""合并「按标签 / 按作品找相似」：手动标签参与相似度权重。"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import library_index  # noqa: E402
import server  # noqa: E402


def make_illust(work_id, tags):
    return {
        "id": work_id,
        "title": f"作品 {work_id}",
        "type": "illust",
        "page_count": 1,
        "x_restrict": 0,
        "total_bookmarks": 100,
        "tags": [{"name": name} for name in tags],
        "user": {"id": 7, "name": "作者", "account": "author"},
        "image_urls": {"large": "https://example.invalid/a.jpg"},
    }


class Budget:
    def left(self):
        return 50

    def take(self):
        pass


class SimilarClient:
    def __init__(self):
        self.words = []

    def illust_detail(self, work_id, budget=None):
        return make_illust(int(work_id), ["seedtag", "風景"])

    def illust_related(self, work_id, budget=None):
        return {"illusts": []}

    def search_illust(self, word, sort=None, budget=None, page_url=None):
        self.words.append(word)
        return {"illusts": [make_illust(900 + len(self.words), ["manual"])]}


class SimilarTagMergeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))
        self.client = SimilarClient()

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        library_index.close_index()
        self._tmp.cleanup()

    def test_manual_tag_is_searched(self):
        data = server.preview_by_similar(self.client, {
            "ids": [1],
            "tags": ["manual"],
            "include_related": False,
            "seed_tag_limit": 6,
            "limit": 20,
        }, Budget(), [])
        self.assertTrue(any("manual" in word for word in self.client.words), self.client.words)
        self.assertTrue(data["items"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
