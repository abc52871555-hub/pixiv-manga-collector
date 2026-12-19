"""MCP 接入：Token、开关、握手、工具列表和工具调用。"""

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mcp_http  # noqa: E402
import server  # noqa: E402


class McpTest(unittest.TestCase):
    def setUp(self):
        self._old_output = server.STATE.output_dir
        self.tmp = tempfile.TemporaryDirectory()
        server.STATE.output_dir = self.tmp.name
        self.info = mcp_http.info(server, 8765)
        self.token = self.info["token"]
        self.headers = {"Host": "127.0.0.1:8765", "Authorization": "Bearer " + self.token}

    def tearDown(self):
        server.STATE.output_dir = self._old_output
        self.tmp.cleanup()

    def rpc(self, method, params=None, request_id=1, headers=None, port=8765):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if request_id is not None:
            message["id"] = request_id
        return mcp_http.handle_message(server, message, headers or self.headers, {}, port)

    def test_disabled_then_enabled(self):
        self.assertFalse(self.info["enabled"])
        status, body = self.rpc("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(status, 403)
        self.assertIn("未开启", body["error"]["message"])
        self.assertTrue(mcp_http.set_enabled(server, {"enabled": True}, 8765)["enabled"])
        status, body = self.rpc("initialize", {"protocolVersion": "2025-06-18"})
        self.assertEqual(status, 200)
        self.assertEqual(body["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(body["result"]["serverInfo"]["name"], "pixiv-local")

    def test_bad_token_and_notification(self):
        mcp_http.set_enabled(server, {"enabled": True})
        bad = {"Host": "127.0.0.1:8765", "Authorization": "Bearer nope"}
        self.assertEqual(self.rpc("initialize", {}, headers=bad)[0], 401)
        status, body = self.rpc("notifications/initialized", {}, request_id=None)
        self.assertEqual(status, 202)
        self.assertIsNone(body)

    def test_tools_list(self):
        mcp_http.set_enabled(server, {"enabled": True})
        status, body = self.rpc("tools/list", {})
        self.assertEqual(status, 200)
        names = [tool["name"] for tool in body["result"]["tools"]]
        self.assertEqual(names, ["pixiv"])
        schema = body["result"]["tools"][0]["inputSchema"]
        self.assertIn("action", schema["properties"])

    def test_help_is_on_demand(self):
        mcp_http.set_enabled(server, {"enabled": True})
        status, body = self.rpc("tools/call", {"name": "pixiv", "arguments": {"action": "help", "args": {"topic": "search"}}})
        self.assertEqual(status, 200)
        detail = json.loads(body["result"]["content"][0]["text"])
        self.assertEqual(detail["action"], "search")
        self.assertIn("tags", detail["args"]["properties"])

    def test_search_tool_calls_preview(self):
        mcp_http.set_enabled(server, {"enabled": True})
        fake = {"ok": True, "mode": "tag", "items": [{"id": 1, "title": "测试图", "author": {"name": "a"}, "tags": ["x"], "bookmarks": 99}],
                "seed": {}, "stats": {}, "warnings": [], "errors": [], "next_cursor": "", "exhausted": True}
        with mock.patch.object(server, "do_preview", return_value=fake) as preview:
            status, body = self.rpc("tools/call", {"name": "pixiv", "arguments": {"action": "search", "args": {"tags": ["風景"], "limit": 3}}})
        self.assertEqual(status, 200)
        self.assertFalse(body["result"]["isError"])
        payload = json.loads(body["result"]["content"][0]["text"])
        self.assertEqual(payload["items"][0]["title"], "测试图")
        self.assertNotIn("tags", payload["items"][0])
        self.assertEqual(preview.call_args.args[0]["mode"], "tag")
        self.assertEqual(preview.call_args.args[0]["limit"], 3)

    def test_download_tool_queues_ids(self):
        mcp_http.set_enabled(server, {"enabled": True})
        with mock.patch.object(server, "api_download", return_value={"ok": True, "job_id": "abc", "new": 1}) as dl:
            status, body = self.rpc("tools/call", {"name": "pixiv", "arguments": {"action": "download", "args": {"ids": [123], "pages_limit": 2}}})
        self.assertEqual(status, 200)
        self.assertFalse(body["result"]["isError"])
        self.assertEqual(dl.call_args.args[0]["ids"], [123])
        self.assertEqual(dl.call_args.args[0]["pages_limit"], 2)


if __name__ == "__main__":
    unittest.main()
