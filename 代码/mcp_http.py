"""MCP（Model Context Protocol）接入：Streamable HTTP + 本程序工具。

只使用标准库；由 server.py 的 /mcp 端点调用。MCP Token 与网页用的
api_token 分开保存，重启后不变，可在「设置 → MCP 接入」重新生成。
"""
from __future__ import annotations

import json
import os
import secrets
import threading
import urllib.parse

_LOCK = threading.RLock()
_SERVER_NAME = "pixiv-local"
_DEFAULT_PROTOCOL = "2025-06-18"


def _config_path(S):
    return os.path.join(S.STATE.output_dir, ".ui", "mcp.json")


def _fresh_config():
    return {"enabled": False, "token": secrets.token_urlsafe(24)}


def _write_config(S, cfg):
    path = _config_path(S)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(cfg, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_config(S):
    with _LOCK:
        try:
            with open(_config_path(S), encoding="utf-8") as handle:
                raw = json.load(handle)
            token = str(raw.get("token") or "").strip() if isinstance(raw, dict) else ""
            if token:
                return {"enabled": bool(raw.get("enabled")), "token": token}
        except (OSError, ValueError):
            pass
        cfg = _fresh_config()
        _write_config(S, cfg)
        return cfg


def info(S, port=8765):
    cfg = load_config(S)
    base = f"http://127.0.0.1:{int(port)}/mcp"
    token = cfg["token"]
    return {
        "ok": True,
        "enabled": bool(cfg["enabled"]),
        "token": token,
        "url": base,
        "url_with_token": base + "?k=" + urllib.parse.quote(token, safe=""),
        "bridge": os.path.join(S.BASE_DIR, "mcp_bridge.py"),
        "server_name": _SERVER_NAME,
        "version": S.APP_VERSION,
        "tools": [tool["name"] for tool in _tools()],
    }


def set_enabled(S, payload, port=8765):
    with _LOCK:
        cfg = load_config(S)
        cfg["enabled"] = bool(payload.get("enabled")) if isinstance(payload, dict) else False
        _write_config(S, cfg)
    return info(S, port)


def rotate_token(S, payload=None, port=8765):
    with _LOCK:
        cfg = load_config(S)
        cfg["token"] = secrets.token_urlsafe(24)
        _write_config(S, cfg)
    return info(S, port)


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _token_from_request(headers, query):
    auth = (headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    for name in ("X-MCP-Token", "X-API-Token"):
        value = (headers.get(name) or "").strip()
        if value:
            return value
    return ((query or {}).get("k") or [""])[0].strip()


def handle_message(S, message, headers, query, port=8765):
    """处理一条 JSON-RPC 消息，返回 (HTTP 状态码, 响应对象或 None)。"""
    request_id = message.get("id") if isinstance(message, dict) else None
    port = int(port)
    host = (headers.get("Host") or "").strip().lower()
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
    if host and host not in allowed_hosts:
        return 403, _error(request_id, -32000, "只允许本机访问 MCP")

    cfg = load_config(S)
    if not cfg["enabled"]:
        return 403, _error(request_id, -32002, "MCP 接入未开启，请到程序「设置 → MCP 接入」中打开")
    token = _token_from_request(headers, query)
    if not token or not secrets.compare_digest(token, cfg["token"]):
        return 401, _error(request_id, -32001, "MCP Token 无效")

    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return 400, _error(request_id, -32600, "无效的 JSON-RPC 请求")
    if "id" not in message:
        return 202, None  # 通知，不需要响应体

    method = message["method"]
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    if method == "initialize":
        requested = str(params.get("protocolVersion") or "").strip()
        return 200, {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": requested or _DEFAULT_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": _SERVER_NAME, "version": S.APP_VERSION},
                "instructions": "只有一个 pixiv 工具。先用 action=help 查看 action 与参数；search/browse 只返回精简列表，detail 才返回完整详情。",
            },
        }
    if method == "ping":
        return 200, {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return 200, {"jsonrpc": "2.0", "id": request_id, "result": {"tools": _tools()}}
    if method == "resources/list":
        return 200, {"jsonrpc": "2.0", "id": request_id, "result": {"resources": []}}
    if method == "resources/templates/list":
        return 200, {"jsonrpc": "2.0", "id": request_id, "result": {"resourceTemplates": []}}
    if method == "prompts/list":
        return 200, {"jsonrpc": "2.0", "id": request_id, "result": {"prompts": []}}
    if method == "tools/call":
        name = str(params.get("name") or "")
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        if name != "pixiv":
            return 200, _error(request_id, -32602, f"未知的 MCP 工具：{name}")
        try:
            result = _call_pixiv(S, arguments)
            text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
            return 200, {"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": text}],
                "isError": False,
            }}
        except Exception as exc:  # noqa: BLE001 - 工具错误要返回给 AI，而不是断掉 MCP 连接
            message_text = getattr(exc, "message", "") or str(exc)
            return 200, {"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": f"错误：{message_text}"}],
                "isError": True,
            }}
    return 200, _error(request_id, -32601, f"不支持的 MCP 方法：{method}")


# ---------------------------------------------------------------------------
# 工具定义与实现

def _obj_any(description):
    return {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "string"}], "description": description}


def _tool_specs():
    return [
        {
            "name": "pixiv_status",
            "description": "查看本程序账号连接状态、下载队列和本机收藏数量。",
            "inputSchema": {"type": "object", "properties": {}},
            "annotations": {"readOnlyHint": True},
        },
        {
            "name": "pixiv_search",
            "description": "按标签/关键词搜索 Pixiv 作品；多个标签取交集。返回作品摘要与下一页 cursor。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "tags": _obj_any("一个或多个标签/关键词；多个取交集"),
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20, "description": "返回作品数"},
                    "pages": {"type": "integer", "minimum": 1, "maximum": 10, "default": 1, "description": "抓取的 Pixiv 搜索页数，越大越慢"},
                    "sort": {"type": "string", "enum": ["date", "popular"], "default": "date", "description": "date 最新 / popular 热门"},
                    "work_type": {"type": "string", "enum": ["all", "illust", "manga"], "default": "all"},
                    "r18": {"type": "boolean", "default": False, "description": "是否允许 R-18 作品"},
                    "r18_only": {"type": "boolean", "default": False, "description": "只看 R-18"},
                    "exclude_r18g": {"type": "boolean", "default": True, "description": "排除 R-18G"},
                    "min_bookmarks": {"type": "integer", "minimum": 0, "default": 0, "description": "最低收藏数"},
                    "skip_existing": {"type": "boolean", "default": False, "description": "跳过已下载到本机库的作品"},
                    "cursor": {"type": "string", "description": "上一页返回的 next_cursor"},
                },
                "required": ["tags"],
            },
            "annotations": {"readOnlyHint": True},
        },
        {
            "name": "pixiv_browse",
            "description": "逛逛 Pixiv：为你推荐 / 排行榜 / 新作 / 关注 / 推荐画师 / AI 标签 / 标签。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "source": {"type": "string", "enum": ["recommended", "ranking", "new", "follow", "following", "users", "ai_tag", "tag"], "default": "recommended"},
                    "tag": {"type": "string", "description": "source=tag 或 ai_tag 时的标签"},
                    "ranking_mode": {"type": "string", "enum": ["day", "week", "month", "week_rookie", "week_original", "day_r18", "week_r18", "day_male_r18", "day_female_r18"], "default": "day"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
                    "pages": {"type": "integer", "minimum": 1, "maximum": 10, "default": 1},
                    "work_type": {"type": "string", "enum": ["all", "illust", "manga"], "default": "all"},
                    "r18": {"type": "boolean", "default": False},
                    "r18_only": {"type": "boolean", "default": False},
                    "exclude_r18g": {"type": "boolean", "default": True},
                    "min_bookmarks": {"type": "integer", "minimum": 0, "default": 0},
                    "skip_existing": {"type": "boolean", "default": False},
                    "cursor": {"type": "string", "description": "上一页返回的 next_cursor"},
                },
            },
            "annotations": {"readOnlyHint": True},
        },
        {
            "name": "pixiv_get_illusts",
            "description": "按作品 ID 获取 Pixiv 作品详情摘要（最多 10 个）。",
            "inputSchema": {
                "type": "object",
                "properties": {"ids": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 10, "description": "Pixiv 作品 ID 列表"}},
                "required": ["ids"],
            },
            "annotations": {"readOnlyHint": True},
        },
        {
            "name": "pixiv_download",
            "description": "把作品加入本程序的下载队列（仅给 ids 即可；不会阻塞等待下载完成）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "ids": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 500, "description": "要下载的 Pixiv 作品 ID 列表"},
                    "pages_limit": {"type": "integer", "minimum": 0, "default": 0, "description": "每个作品最多少页；0=全部"},
                    "skip_existing": {"type": "boolean", "default": True, "description": "已在本机库中的作品跳过"},
                    "concurrency": {"type": "integer", "minimum": 1, "maximum": 8, "default": 4},
                },
                "required": ["ids"],
            },
            "annotations": {"readOnlyHint": False, "destructiveHint": False},
        },
        {
            "name": "pixiv_download_status",
            "description": "查看下载队列；给 job_id 时查看该任务的进度、失败项和当前项。",
            "inputSchema": {"type": "object", "properties": {"job_id": {"type": "string", "description": "可选；省略则查看全部任务"}}},
            "annotations": {"readOnlyHint": True},
        },
        {
            "name": "pixiv_download_control",
            "description": "控制下载任务：pause 暂停、resume 继续、retry 重试、cancel 取消。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string"},
                    "action": {"type": "string", "enum": ["pause", "resume", "retry", "cancel"]},
                },
                "required": ["job_id", "action"],
            },
        },
        {
            "name": "pixiv_library",
            "description": "搜索本机已下载的作品库（支持标题/作者/标签、R-18、命中筛选和分页）。",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "q": {"type": "string", "description": "标题 / ID / 标签 / 作者关键词"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20},
                    "offset": {"type": "integer", "minimum": 0, "default": 0},
                    "sort": {"type": "string", "enum": ["newest", "oldest", "title", "pages", "bookmarks", "size"], "default": "newest"},
                    "hit": {"type": "string", "enum": ["yes", "no"], "description": "按元数据命中筛选"},
                    "r18": {"type": "string", "enum": ["yes", "no"]},
                    "type": {"type": "string", "enum": ["illust", "manga"]},
                    "author": {"type": "string"},
                    "tag": _obj_any("一个或多个标签（全部匹配）"),
                },
            },
            "annotations": {"readOnlyHint": True},
        },
    ]


def _tools():
    """MCP 常驻工具只暴露一个总入口，参数细节用 action=help 按需取。"""
    return [{
        "name": "pixiv",
        "description": "本机 Pixiv 漫画采集器。action: help/search/browse/detail/download/status/control/library。先调 action=help 看用法，搜索默认只回精简结果，别把详情塞满上下文。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "description": "操作名；help 查看所有 action 和参数"},
                "args": {"type": "object", "description": "该 action 的参数（action=help 可查）"},
            },
            "required": ["action"],
        },
    }]


def _clean_item(item):
    if not isinstance(item, dict):
        return item
    keys = ("id", "title", "type", "page_count", "x_restrict", "bookmarks", "create_date", "tags",
            "is_ai", "is_r18g", "already_downloaded", "score", "match_tags", "thumb_url")
    out = {k: item[k] for k in keys if k in item and item[k] is not None}
    author = item.get("author")
    if isinstance(author, dict):
        out["author"] = {k: author[k] for k in ("id", "name", "account") if author.get(k) is not None}
    if item.get("id"):
        out["pixiv_url"] = f"https://www.pixiv.net/artworks/{item['id']}"
    return out


def _clean_user(user):
    if not isinstance(user, dict):
        return user
    keys = ("id", "name", "account", "avatar", "is_followed", "illusts", "manga")
    return {k: user[k] for k in keys if user.get(k) is not None}


def _brief_item(item):
    """搜索/逛逛/作品库的默认输出：只留定位作品所需的最小字段。"""
    author = item.get("author") if isinstance(item.get("author"), dict) else {}
    return {
        "id": item.get("id"),
        "title": item.get("title") or "",
        "author": author.get("name") or "",
        "type": item.get("type") or "",
        "pages": item.get("page_count") or 0,
        "r18": bool(item.get("x_restrict")),
        "downloaded": bool(item.get("already_downloaded")),
    }


def _preview_result(result):
    items = result.get("items") or []
    out = {
        "count": len(items),
        "items": [_brief_item(x) for x in items],
        "next_cursor": result.get("next_cursor") or "",
    }
    if result.get("exhausted"):
        out["exhausted"] = True
    if result.get("warnings"):
        out["warnings"] = result["warnings"]
    if result.get("errors"):
        out["errors"] = result["errors"]
    users = result.get("users") or []
    if users:
        out["users"] = [
            {k: u.get(k) for k in ("id", "name", "account") if u.get(k) is not None}
            for u in users
        ]
    return out


def _tool_search(S, args):
    payload = {"mode": "tag", "tags": args.get("tags") or args.get("query") or args.get("q")}
    for key in ("limit", "pages", "sort", "work_type", "r18", "r18_only", "exclude_r18g",
                "min_bookmarks", "skip_existing", "cursor"):
        if key in args:
            payload[key] = args[key]
    payload.setdefault("exclude_r18g", True)
    return _preview_result(S.do_preview(payload))


def _tool_browse(S, args):
    payload = {"mode": "browse", "source": args.get("source") or "recommended"}
    for key in ("tag", "ranking_mode", "limit", "pages", "work_type", "r18", "r18_only",
                "exclude_r18g", "min_bookmarks", "skip_existing", "cursor"):
        if key in args:
            payload[key] = args[key]
    payload.setdefault("exclude_r18g", True)
    return _preview_result(S.do_preview(payload))


def _tool_get_illusts(S, args):
    ids = args.get("ids")
    if ids is None and args.get("id") is not None:
        ids = [args.get("id")]
    if not isinstance(ids, list) or not ids:
        raise ValueError("ids 需要是非空的整数数组")
    result = S.api_lookup({"ids": ids[:10]})
    return {
        "items": [_clean_item(x) for x in result.get("items") or []],
        "errors": result.get("errors") or [],
    }


def _tool_download(S, args):
    ids = args.get("ids")
    if ids is None and args.get("id") is not None:
        ids = [args.get("id")]
    if not isinstance(ids, list) or not ids:
        raise ValueError("ids 需要是非空的整数数组")
    payload = {"ids": ids[:500]}
    for key in ("pages_limit", "skip_existing", "concurrency"):
        if key in args:
            payload[key] = args[key]
    return S.api_download(payload)


def _job_summary(job):
    if not isinstance(job, dict):
        return job
    out = {k: job.get(k) for k in (
        "id", "state", "phase", "total_works", "done_works", "skipped_works", "failed_works",
        "total_pages", "done_pages", "total_bytes", "speed_bps", "eta_seconds", "errors",
    ) if job.get(k) is not None}
    out["current"] = [
        {k: x.get(k) for k in ("id", "title", "pages_done", "pages_total", "state") if x.get(k) is not None}
        for x in (job.get("current") or [])[:10]
    ]
    failed = [x for x in (job.get("items") or []) if x.get("state") == "failed"]
    out["failed_items"] = [
        {k: x.get(k) for k in ("id", "title", "error") if x.get(k) is not None}
        for x in failed[:50]
    ]
    return out


def _tool_download_status(S, args):
    job_id = str(args.get("job_id") or "").strip()
    if job_id:
        return _job_summary(S.api_job_snapshot(job_id).get("job"))
    data = S.dlq.api(S, {})
    return {
        "parallel": data.get("parallel"),
        "jobs": data.get("jobs") or [],
    }


def _tool_download_control(S, args):
    job_id = str(args.get("job_id") or "").strip()
    action = str(args.get("action") or "").strip().lower()
    if not job_id or action not in ("pause", "resume", "retry", "cancel"):
        raise ValueError("需要 job_id 和 action（pause / resume / retry / cancel）")
    S.api_job_snapshot(job_id)  # 不存在时返回明确错误
    if action == "cancel":
        result = S.api_job_cancel(job_id)
        return {"ok": bool(result.get("ok")), "job_id": job_id, "action": action}
    data = S.dlq.api(S, {"action": action, "id": job_id})
    row = next((j for j in data.get("jobs") or [] if j.get("id") == job_id), None)
    return {"ok": True, "job_id": job_id, "action": action, "state": (row or {}).get("state") or ""}


def _library_query(args):
    query = {}
    q = args.get("q") or args.get("query")
    if q:
        query["q"] = [str(q)]
    for key in ("author", "hit", "r18", "type", "sort"):
        if args.get(key) not in (None, ""):
            query[key] = [str(args[key])]
    if args.get("limit") is not None:
        query["limit"] = [str(args["limit"])]
    if args.get("offset") is not None:
        query["offset"] = [str(args["offset"])]
    tag = args.get("tag")
    if isinstance(tag, list):
        query["tag"] = [str(t) for t in tag if str(t).strip()]
    elif tag:
        query["tag"] = [str(tag)]
    return query


def _tool_library(S, args):
    data = S.api_library(_library_query(args))
    items = []
    for x in data.get("items") or []:
        row = _brief_item(x)
        row["downloaded"] = True
        row["hit"] = bool(x.get("hit"))
        items.append(row)
    return {"total": data.get("total", 0), "items": items}


def _tool_status(S, args):
    job_id = str(args.get("job_id") or "").strip()
    if job_id:
        return _job_summary(S.api_job_snapshot(job_id).get("job"))
    user = S.STATE.client.user or {}
    connected = bool(user.get("name") or user.get("id") or S.STATE.key_data.get("refresh_token"))
    try:
        dl = S.dlq.api(S, {})
        jobs = dl.get("jobs") or []
        parallel = dl.get("parallel")
    except Exception:  # noqa: BLE001
        jobs, parallel = [], None
    favs_path = os.path.join(S.STATE.output_dir, ".ui", "favs.json")
    favs_count = 0
    try:
        with open(favs_path, encoding="utf-8") as handle:
            favs_count = len((json.load(handle) or {}).get("items") or [])
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    active = [
        {k: j.get(k) for k in ("id", "state", "title", "count", "done", "failed") if j.get(k) is not None}
        for j in jobs
        if j.get("state") in ("running", "queued", "paused")
    ]
    return {
        "connected": connected,
        "account": user.get("name") or "",
        "version": S.APP_VERSION,
        "downloads": {
            "parallel": parallel,
            "running": sum(1 for j in jobs if j.get("state") == "running"),
            "queued": sum(1 for j in jobs if j.get("state") == "queued"),
            "paused": sum(1 for j in jobs if j.get("state") == "paused"),
            "jobs": active[:10],
        },
        "local_favorites": favs_count,
    }


_ACTIONS = {
    "search": _tool_search,
    "browse": _tool_browse,
    "detail": _tool_get_illusts,
    "download": _tool_download,
    "status": _tool_status,
    "control": _tool_download_control,
    "library": _tool_library,
}

_HELP_ACTIONS = {
    "search": "pixiv_search",
    "browse": "pixiv_browse",
    "detail": "pixiv_get_illusts",
    "download": "pixiv_download",
    "status": "pixiv_download_status",
    "control": "pixiv_download_control",
    "library": "pixiv_library",
}


def _tool_help(S, args):
    """只有 AI 主动调用 help 时，才把详细参数表放进上下文。"""
    topic = str(args.get("topic") or args.get("action") or "").strip().lower()
    specs = {t["name"]: t for t in _tool_specs()}
    if not topic:
        return {
            "tool": "pixiv",
            "usage": "pixiv(action='<action>', args={...})",
            "actions": {
                "search": "按标签搜索；返回精简列表",
                "browse": "逛逛：推荐/排行榜/新作等；返回精简列表",
                "detail": "按 ID 看完整详情（标签、收藏数、作者等）",
                "download": "把作品 ID 加入下载队列",
                "status": "下载队列概况；传 job_id 看单个任务",
                "control": "暂停/继续/重试/取消下载任务",
                "library": "搜索本机已下载作品库；返回精简列表",
            },
            "help": "pixiv(action='help', args={'topic':'search'}) 只看需要的参数表",
        }
    spec = specs.get(_HELP_ACTIONS.get(topic, ""))
    if not spec:
        return {"error": f"未知 action：{topic}", "actions": list(_HELP_ACTIONS) + ["help"]}
    return {
        "action": topic,
        "description": spec.get("description") or "",
        "args": spec.get("inputSchema") or {},
    }


def _call_pixiv(S, args):
    action = str(args.get("action") or "").strip().lower()
    inner = args.get("args")
    if not isinstance(inner, dict):
        inner = {k: v for k, v in args.items() if k not in ("action", "args")}
    if action == "help":
        return _tool_help(S, inner)
    handler = _ACTIONS.get(action)
    if handler is None:
        return {"error": f"未知 action：{action}", "hint": "先调用 pixiv(action='help') 查看可用 action"}
    return handler(S, inner)
