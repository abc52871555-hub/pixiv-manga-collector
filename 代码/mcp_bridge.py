#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MCP stdio → 本程序 Streamable HTTP 的极薄桥接。

给只支持 stdio（命令）的 MCP 客户端用：
    python mcp_bridge.py --url http://127.0.0.1:8765/mcp --token <MCP Token>

日志只能写 stderr；stdout 只写 JSON-RPC 消息。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def _default_token():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "输出", ".ui", "mcp.json")
    try:
        with open(path, encoding="utf-8") as handle:
            return str(json.load(handle).get("token") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def _write(message):
    sys.stdout.buffer.write(json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


def _error(message, text, code=-32603):
    request_id = message.get("id") if isinstance(message, dict) else None
    _write({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": text}})


def main():
    parser = argparse.ArgumentParser(description="Pixiv MCP stdio 桥接")
    parser.add_argument("--url", default="http://127.0.0.1:8765/mcp")
    parser.add_argument("--token", default="")
    args = parser.parse_args()
    token = (args.token or _default_token()).strip()

    for raw in sys.stdin.buffer:
        line = raw.strip()
        if not line:
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            _write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"解析失败：{exc}"}})
            continue
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": "Bearer " + token,
        }
        request = urllib.request.Request(args.url, data=line, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                body = response.read()
                if body.strip():
                    sys.stdout.buffer.write(body.strip() + b"\n")
                    sys.stdout.buffer.flush()
        except urllib.error.HTTPError as exc:
            body = exc.read()
            if body.strip():
                try:
                    json.loads(body.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    _error(message, f"HTTP {exc.code}：{body[:500]!r}")
                else:
                    sys.stdout.buffer.write(body.strip() + b"\n")
                    sys.stdout.buffer.flush()
            else:
                _error(message, f"HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            _error(message, f"无法连接本机 Pixiv 程序：{exc}")


if __name__ == "__main__":
    main()
