"""逛逛：排行榜 / 新作 / 关注 的翻页与作品详情（参考 pixez / Pixiv-Shaft 的首页）。

    python -m unittest discover -s tests -v
"""

import os
import sys
import tempfile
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


def make_illusts(start, count):
    return [{
        "id": start + offset,
        "title": f"作品 {start + offset}",
        "type": "illust",
        "page_count": 1,
        "x_restrict": 0,
        "total_bookmarks": 10,
        "create_date": "2026-01-01T00:00:00+09:00",
        "tags": ["タグ"],
        "user": {"id": 7, "name": "作者", "account": "author"},
        "image_urls": {"large": "https://example.invalid/a.jpg"},
    } for offset in range(count)]


class FakeBrowseClient:
    refresh_token = "fake-token"

    def __init__(self, total_pages=3, per_page=30):
        self.total_pages = total_pages
        self.per_page = per_page
        self.calls = []

    def illust_ranking(self, mode="day", offset=0, budget=None):
        self.calls.append(("ranking", mode, offset))
        page = offset // self.per_page + 1
        if page > self.total_pages:
            return {"illusts": []}
        return {"illusts": make_illusts(800000 + offset, self.per_page)}

    def illust_new(self, max_illust_id=None, budget=None):
        self.calls.append(("new", max_illust_id))
        if max_illust_id is None or max_illust_id > 900100:
            return {"illusts": make_illusts(900100, self.per_page)}
        return {"illusts": []}

    def illust_follow(self, offset=0, budget=None):
        self.calls.append(("follow", offset))
        if offset >= self.per_page:
            return {"illusts": []}
        return {"illusts": make_illusts(950000, self.per_page)}

    def trending_tags(self, budget=None):
        return {"trend_tags": [
            {"tag": "原神", "translated_name": "Genshin", "illust": {"id": 1, "image_urls": {"square_medium": "https://x/s.jpg"}}},
            {"tag": "女の子"},
        ]}

    def illust_detail(self, illust_id, budget=None):
        return {
            "id": illust_id,
            "title": "详情",
            "type": "illust",
            "page_count": 2,
            "x_restrict": 0,
            "total_bookmarks": 42,
            "tags": [{"name": "タグ"}],
            "user": {"id": 7, "name": "作者", "account": "author"},
            "meta_pages": [
                {"image_urls": {"original": "https://i.pximg.net/p0.jpg"}},
                {"image_urls": {"original": "https://i.pximg.net/p1.jpg"}},
            ],
        }

    def illust_recommended(self, page_url=None, offset=0, budget=None):
        self.calls.append(("recommended", offset, bool(page_url)))
        if page_url and "page=2" in str(page_url):
            return {"illusts": [], "next_url": None}
        return {
            "illusts": make_illusts(960000, self.per_page),
            "next_url": "https://app-api.pixiv.net/v1/illust/recommended?page=2",
        }

    def user_recommended(self, page_url=None, offset=0, budget=None):
        self.calls.append(("users", offset, bool(page_url)))
        users = [{
            "user": {
                "id": 1000 + offset + index,
                "name": f"画师{offset + index}",
                "account": f"artist{offset + index}",
                "profile_image_urls": {"medium": "https://i.pximg.net/u.jpg"},
            },
            "illusts": [{"id": 1, "image_urls": {"square_medium": "https://i.pximg.net/s.jpg"}}],
        } for index in range(5)]
        return {"user_previews": users, "next_url": None}

    def user_following(self, user_id, offset=0, budget=None):
        self.calls.append(("following", user_id, offset))
        users = [{
            "user": {
                "id": 2000 + offset + index,
                "name": f"关注画师{offset + index}",
                "account": f"follow{offset + index}",
                "profile_image_urls": {"medium": "https://i.pximg.net/u.jpg"},
            },
            "illusts": [{"id": 1, "image_urls": {"square_medium": "https://i.pximg.net/s.jpg"}}],
        } for index in range(5)]
        return {"user_previews": users, "next_url": None}

    def search_illust(self, word, sort="date_desc", budget=None, page_url=None):
        self.calls.append(("tag", word, bool(page_url)))
        if word not in ("AI生成", "AIイラスト"):
            return {"illusts": make_illusts(970000, 10), "next_url": None}
        # AI 标签流：每个标签两页，作品带 AI 标记（或混入一条非 AI 用来验证过滤）
        offset = 1 if page_url else 0
        base = {"AI生成": 980000, "AIイラスト": 985000}[word]
        illusts = make_illusts(base + offset * 10, 10)
        if not page_url:
            illusts.append({
                "id": base + 99,
                "title": "非 AI 作品",
                "type": "illust",
                "page_count": 1,
                "x_restrict": 0,
                "total_bookmarks": 1,
                "tags": ["風景"],
                "user": {"id": 7, "name": "作者"},
                "image_urls": {"large": "https://example.invalid/b.jpg"},
            })
        for illust in illusts:
            if "非 AI" not in illust["title"]:
                illust["tags"] = ["AI生成"]
                illust["illust_ai_type"] = 2
        next_url = None if offset else f"https://app-api.pixiv.net/v1/search/illust?page=2&word={word}"
        return {"illusts": illusts, "next_url": next_url}


class FollowPagedClient(FakeBrowseClient):
    """关注流带 next_url 的假客户端：第二页必须顺着 next_url 取。"""

    def illust_follow(self, offset=0, budget=None):
        self.calls.append(("follow", offset))
        return {
            "illusts": make_illusts(950000, 5),
            "next_url": "https://app-api.pixiv.net/v2/illust/follow?restrict=public&offset=30",
        }

    def api_get(self, url, params=None, budget=None):
        self.calls.append(("follow_page", url))
        return {"illusts": make_illusts(951000, 5), "next_url": None}


class BrowseTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old_output = server.STATE.output_dir
        self._old_client = server.STATE.client
        server.STATE.output_dir = self._tmp.name
        library_index.close_index()
        library_index.index(self._tmp.name, db_path=os.path.join(self._tmp.name, "t.db"))
        self.client = FakeBrowseClient()
        server.STATE.client = self.client
        self.client.user = {"id": 777, "name": "测试账号"}
        server._TRENDING_CACHE["at"] = 0
        server._TRENDING_CACHE["items"] = []

    def tearDown(self):
        server.STATE.client = self._old_client
        server.STATE.output_dir = self._old_output
        library_index.close_index()
        server._TRENDING_CACHE["at"] = 0
        server._TRENDING_CACHE["items"] = []
        self._tmp.cleanup()

    def _call(self, **overrides):
        payload = {"source": "ranking", "limit": 20, "pages": 2, "work_type": "all"}
        payload.update(overrides)
        warnings = []
        return server.preview_by_browse(self.client, payload, FakeBudget(), warnings), warnings

    def test_ranking_first_batch_is_limited(self):
        data, _warnings = self._call()
        self.assertEqual(data["mode"], "browse")
        self.assertEqual(data["source"], "ranking")
        self.assertEqual(len(data["items"]), 20)
        self.assertFalse(data["exhausted"])

    def test_following_artists(self):
        data, _warnings = self._call(source="following", limit=20)
        self.assertEqual(data["mode"], "browse")
        self.assertGreaterEqual(len(data["users"]), 5)
        self.assertEqual(data["users"][0]["id"], 2000)
        self.assertTrue(any(call[0] == "following" and call[1] == 777 for call in self.client.calls))

    def test_follow_uses_next_url(self):
        client = FollowPagedClient()
        server.STATE.client = client
        first = server.preview_by_browse(
            client, {"source": "follow", "limit": 5, "pages": 1, "work_type": "all"}, FakeBudget(), []
        )
        self.assertEqual(first["items"][0]["id"], 950000)
        self.assertTrue(first["next_cursor"])
        second = server.preview_by_browse(
            client,
            {"source": "follow", "limit": 5, "pages": 1, "work_type": "all", "cursor": first["next_cursor"]},
            FakeBudget(),
            [],
        )
        self.assertEqual(second["items"][0]["id"], 951000)
        self.assertTrue(any(call[0] == "follow_page" for call in client.calls))

    def test_ranking_drains_every_page(self):
        seen = []
        cursor = ""
        for _ in range(20):
            data, _warnings = self._call(cursor=cursor)
            seen.extend(item["id"] for item in data["items"])
            if data["exhausted"]:
                break
            cursor = data["next_cursor"]
        self.assertEqual(len(seen), len(set(seen)), "批次之间出现重复作品")
        self.assertEqual(len(seen), 90, f"榜单作品丢失：只拿到 {len(seen)} 个")

    def test_ranking_mode_is_passed_through(self):
        self._call(ranking_mode="week")
        self.assertTrue(any(call[1] == "week" for call in self.client.calls if call[0] == "ranking"))

    def test_ranking_modes_match_pixiv_names(self):
        """新人/原创的接口名是 week_rookie / week_original，写成 rookie 会 400。"""
        base_modes = ("day", "week", "month", "week_rookie", "week_original")
        for mode in base_modes:
            self.assertIn(mode, server.RANKING_MODES)
        # 后面追加的 R-18 榜单也必须是真的接口名
        for mode in ("day_r18", "week_r18", "day_male_r18", "day_female_r18"):
            self.assertIn(mode, server.RANKING_MODES)
        for mode in ("week_rookie", "week_original"):
            self.client.calls.clear()
            self._call(ranking_mode=mode)
            passed = [call[1] for call in self.client.calls if call[0] == "ranking"]
            self.assertIn(mode, passed, f"{mode} 没有原样传给 Pixiv")

    def test_unknown_ranking_mode_falls_back_to_day(self):
        self.client.calls.clear()
        self._call(ranking_mode="not-a-mode")
        passed = [call[1] for call in self.client.calls if call[0] == "ranking"]
        self.assertIn("day", passed)

    def test_new_uses_max_illust_id(self):
        data, _warnings = self._call(source="new", pages=1)
        self.assertEqual(data["source"], "new")
        self.assertTrue(self.client.calls[0][0] == "new")
        self.assertEqual(len(data["items"]), 20)

    def test_follow_stops_when_page_empty(self):
        seen = []
        cursor = ""
        for _ in range(10):
            data, _warnings = self._call(source="follow", cursor=cursor)
            seen.extend(item["id"] for item in data["items"])
            if data["exhausted"]:
                break
            cursor = data["next_cursor"]
        self.assertEqual(len(seen), 30)
        self.assertTrue(data["exhausted"])

    def test_recommended_source_uses_next_url(self):
        data, _warnings = self._call(source="recommended")
        self.assertEqual(data["source"], "recommended")
        self.assertEqual(len(data["items"]), 20)
        self.assertTrue(any(call[0] == "recommended" for call in self.client.calls))
        # 第二页靠 next_url 走
        self.client.calls.clear()
        self._call(source="recommended", cursor=data["next_cursor"])
        self._call(source="recommended")

    def test_users_source_returns_artist_cards(self):
        data, _warnings = self._call(source="users")
        self.assertEqual(data["source"], "users")
        self.assertEqual(data["items"], [])
        self.assertTrue(data["users"])
        first = data["users"][0]
        self.assertGreater(first["id"], 0)
        self.assertTrue(first["name"])
        self.assertTrue(first["thumb"].startswith("/api/thumb?u="))

    def test_tag_source_requires_tag(self):
        data, _warnings = self._call(source="tag", tag="")
        self.assertEqual(data["source"], "recommended")   # 没填标签就退回推荐
        data2, _warnings = self._call(source="tag", tag="原神")
        self.assertEqual(data2["source"], "tag")
        self.assertEqual(data2["tag"], "原神")
        self.assertTrue(any(call[0] == "tag" and call[1] == "原神" for call in self.client.calls))

    def test_ai_tag_source_keeps_only_ai_works(self):
        data, _warnings = self._call(source="ai_tag")
        self.assertEqual(data["source"], "ai_tag")
        self.assertTrue(data["items"])
        for item in data["items"]:
            self.assertTrue(item["is_ai"], f"{item['id']} 不是 AI 作品却出现在 AI 标签流里")

    def test_ai_tag_paginates_through_two_tags(self):
        seen = []
        cursor = ""
        for _ in range(6):
            data, _warnings = self._call(source="ai_tag", cursor=cursor)
            seen.extend(item["id"] for item in data["items"])
            if data["exhausted"]:
                break
            cursor = data["next_cursor"]
        self.assertTrue(data["exhausted"])
        self.assertEqual(len(seen), len(set(seen)), "分页出现重复作品")
        # 两个 AI 标签各自贡献一批
        words = [call[1] for call in self.client.calls if call[0] == "tag"]
        self.assertGreaterEqual(len(set(words)), 2)

    def test_downloads_go_to_works_folder(self):
        job = server.DownloadJob("t", [{"id": 1, "title": "x"}])
        self.assertEqual(
            os.path.basename(job.output_dir),
            "作品",
            "下载应该直接落到 <输出>/作品，而不是输出根目录",
        )
        self.assertEqual(
            os.path.dirname(os.path.abspath(job.output_dir)),
            os.path.abspath(server.STATE.output_dir),
        )

    def test_filters_apply(self):
        data, _warnings = self._call(min_bookmarks=99999)
        self.assertEqual(data["items"], [])

    def test_bad_cursor_restarts(self):
        data, warnings = self._call(cursor="state:not-base64!!")
        self.assertEqual(len(data["items"]), 20)
        self.assertTrue(any("失效" in text for text in warnings))

    def test_trending_tags_are_normalized(self):
        result = server.api_trending_tags(force=True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["tags"][0]["tag"], "原神")
        self.assertEqual(result["tags"][0]["translated"], "Genshin")
        self.assertTrue(result["tags"][0]["thumb"])

    def test_peek_returns_pages_through_proxy(self):
        result = server.api_illust_peek(123456)
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["pages"]), 2)
        self.assertTrue(result["pages"][0]["thumb"].startswith("/api/thumb?u="))
        self.assertEqual(result["item"]["id"], 123456)
        self.assertEqual(result["author"]["name"], "作者")

    def test_peek_rejects_bad_id(self):
        with self.assertRaises(server.PixivError):
            server.api_illust_peek(0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
