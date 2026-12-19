#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pixiv 漫画采集器 —— 单文件后端服务（Python 3.10+ / 仅标准库 + requests）

功能：
  * Pixiv OAuth refresh_token 登录，access_token 过期自动续期
  * 标签搜索预览 / 按作品 ID 找相似画风（加权打分）
  * 异步下载任务：作品级并发、作品内页串行、实时速度与 ETA
  * 缩略图防盗链代理（浏览器 <img> 无法直连 pximg）
  * 静态托管 web/ 目录（/ → index.html）

启动方式：
  python server.py [--port 8765] [--key-file 路径] [--open]

注意：本文件不依赖 Web 框架，双击 bat / 命令行均可启动。
"""

from __future__ import annotations

import argparse
import base64
import collections
import csv
import glob
import hashlib
import importlib.util
import io
import json
import math
import mimetypes
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dlq
import traceback
import urllib.parse
import uuid
import webbrowser
import zipfile
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import requests

import library_index
import mcp_http

try:
    from metadata_inspect import inspect_image as _inspect_image
except Exception:  # noqa: BLE001 - 元数据模块缺失时仍可运行其他功能
    _inspect_image = None

# ---------------------------------------------------------------------------
# 常量与路径
# ---------------------------------------------------------------------------

APP_NAME = "Pixiv 漫画采集器"
APP_VERSION = "3.0"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(BASE_DIR, "web")

# 程序整体是一个文件夹，里面三块：代码 / 输入 / 输出。
# 代码就是本文件所在目录；输入、输出在它旁边。
# 也兼容老布局（server.py 直接放在根目录、数据在旁边的 output/）。
APP_DIR = os.path.dirname(BASE_DIR)
THREE_FOLDER_LAYOUT = os.path.basename(BASE_DIR) == "代码"
_DATA_ROOT = APP_DIR if THREE_FOLDER_LAYOUT else BASE_DIR
OUTPUT_DIR = os.environ.get("PIXIV_OUTPUT_DIR") or os.path.join(
    _DATA_ROOT, "输出" if THREE_FOLDER_LAYOUT else "output"
)
INPUT_DIR = os.environ.get("PIXIV_INPUT_DIR") or os.path.join(
    _DATA_ROOT, "输入" if THREE_FOLDER_LAYOUT else "input"
)
KEY_FILE_IN_DIR = os.path.join(BASE_DIR, "pixiv_通行密钥.json")
CONFIG_FILE_IN_DIR = os.path.join(BASE_DIR, "config.json")
SETTINGS_FILE_IN_DIR = os.path.join(BASE_DIR, "settings.json")
LOG_DIR = os.path.join(OUTPUT_DIR, "logs")
DESKTOP_KEY_PATH = os.path.join(
    os.path.expanduser("~"), "Desktop", "api", "pixiv_通行密钥.json"
)

# 下载完检查出数据残留的作品会被挪进这个目录，和干净作品分开
RESIDUE_DIR_NAME = "有数据"

DEFAULT_SETTINGS = {
    "proxy_mode": "system",          # system | direct | custom
    "proxy_url": "",
    "api_min_interval": 0.35,
    "download_timeout": 25,
    "download_limit_kbps": 0,         # 0 = 不限；所有并发下载合计生效
    "scan_batch_size": 10,
    "scan_max_batches": 0,           # 0 = 不限
    "scan_max_disk_gb": 0,           # 0 = 不限
    "notify_hits": True,
    "history_limit": 30,
}

# OAuth（Android App 客户端凭据；client_id 少一个字符都会 403/918）
OAUTH_URL = "https://oauth.secure.pixiv.net/auth/token"
CLIENT_ID = "MOBrBDS8blbauoSck0ZfDbtuzpyT"
CLIENT_SECRET = "lsACyCD94FhDUtGTXi3QzcFE2uU1hqtDaKeqrdwj"
APP_UA = "PixivAndroidApp/5.0.234 (Android 11; Pixel 5)"
OAUTH_HEADERS = {
    "User-Agent": APP_UA,
    "App-OS": "android",
    "App-OS-Version": "11",
    "App-Version": "5.0.234",
    "Referer": "https://app-api.pixiv.net/",
    "Content-Type": "application/x-www-form-urlencoded",
}

API_BASE = "https://app-api.pixiv.net"
API_REFERER = "https://app-api.pixiv.net/"
ACCEPT_LANGUAGE = "zh-CN,zh;q=0.9"
IMG_HEADERS = {"Referer": API_REFERER, "User-Agent": APP_UA}

# 缩略图代理允许的图床域名
THUMB_ALLOWED_HOSTS = {"i.pximg.net", "i-cf.pximg.net"}

# 预览阶段 API 调用上限（防止网络异常时卡死）
MAX_PREVIEW_CALLS = 40

# 单次请求体上限：本地接口最大的请求是批量 ID，8 MB 已经非常宽裕
MAX_REQUEST_BODY = 8 * 1024 * 1024

# "逛逛"的排行榜模式。名字必须和 Pixiv App API 一致：
# 新人是 week_rookie、原创是 week_original，写成 rookie/original 会直接 400。
RANKING_MODES = (
    "day", "week", "month", "week_rookie", "week_original",
    # R-18 榜单：App 接口真实存在，演示/示例数据里「仅 R-18」就靠它们
    "day_r18", "week_r18", "day_male_r18", "day_female_r18",
)

# R-18 榜单模式（用户在下拉里自己选；不再自动把普通榜单换成 R-18 版）

# 通用标签黑名单（相似模式抽取种子标签时过滤）
GENERIC_TAGS = {
    "イラスト", "オリジナル", "漫画", "插画", "原创", "原创插画",
    "r-18", "r18", "r-18g", "r18g", "女の子", "男の子", "女の子一人",
    "男の子一人", "ai生成", "ai", "aiイラスト", "ai-generated", "ai生成イラスト",
    "健全", "全年齢", "pixiv", "ファンボックス", "fANBOX", "fanbox",
    "マンガ", "アニメ", "キャラクター", "落書き", "らくがき", "イラスト本",
    "オリジナルイラスト", "女の子向け", "男の子向け", "講座",
    # 作画工具/软件标签，和画风无关
    "クリスタ", "clip studio", "clipstudio", "clip studio paint", "クリップスタジオ",
    "sai", "photoshop", "illustrator", "procreate", "medibang", "アイビス",
    "ibis paint", "アナログ", "デジタル", "マンガ制作", "作画",
}
# 画风类关键词（命中就加权重，鼓励“像画风”的标签）
STYLE_KEYWORDS = (
    "画風", "塗り", "水彩", "厚塗り", "線画", "アニメ調", "セル", "ちび",
    "デフォルメ", "タッチ", "彩色", "モノクロ",
)

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".map": "application/json; charset=utf-8",
}

EXT_BY_CONTENT_TYPE = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/avif": ".avif",
}


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------

def _int(value, default=0):
    """尽量把值转成 int，失败返回 default。"""
    try:
        if isinstance(value, bool):
            return int(value)
        return int(value)
    except (TypeError, ValueError):
        return default


def _float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _bool(value, default=False):
    """把前端传来的 true/false/"1"/"0" 等统一成 bool。"""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("1", "true", "yes", "on"):
            return True
        if v in ("0", "false", "no", "off", ""):
            return False
    return default


def _clamp_int(value, lo, hi, default):
    return max(lo, min(hi, _int(value, default)))


def _snake(name):
    """camelCase → snake_case"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", str(name)).lower()


def _camel(name):
    """snake_case → camelCase"""
    parts = str(name).split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def get(data, *names, default=None):
    """
    兼容取值：同时支持 snake_case 与 camelCase 字段名。
    例：get(illust, "page_count", "pageCount", default=1)
    """
    if not isinstance(data, dict):
        return default
    for name in names:
        for key in (name, _snake(name), _camel(name)):
            if key in data and data[key] is not None:
                return data[key]
    return default


def format_bytes(num):
    """人类可读字节数（仅用于日志展示）。"""
    n = float(num or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(n)}B"
            return f"{n:.1f}{unit}"
        n /= 1024.0
    return f"{n:.1f}TB"


def now_ms():
    return int(time.time() * 1000)


def safe_print(*args, **kwargs):
    """控制台输出兜底：忽略编码错误，避免中文标题把进程打崩；同时写入日志文件。"""
    text = " ".join(str(arg) for arg in args)
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        try:
            sys.stdout.write(text.encode(sys.stdout.encoding or "utf-8", "replace").decode(
                sys.stdout.encoding or "utf-8", "replace") + "\n")
            sys.stdout.flush()
        except Exception:
            pass
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(os.path.join(LOG_DIR, "app.log"), "a", encoding="utf-8") as handle:
            handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {text}\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# 标题 / 文件名 / 扩展名
# ---------------------------------------------------------------------------

_INVALID_NAME_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_title(title):
    """生成 Windows 合法目录名片段：替换非法字符、去尾部点与空格、长度 ≤70。"""
    text = _INVALID_NAME_CHARS.sub("_", str(title or ""))
    text = re.sub(r"\s+", " ", text).strip()
    text = text.rstrip(". ")
    if not text:
        text = "untitled"
    text = text[:70].rstrip(". ") or "untitled"
    return text


def guess_ext(content_type, url):
    """按 Content-Type 猜扩展名，回退到 URL 后缀，再回退 .jpg。"""
    ctype = (content_type or "").split(";")[0].strip().lower()
    if ctype in EXT_BY_CONTENT_TYPE:
        return EXT_BY_CONTENT_TYPE[ctype]
    path = urllib.parse.urlsplit(url or "").path
    ext = os.path.splitext(path)[1].lower()
    if ext == ".jpeg":
        return ".jpg"
    if ext in (".jpg", ".png", ".webp", ".gif", ".avif"):
        return ext
    return ".jpg"


def _library_index():
    """取作品索引；索引不可用时返回 None，调用方退回扫盘逻辑。"""
    try:
        return library_index.index(STATE.output_dir or OUTPUT_DIR)
    except Exception:  # noqa: BLE001 - 索引是加速层，坏了不能拖垮主流程
        return None


def _register_work_dir(work_dir):
    """下载 / 检查完一个作品目录后，把它单条写进索引，不必重扫全库。"""
    if not work_dir:
        return
    index = _library_index()
    if index is None:
        return
    try:
        index.add_dir(work_dir)
    except Exception:  # noqa: BLE001 - 索引写入失败不影响已下载的文件
        pass


def _forget_work_dir(work_id):
    """作品被删掉后同步索引：立刻摘掉记录，并标记下次访问重扫。

    标记重扫是必要的 —— 同一 id 可能还有别的副本目录留在盘上，重扫会把它们重新认出来。
    """
    index = _library_index()
    if index is None:
        return
    try:
        index.forget(work_id)
        index.invalidate()
    except Exception:  # noqa: BLE001
        pass


def _inspect_work_dir(work_dir, max_pages=3):
    """检查作品目录里前几张图有没有元数据残留（元数据通常都在第一页）。"""
    empty = {"has_metadata": False, "markers": [], "pages_checked": 0, "field_count": 0}
    if _inspect_image is None or not work_dir or not os.path.isdir(work_dir):
        return empty
    names = []
    try:
        for entry in os.scandir(work_dir):
            if entry.is_file() and os.path.splitext(entry.name)[1].lower() in ALLOWED_UPLOAD_EXT:
                names.append(entry.name)
    except OSError:
        return empty
    names.sort()
    markers = []
    has_metadata = False
    field_count = 0
    checked = 0
    for name in names[:max_pages]:
        try:
            result = _inspect_image(os.path.join(work_dir, name), deep=True)
        except Exception:  # noqa: BLE001 - 单张失败不影响判活
            continue
        checked += 1
        if not isinstance(result, dict):
            continue
        if result.get("has_metadata"):
            has_metadata = True
        field_count = max(field_count, len(result.get("fields") or {}))
        for marker in result.get("generation_markers") or []:
            if marker not in markers:
                markers.append(str(marker))
        if len(markers) >= 12:
            break
    return {
        "has_metadata": has_metadata,
        "markers": markers[:12],
        "pages_checked": checked,
        "field_count": field_count,
    }


def _write_residue_report(work_dir, result):
    """把检查结果写成 metadata_scan.json —— 下载库就是靠它标「命中」的。"""
    payload = {
        "has_metadata": bool(result.get("has_metadata")),
        "markers": list(result.get("markers") or [])[:12],
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "pages_checked": int(result.get("pages_checked") or 0),
        "exposure": {
            "level": "high" if result.get("field_count") else "medium",
            "summary": "下载后自动检查发现元数据残留",
            "field_count": int(result.get("field_count") or 0),
        },
    }
    path = os.path.join(work_dir, "metadata_scan.json")
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        _silent_remove(tmp)
        raise


def _init_library_index():
    """启动时建好作品索引，并预热一次（后台线程，别拖慢服务启动）。"""
    try:
        index = library_index.index(STATE.output_dir or OUTPUT_DIR)
    except Exception as exc:  # noqa: BLE001
        safe_print(f"  作品索引 : 不可用（{exc}），退回扫盘模式")
        return None

    def warm():
        try:
            stats = index.refresh(force=True)
            safe_print(f"  作品索引 : {stats['works']} 个作品 / {stats['pages']} 页 / "
                       f"{format_bytes(stats['bytes'])}（{index.db_path}）")
            if stats["dupes"]:
                safe_print(f"             另有 {stats['dupes']} 个同 id 副本目录")
        except Exception as exc:  # noqa: BLE001
            safe_print(f"  作品索引 : 预热失败（{exc}）")

    threading.Thread(target=warm, name="library-index-warm", daemon=True).start()
    return index


def _prune_scan_reports(work_ids):
    """把已删除的作品从历史扫描报告里摘掉，返回改动的报告数。

    只删目录不同步报告的话，下次扫描 `_load_previous_scanned` 会从旧报告里
    把 id 读回 seen_ids —— 删掉的作品被当成"扫描过"，永远不再下载；
    历史命中列表也会继续列一个目录已经不存在的作品。
    """
    try:
        ids = {int(value) for value in (work_ids or []) if int(value) > 0}
    except (TypeError, ValueError):
        return 0
    if not ids:
        return 0
    root = os.path.join(STATE.output_dir, AI_SCAN_DIR_NAME)
    if not os.path.isdir(root):
        return 0
    try:
        entries = [entry for entry in os.scandir(root) if entry.is_dir()]
    except OSError:
        return 0
    changed = 0
    for entry in entries:
        path = os.path.join(entry.path, "report.json")
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        works = data.get("works")
        if not isinstance(works, list):
            continue
        kept = [work for work in works if _int(work.get("id"), 0) not in ids]
        if len(kept) == len(works):
            continue
        data["works"] = kept
        stats = data.get("stats")
        if isinstance(stats, dict):
            stats["inspected"] = len(kept)
            stats["hits"] = sum(1 for work in kept if work.get("has_metadata"))
        try:
            if ScanJob._atomic_write_text(
                path, json.dumps(data, ensure_ascii=False, indent=2)
            ):
                changed += 1
        except Exception:  # noqa: BLE001
            pass
    return changed


def find_work_dir(work_id):
    """在 output 下查找 {id}_标题 目录（任意深度）；找不到返回 None。

    走索引：索引每次刷新都扫全盘，所以"索引里没有"就是真的没有，
    不能再补一次全盘 walk —— 否则准备阶段每个作品都要 walk 一遍库。
    """
    work_id = int(work_id)
    index = _library_index()
    if index is not None:
        try:
            return index.work_dir(work_id)
        except Exception:  # noqa: BLE001 - 索引坏了退回扫盘
            pass
    for found_id, candidate, _depth in library_index.iter_work_dirs(STATE.output_dir or OUTPUT_DIR):
        if found_id == work_id:
            return candidate
    return None


def count_page_files(directory, work_id):
    """统计目录中已下载的页文件数量（{id}_pNN.*，排除 .part；动图算 1 页）。"""
    if not directory or not os.path.isdir(directory):
        return 0
    prefix = f"{work_id}_p"
    count = 0
    try:
        for name in os.listdir(directory):
            if name.startswith(prefix) and not name.endswith(".part"):
                count += 1
        if not count and ugoira_ready(directory, work_id):
            count = 1
    except OSError:
        pass
    return count


UGOIRA_SUFFIXES = (".gif", ".zip")


def ugoira_ready(directory, work_id):
    """动图作品：zip 下载完或已转成 gif 都算就绪。"""
    for suffix in UGOIRA_SUFFIXES:
        if os.path.isfile(os.path.join(directory, f"{work_id}_ugoira{suffix}")):
            return True
    return False


def scan_downloaded_ids():
    """output 下所有已存在作品的 id（任意深度，目录名形如 123456_标题）。

    走索引：一次刷新覆盖全库，之后是 SQLite 查询；索引不可用才退回扫盘。
    """
    index = _library_index()
    if index is not None:
        try:
            return index.downloaded_ids()
        except Exception:  # noqa: BLE001 - 索引坏了退回扫盘
            pass
    return library_index.brute_force_ids(STATE.output_dir or OUTPUT_DIR)


def _silent_remove(path):
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# 密钥文件
# ---------------------------------------------------------------------------

def read_key_file(path):
    """读取密钥文件，容忍 BOM / 字段差异。返回 {refresh_token, account}。"""
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
    except Exception as exc:  # noqa: BLE001 - 读文件失败不应崩溃
        safe_print(f"[警告] 读取密钥文件失败：{path}（{exc}）")
        return {}
    if not isinstance(data, dict):
        return {}
    token = str(data.get("refresh_token") or data.get("refreshToken") or "").strip()
    account = str(data.get("account") or data.get("user") or "").strip()
    return {"refresh_token": token, "account": account}


def save_key_file(token, account=""):
    """把 refresh_token 写入程序目录密钥文件（仅在 remember=true 时调用）。"""
    path = KEY_FILE_IN_DIR
    data = {"account": account or "", "refresh_token": token or ""}
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        _silent_remove(tmp)
        safe_print(f"[警告] 写入密钥文件失败：{path}（{exc}）")
        return None
    STATE.key_path = path
    STATE.key_data = data
    safe_print(f"[密钥] 已保存到 {path}")
    return path


# ---------------------------------------------------------------------------
# Pixiv 客户端：OAuth + 全局限速 + 重试
# ---------------------------------------------------------------------------

class PixivError(Exception):
    """Pixiv 接口错误（status 用于映射 HTTP 状态码）。"""

    def __init__(self, message, status=0):
        super().__init__(message)
        self.message = message
        self.status = status


class BudgetExceeded(Exception):
    """预览 API 调用预算耗尽。"""


class ApiBudget:
    """一次预览请求内允许的最大 API 调用次数。"""

    def __init__(self, limit=MAX_PREVIEW_CALLS):
        self.limit = limit
        self.used = 0
        self.lock = threading.Lock()

    def take(self):
        with self.lock:
            if self.used >= self.limit:
                raise BudgetExceeded()
            self.used += 1

    def left(self):
        with self.lock:
            return max(0, self.limit - self.used)


def _extract_error(resp):
    """从错误响应里提取可读信息。"""
    try:
        payload = resp.json()
    except ValueError:
        return (resp.text or "").strip()[:300] or "未知错误"
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("reason") or err.get("user_message") or err)
        if isinstance(err, str) and err:
            return err
        for key in ("message", "detail", "error_description"):
            if payload.get(key):
                return str(payload[key])
        return json.dumps(payload, ensure_ascii=False)[:300]
    return str(payload)[:300]


def normalize_user(user):
    """统一用户信息结构（id / name / account / avatar_url）。"""
    user = user or {}
    images = get(user, "profile_image_urls", "profileImageUrls", default={}) or {}
    if not isinstance(images, dict):
        images = {}
    return {
        "id": _int(get(user, "id", default=0)),
        "name": str(get(user, "name", default="") or ""),
        "account": str(get(user, "account", default="") or ""),
        "avatar_url": str(images.get("px_170x170") or images.get("px_50x50") or ""),
    }


class PixivClient:
    """封装 OAuth 会话、全局限速与 429/5xx 退避重试。"""

    def __init__(self):
        self.session = requests.Session()
        self._lock = threading.RLock()
        self.access_token = ""
        self.refresh_token = ""
        self.user = None
        self.expires_at = 0.0          # access_token 过期时间（time.time() 秒级基准）
        self.min_interval = 0.35       # 全局串行最小间隔（秒）
        self._last_request = 0.0
        self.calls = 0                 # 实际发出的 HTTP 次数（统计用）

    # -- 基础 --------------------------------------------------------------

    def _api_headers(self):
        return {
            "Authorization": f"Bearer {self.access_token}",
            "User-Agent": APP_UA,
            "Referer": API_REFERER,
            "Accept-Language": ACCEPT_LANGUAGE,
        }

    def _throttle(self):
        """全局限速：任意两个请求之间至少间隔 min_interval 秒。"""
        with self._lock:
            now = time.monotonic()
            wait = self.min_interval - (now - self._last_request)
            if wait > 0:
                time.sleep(wait)
                now = time.monotonic()
            self._last_request = now
            self.calls += 1

    # -- 登录 --------------------------------------------------------------

    def _oauth_refresh_locked(self, refresh_token):
        """调用 OAuth 刷新 access_token（调用方需持有 self._lock）。"""
        payload = {
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "refresh_token",
            "include_policy": "true",
            "refresh_token": refresh_token,
            "get_secure_url": "1",
        }
        self._throttle()
        try:
            resp = self.session.post(OAUTH_URL, data=payload, headers=OAUTH_HEADERS, timeout=30)
        except requests.RequestException as exc:
            raise PixivError(f"网络错误，无法连接 Pixiv 登录接口：{exc}", 502) from exc

        if resp.status_code == 200:
            try:
                body = resp.json()
            except ValueError as exc:
                raise PixivError("登录接口返回了非 JSON 内容", 502) from exc
            root = body.get("response") if isinstance(body.get("response"), dict) else body
            token = str(root.get("access_token") or body.get("access_token") or "")
            if not token:
                raise PixivError("登录失败：响应中没有 access_token", 502)
            self.access_token = token
            # 服务端可能轮换 refresh_token：仅更新内存，不自动覆盖用户文件
            new_refresh = str(root.get("refresh_token") or body.get("refresh_token") or "")
            if new_refresh:
                self.refresh_token = new_refresh
            self.expires_at = time.time() + _int(root.get("expires_in"), 3600)
            self.user = normalize_user(root.get("user") or body.get("user") or {})
            return self.user

        message = _extract_error(resp)
        if resp.status_code in (429, 500, 502, 503, 504):
            raise PixivError(f"Pixiv 登录接口暂时不可用（HTTP {resp.status_code}）：{message}", 502)
        if resp.status_code in (400, 401):
            # invalid_grant：这个 refresh_token 确实不能用
            raise PixivError(f"登录失败：{message or 'refresh_token 无效或已失效'}", 401)
        # 403 是 Pixiv 端拒绝（账号受限、风控、代理被拒），伪装成 401 只会让用户
        # 反复去换 token，而换多少个都没用
        raise PixivError(
            f"登录被拒绝（HTTP {resp.status_code}）：{message or 'Pixiv 未说明原因'}",
            403 if resp.status_code == 403 else 502,
        )

    def login(self, refresh_token=None):
        """强制使用给定 token（或当前 token）刷新登录。

        登录失败时回滚会话状态，避免“填错 token 把已连接会话弄坏”。
        """
        with self._lock:
            token = (refresh_token or self.refresh_token or "").strip()
            if not token:
                raise PixivError("尚未设置 refresh_token，请先连接 Pixiv", 401)
            old_state = (self.refresh_token, self.access_token, self.user, self.expires_at)
            self.refresh_token = token
            try:
                return self._oauth_refresh_locked(token)
            except Exception:
                self.refresh_token, self.access_token, self.user, self.expires_at = old_state
                raise

    def ensure_token(self):
        """确保 access_token 有效，过期则自动刷新。"""
        with self._lock:
            if self.access_token and time.time() < (self.expires_at - 120):
                return
            if not self.refresh_token:
                raise PixivError("尚未设置 refresh_token，请先连接 Pixiv", 401)
            self._oauth_refresh_locked(self.refresh_token)

    # -- 业务请求 ----------------------------------------------------------

    # 只有这些异常重试才有意义：SSL、URL 拼错、重定向死循环重试也还是失败，
    # 白等 3 轮退避再报错，还会把底层 SSL 原文透给前端。
    RETRYABLE_ERRORS = (
        requests.ConnectionError,
        requests.Timeout,
        requests.exceptions.ChunkedEncodingError,
    )
    # 服务端要求等待超过这个秒数就别重试了，直接把 429 抛给上层排队
    MAX_RETRY_WAIT = 60.0

    @classmethod
    def _retry_delay(cls, resp, attempt):
        """本次重试前该等多久（秒）；返回 None 表示别重试了。"""
        base = 0.8 * (2 ** attempt)
        raw = (resp.headers.get("Retry-After") or "").strip() if resp is not None else ""
        if not raw:
            return base
        try:
            wait = float(raw)
        except ValueError:
            return base
        if wait <= 0:
            return base
        if wait > cls.MAX_RETRY_WAIT:
            return None
        # 服务端给的时长可能有抖动，取两者的较大值更保守
        return max(wait, base)

    def api_get(self, url, params=None, budget=None, timeout=30):
        """带限速 / 重试 / 自动续期的 GET，返回解析后的 JSON。"""
        if budget is not None:
            budget.take()
        if not str(url).startswith("http"):
            url = API_BASE + str(url)

        last_error = ""
        refreshed = False  # 本次调用是否已因 401 刷新过 token
        for attempt in range(4):  # 首次 + 最多 3 次重试
            self.ensure_token()
            self._throttle()
            try:
                resp = self.session.get(url, params=params, headers=self._api_headers(), timeout=timeout)
            except self.RETRYABLE_ERRORS as exc:
                last_error = f"网络错误：{exc}"
                if attempt < 3:
                    time.sleep(0.8 * (2 ** attempt))
                    continue
                raise PixivError(last_error, 502) from exc
            except requests.RequestException as exc:
                raise PixivError(f"请求无法完成：{exc}", 502) from exc

            if resp.status_code == 200:
                try:
                    return resp.json()
                except ValueError as exc:
                    raise PixivError("接口返回了非 JSON 内容", 502) from exc

            if resp.status_code == 401 and not refreshed:
                # token 提前失效：清空后强制刷新再试一次。
                # 用"本次是否已刷新"而不是 attempt == 0 —— 前面若先撞上一次网络错误，
                # attempt 已经变成 1，按序号判断就再也不会续期了。
                refreshed = True
                with self._lock:
                    self.access_token = ""
                continue

            message = _extract_error(resp)
            last_error = f"HTTP {resp.status_code}：{message}"
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = self._retry_delay(resp, attempt)
                if wait is None:
                    raise PixivError(
                        f"{last_error}（服务端要求等待超过 {int(self.MAX_RETRY_WAIT)} 秒，已放弃重试）",
                        resp.status_code,
                    )
                time.sleep(wait)
                continue
            raise PixivError(last_error, resp.status_code if resp.status_code >= 400 else 502)

        raise PixivError(last_error or "请求失败", 502)

    # -- 具体接口 ----------------------------------------------------------

    def api_post(self, url, data=None, budget=None, timeout=30):
        """带限速 / 重试 / 自动续期的 POST（收藏、关注这类写操作）。

        和 api_get 同样的重试与 401 续期逻辑，只是把参数放在表单体里。
        """
        if budget is not None:
            budget.take()
        if not str(url).startswith("http"):
            url = API_BASE + str(url)

        last_error = ""
        refreshed = False
        for attempt in range(4):
            self.ensure_token()
            self._throttle()
            try:
                resp = self.session.post(
                    url, data=data or {}, headers=self._api_headers(), timeout=timeout
                )
            except self.RETRYABLE_ERRORS as exc:
                last_error = f"网络错误：{exc}"
                if attempt < 3:
                    time.sleep(0.8 * (2 ** attempt))
                    continue
                raise PixivError(last_error, 502) from exc
            except requests.RequestException as exc:
                raise PixivError(f"请求无法完成：{exc}", 502) from exc

            if resp.status_code == 200:
                try:
                    return resp.json()
                except ValueError:
                    return {}

            if resp.status_code == 401 and not refreshed:
                refreshed = True
                with self._lock:
                    self.access_token = ""
                self.ensure_token()
                continue

            message = _extract_error(resp)
            last_error = f"HTTP {resp.status_code}：{message}"
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
                wait = self._retry_delay(resp, attempt)
                if wait is None:
                    raise PixivError(
                        f"{last_error}（服务端要求等待超过 {int(self.MAX_RETRY_WAIT)} 秒，已放弃重试）",
                        resp.status_code,
                    )
                time.sleep(wait)
                continue
            raise PixivError(last_error, resp.status_code if resp.status_code >= 400 else 502)

        raise PixivError(last_error or "请求失败", 502)

    def illust_bookmark_add(self, illust_id, restrict="public", budget=None):
        """收藏作品到 Pixiv（restrict: public / private）。"""
        return self.api_post(
            "/v2/illust/bookmark/add",
            data={"illust_id": int(illust_id), "restrict": restrict},
            budget=budget,
        )

    def user_follow_add(self, user_id, restrict="public", budget=None):
        """关注画师（restrict: public / private）。"""
        return self.api_post(
            "/v1/user/follow/add",
            data={"user_id": int(user_id), "restrict": restrict},
            budget=budget,
        )

    def user_follow_delete(self, user_id, budget=None):
        return self.api_post("/v1/user/follow/delete", data={"user_id": int(user_id)}, budget=budget)

    def user_detail(self, user_id, budget=None):
        return self.api_get("/v1/user/detail", params={"user_id": int(user_id), "filter": "for_android"}, budget=budget)

    def illust_bookmark_delete(self, illust_id, budget=None):
        return self.api_post("/v1/illust/bookmark/delete", data={"illust_id": int(illust_id)}, budget=budget)

    def search_illust(self, word, sort="date_desc", budget=None, page_url=None):
        """搜索插画/漫画。page_url 用于翻页（直接 GET 返回的 next_url）。"""
        if page_url:
            return self.api_get(page_url, budget=budget)
        params = {
            "word": word,
            "search_target": "partial_match_for_tags",
            "sort": sort,
            "filter": "for_android",
        }
        return self.api_get("/v1/search/illust", params=params, budget=budget)

    def illust_detail(self, illust_id, budget=None):
        """作品详情（含 meta_pages / meta_single_page）。"""
        data = self.api_get("/v1/illust/detail", params={"illust_id": int(illust_id)}, budget=budget)
        if isinstance(data, dict) and isinstance(data.get("illust"), dict):
            return data["illust"]
        return data

    def illust_detail_raw(self, illust_id, budget=None):
        """作品详情的完整响应（保留 illust 外层），页面的「查看原数据」用。"""
        return self.api_get("/v1/illust/detail", params={"illust_id": int(illust_id)}, budget=budget)

    def illust_related(self, illust_id, budget=None):
        """相关推荐（v1 已失效，必须用 v2）。"""
        return self.api_get(
            "/v2/illust/related",
            params={"illust_id": int(illust_id), "filter": "for_android"},
            budget=budget,
        )

    def user_illusts(self, user_id, page_url=None, budget=None):
        """某个作者的作品列表（按最新排序；翻页直接用返回的 next_url）。

        对应 pixivpy 的 ``user_illusts`` 和 PixivUtil2 的「按作者下载」。
        """
        if page_url:
            return self.api_get(page_url, budget=budget)
        return self.api_get(
            "/v1/user/illusts",
            params={"user_id": int(user_id), "type": "illust", "filter": "for_android"},
            budget=budget,
        )

    # -- 逛 P 站用的只读发现流（对应 pixez-flutter / Pixiv-Shaft 的首页） ------

    def illust_ranking(self, mode="day", offset=0, budget=None):
        """排行榜。mode: day / week / month / rookie / original。"""
        mode = mode if mode in RANKING_MODES else "day"
        return self.api_get(
            "/v1/illust/ranking",
            params={"mode": mode, "filter": "for_android", "offset": int(offset or 0)},
            budget=budget,
        )

    def illust_new(self, max_illust_id=None, budget=None):
        """全站新作，用 max_illust_id 往更早翻。"""
        params = {"content_type": "illust", "filter": "for_android"}
        if max_illust_id:
            params["max_illust_id"] = int(max_illust_id)
        return self.api_get("/v1/illust/new", params=params, budget=budget)

    def illust_follow(self, offset=0, budget=None):
        """关注的人的新作（需要登录账号本身关注过人才有内容）。"""
        return self.api_get(
            "/v2/illust/follow",
            params={"restrict": "public", "offset": int(offset or 0)},
            budget=budget,
        )

    def user_following(self, user_id, offset=0, budget=None):
        """账号关注的画师列表（public）。"""
        return self.api_get(
            "/v1/user/following",
            params={
                "user_id": int(user_id),
                "restrict": "public",
                "offset": int(offset or 0),
            },
            budget=budget,
        )

    def trending_tags(self, budget=None):
        """热门标签，用来当"逛逛"的入口。"""
        return self.api_get(
            "/v1/trending-tags/illust",
            params={"filter": "for_android"},
            budget=budget,
        )

    def illust_recommended(self, page_url=None, offset=0, budget=None):
        """App 首页的「为你推荐」（按账号的浏览/收藏习惯算，不需要会员）。

        对应 pixivpy 的 illust_recommended；返回里带 next_url，直接顺着翻。
        """
        if page_url:
            return self.api_get(page_url, budget=budget)
        return self.api_get(
            "/v1/illust/recommended",
            params={
                "content_type": "illust",
                "include_ranking_label": "true",
                "filter": "for_android",
                "offset": int(offset or 0),
            },
            budget=budget,
        )

    def user_recommended(self, page_url=None, offset=0, budget=None):
        """「推荐画师」：返回 user_previews（每个里带 user 和几张预览图）。"""
        if page_url:
            return self.api_get(page_url, budget=budget)
        return self.api_get(
            "/v1/user/recommended",
            params={"filter": "for_android", "offset": int(offset or 0)},
            budget=budget,
        )


# ---------------------------------------------------------------------------
# 全局状态
# ---------------------------------------------------------------------------

class AppState:
    def __init__(self):
        self.client = PixivClient()
        self.output_dir = OUTPUT_DIR
        self.key_path = ""
        self.key_data = {}
        self.jobs = {}
        self.jobs_lock = threading.RLock()
        self.active_job = None
        self.scans = {}
        self.scans_lock = threading.RLock()
        self.active_scan = None
        self.scan_root = os.path.join(OUTPUT_DIR, "AI元数据扫描")
        self.pkce_sessions = {}
        self.pkce_lock = threading.RLock()
        self.settings = dict(DEFAULT_SETTINGS)
        self.api_token = secrets.token_urlsafe(24)
        self.thumb_session = requests.Session()
        self.speedtest_url = ""
        self.auto_logins = {}
        self.auto_login_lock = threading.RLock()
        self.auto_login_proc = None
        # 启动时用密钥文件自动连接的状态：idle / running / ok / fail / none
        self.auto_login = {"state": "idle", "message": ""}
        # 可选组件安装任务（在这里点「自动安装」时跑 pip）
        self.dep_tasks = {}
        self.dep_tasks_lock = threading.RLock()
        self.related_sessions = {}
        self.related_lock = threading.RLock()


STATE = AppState()


# ---------------------------------------------------------------------------
# 设置 / 代理 / HTTP 会话
# ---------------------------------------------------------------------------

def normalize_settings(payload):
    """把任意输入收敛成合法的设置字典。"""
    result = dict(DEFAULT_SETTINGS)
    if not isinstance(payload, dict):
        return result
    mode = str(payload.get("proxy_mode") or "system").lower()
    result["proxy_mode"] = mode if mode in ("system", "direct", "custom") else "system"
    result["proxy_url"] = str(payload.get("proxy_url") or "").strip()[:300]
    try:
        result["api_min_interval"] = max(0.0, min(5.0, float(payload.get("api_min_interval", 0.35))))
    except (TypeError, ValueError):
        pass
    try:
        result["download_timeout"] = max(5, min(180, int(payload.get("download_timeout", 25))))
    except (TypeError, ValueError):
        pass
    try:
        result["download_limit_kbps"] = max(
            0, min(102400, int(payload.get("download_limit_kbps", 0)))
        )
    except (TypeError, ValueError):
        pass
    try:
        result["scan_batch_size"] = max(1, min(50, int(payload.get("scan_batch_size", 10))))
    except (TypeError, ValueError):
        pass
    try:
        result["scan_max_batches"] = max(0, min(1000, int(payload.get("scan_max_batches", 0))))
    except (TypeError, ValueError):
        pass
    try:
        result["scan_max_disk_gb"] = max(0.0, min(1000.0, float(payload.get("scan_max_disk_gb", 0))))
    except (TypeError, ValueError):
        pass
    result["notify_hits"] = bool(payload.get("notify_hits", True))
    try:
        result["history_limit"] = max(5, min(200, int(payload.get("history_limit", 30))))
    except (TypeError, ValueError):
        pass
    return result


def load_settings():
    data = dict(DEFAULT_SETTINGS)
    try:
        if os.path.isfile(SETTINGS_FILE_IN_DIR):
            with open(SETTINGS_FILE_IN_DIR, encoding="utf-8") as handle:
                raw = json.load(handle)
            if isinstance(raw, dict):
                data.update(raw)
    except (OSError, ValueError):
        pass
    return normalize_settings(data)


def save_settings(settings):
    path = SETTINGS_FILE_IN_DIR
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(settings, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError as exc:
        _silent_remove(tmp)
        raise PixivError(f"保存设置失败：{exc}", 500) from exc


def apply_session_network(session, mode=None, proxy_url=None):
    """按设置给 requests.Session 应用系统代理 / 直连 / 自定义代理。"""
    settings = getattr(STATE, "settings", None) or DEFAULT_SETTINGS
    mode = (mode or settings.get("proxy_mode") or "system").lower()
    proxy_url = (proxy_url if proxy_url is not None else settings.get("proxy_url") or "").strip()
    if mode == "direct":
        session.trust_env = False
        session.proxies = {}
    elif mode == "custom" and proxy_url:
        session.trust_env = False
        session.proxies = {"http": proxy_url, "https": proxy_url}
    else:
        session.trust_env = True
        session.proxies = {}
    return session


def build_http_session(mode=None, proxy_url=None):
    session = requests.Session()
    return apply_session_network(session, mode, proxy_url)


def apply_current_network():
    apply_session_network(STATE.client.session)
    apply_session_network(STATE.thumb_session)
    STATE.client.min_interval = float(STATE.settings.get("api_min_interval") or 0.35)


def settings_snapshot():
    return dict(STATE.settings)


def api_get_settings():
    return {
        "ok": True,
        "settings": settings_snapshot(),
        "output_dir": STATE.output_dir,
        "log_file": os.path.join(LOG_DIR, "app.log"),
        "version": APP_VERSION,
    }


def api_save_settings(payload):
    merged = dict(STATE.settings)
    merged.update(payload if isinstance(payload, dict) else {})
    settings = normalize_settings(merged)
    save_settings(settings)
    STATE.settings = settings
    apply_current_network()
    safe_print(f"[设置] 已保存：代理={settings['proxy_mode']}，下载超时={settings['download_timeout']}s，每批={settings['scan_batch_size']}")
    return {"ok": True, "settings": settings_snapshot()}


def api_mcp_info(port=8765):
    return mcp_http.info(sys.modules[__name__], port)


def api_mcp_enabled(payload, port=8765):
    return mcp_http.set_enabled(sys.modules[__name__], payload, port)


def api_mcp_rotate(payload=None, port=8765):
    return mcp_http.rotate_token(sys.modules[__name__], payload, port)


# ---------------------------------------------------------------------------
# 线路测试
# ---------------------------------------------------------------------------

def _speedtest_target_url():
    if STATE.speedtest_url:
        return STATE.speedtest_url
    try:
        STATE.client.ensure_token()
        data = STATE.client.search_illust("初音ミク", sort="date_desc")
        for illust in get(data, "illusts", default=[]) or []:
            images = get(illust, "image_urls", "imageUrls", default={}) or {}
            url = images.get("large") or images.get("medium") or ""
            if url:
                STATE.speedtest_url = str(url)
                return STATE.speedtest_url
    except Exception:  # noqa: BLE001 - 测速不应因 API 失败中断
        pass
    return "https://www.pixiv.net/favicon.ico"


def _friendly_net_error(exc):
    text = str(exc or "")
    low = text.lower()
    if "prox" in low:
        return "代理连接失败"
    if "timed out" in low or "timeout" in low:
        return "连接超时（可能被屏蔽或线路不通）"
    if "ssl" in low or "certificate" in low:
        return "TLS / 证书错误"
    if "name or service not known" in low or "getaddrinfo" in low or "nodename" in low:
        return "DNS 解析失败"
    if "connection refused" in low:
        return "连接被拒绝"
    if "connection reset" in low or "aborted" in low:
        return "连接被重置"
    return "网络连接失败"


def _measure_http(session, url, headers=None, max_bytes=2 * 1024 * 1024, max_seconds=3.0):
    """测一次 HTTP：返回延迟、首字节、下载速度。"""
    started = time.monotonic()
    first_byte_ms = None
    total = 0
    try:
        response = session.get(url, headers=headers or {}, timeout=(6, 10), stream=True)
    except requests.RequestException as exc:
        return {"ok": False, "error": _friendly_net_error(exc), "latency_ms": None,
                "first_byte_ms": None, "speed_bps": 0.0, "bytes": 0, "status": None}
    try:
        if response.status_code >= 400:
            return {"ok": False, "error": f"HTTP {response.status_code}", "latency_ms": None,
                    "first_byte_ms": None, "speed_bps": 0.0, "bytes": 0,
                    "status": response.status_code}
        for chunk in response.iter_content(chunk_size=32768):
            if first_byte_ms is None:
                first_byte_ms = round((time.monotonic() - started) * 1000, 1)
            if not chunk:
                continue
            total += len(chunk)
            if total >= max_bytes or (time.monotonic() - started) >= max_seconds:
                break
        elapsed = max(0.001, time.monotonic() - started)
        return {
            "ok": total > 0,
            "error": None,
            "latency_ms": first_byte_ms,
            "first_byte_ms": first_byte_ms,
            "speed_bps": round(total / elapsed, 1),
            "bytes": total,
            "status": response.status_code,
            "elapsed_ms": round(elapsed * 1000, 1),
        }
    finally:
        try:
            response.close()
        except Exception:  # noqa: BLE001
            pass


def api_network_speedtest(payload):
    target = _speedtest_target_url()
    settings = STATE.settings
    override_mode = str(payload.get("proxy_mode") or "").strip().lower()
    override_url = str(payload.get("proxy_url") or "").strip()
    current_mode = override_mode if override_mode in ("system", "direct", "custom") else (settings.get("proxy_mode") or "system")
    current_proxy = override_url if override_mode == "custom" else (settings.get("proxy_url") or "")
    if override_mode not in ("system", "direct", "custom"):
        current_proxy = settings.get("proxy_url") or ""
    results = {}
    configs = {
        "direct": ("direct", ""),
        "current": (current_mode, current_proxy),
    }
    for key, (mode, proxy_url) in configs.items():
        session = build_http_session(mode, proxy_url)
        try:
            api_probe = _measure_http(session, API_BASE, headers=IMG_HEADERS, max_bytes=64 * 1024, max_seconds=2.0)
            download = _measure_http(session, target, headers=IMG_HEADERS)
            results[key] = {
                "mode": mode,
                "proxy_url": proxy_url if mode == "custom" else "",
                "latency_ms": api_probe.get("latency_ms"),
                "api_ok": bool(api_probe.get("ok")),
                "api_error": api_probe.get("error"),
                "speed_bps": download.get("speed_bps") or 0,
                "first_byte_ms": download.get("first_byte_ms"),
                "bytes": download.get("bytes") or 0,
                "ok": bool(download.get("ok")),
                "error": download.get("error"),
            }
        finally:
            session.close()
    return {"ok": True, "target": target, "settings": {"proxy_mode": settings.get("proxy_mode")}, "results": results}



def illust_tags(illust):
    """提取标签名列表。"""
    names = []
    for tag in get(illust, "tags", default=[]) or []:
        name = str(get(tag, "name", default="") or "").strip()
        if name:
            names.append(name)
    return names


def illust_tag_pairs(illust):
    """提取 [{name, translated_name}] 结构（写入 info.json 用）。"""
    pairs = []
    for tag in get(illust, "tags", default=[]) or []:
        name = str(get(tag, "name", default="") or "").strip()
        if not name:
            continue
        pairs.append({
            "name": name,
            "translated_name": str(get(tag, "translated_name", "translatedName", default="") or ""),
        })
    return pairs


def illust_author(illust):
    user = get(illust, "user", default={}) or {}
    if not isinstance(user, dict):
        user = {}
    return {
        "id": _int(get(user, "id", default=0)),
        "name": str(get(user, "name", default="") or ""),
        "account": str(get(user, "account", default="") or ""),
        "followed": bool(get(user, "is_followed", default=False)),
    }


# R-18G（猎奇 / グロ）作品：App 接口一般不单列 x_restrict=2，主要靠标签识别
R18G_TAG_MARKERS = {
    "r-18g", "r18g", "r-18g(guro)", "guro", "gore",
    "グロ", "グロ注意", "猟奇", "リョウキ",
}


def is_r18g_work(illust):
    """判断是否为 R-18G（猎奇向）。"""
    if _int(get(illust, "x_restrict", "xRestrict", default=0)) >= 2:
        return True
    for name in illust_tags(illust):
        normalized = str(name).strip().lower().replace(" ", "")
        if normalized in R18G_TAG_MARKERS:
            return True
    return False


def illust_thumb_url(illust):
    """取中等尺寸图用于列表缩略图，再包一层防盗链代理。"""
    images = get(illust, "image_urls", "imageUrls", default={}) or {}
    if not isinstance(images, dict):
        images = {}
    url = images.get("medium") or images.get("large") or images.get("square_medium") or ""
    if not url:
        return ""
    return "/api/thumb?u=" + urllib.parse.quote(str(url), safe="")


def build_item(illust, match_tags, score, downloaded_ids):
    """把 Pixiv 作品对象转成前端 Item 结构。"""
    work_id = _int(get(illust, "id", default=0))
    return {
        "id": work_id,
        "title": str(get(illust, "title", default="") or ""),
        "type": str(get(illust, "type", default="illust") or "illust"),
        "page_count": max(1, _int(get(illust, "page_count", "pageCount", default=1), 1)),
        "x_restrict": _int(get(illust, "x_restrict", "xRestrict", default=0)),
        "bookmarks": _int(get(illust, "total_bookmarks", "totalBookmarks", default=0)),
        "width": _int(get(illust, "width", default=0)),
        "height": _int(get(illust, "height", default=0)),
        "create_date": str(get(illust, "create_date", "createDate", default="") or ""),
        "tags": illust_tags(illust),
        "match_tags": list(match_tags or []),
        "score": round(max(0.0, min(1.0, float(score or 0.0))), 4),
        "author": illust_author(illust),
        "thumb_url": illust_thumb_url(illust),
        "already_downloaded": work_id in downloaded_ids,
        # Pixiv 自己的 AI 标记（illust_ai_type=2）或标签里带 AI 关键字
        "is_ai": is_ai_work(illust),
        "is_r18g": is_r18g_work(illust),
    }


def build_pages(illust):
    """按顺序返回每页的 {original, fallback} 下载地址。

    ugoira（动图）返回单个"页"，指向 Pixiv 打包好的 zip，并带上每帧延迟；
    下载后会转成 gif（参考 PixivUtil2 / gallery-dl 的做法）。
    """
    pages = []
    meta_pages = get(illust, "meta_pages", "metaPages", default=[]) or []
    single = get(illust, "meta_single_page", "metaSinglePage", default={}) or {}
    if not isinstance(single, dict):
        single = {}
    images = get(illust, "image_urls", "imageUrls", default={}) or {}
    if not isinstance(images, dict):
        images = {}
    fallback_global = images.get("large") or images.get("medium") or ""

    illust_type = str(get(illust, "type", default="illust") or "illust").lower()
    ugoira = get(illust, "ugoira_meta", "ugoiraMeta", default=None)
    if illust_type == "ugoira" and isinstance(ugoira, dict):
        original = ugoira.get("originalSrc") or ugoira.get("original_src") or ""
        fallback = ugoira.get("src") or ""
        frames = get(ugoira, "frames", default=[]) or []
        delays = []
        if isinstance(frames, list):
            for frame in frames:
                if isinstance(frame, dict):
                    delays.append(_int(get(frame, "delay", default=66), 66))
        if original:
            pages.append({
                "original": str(original),
                "fallback": str(fallback or ""),
                "kind": "ugoira",
                "filename": "ugoira.zip",
                "delays": delays,
            })
            return pages

    if isinstance(meta_pages, list) and meta_pages:
        for entry in meta_pages:
            page_images = get(entry, "image_urls", "imageUrls", default={}) or {}
            if not isinstance(page_images, dict):
                page_images = {}
            original = page_images.get("original") or page_images.get("large") or ""
            fallback = page_images.get("large") or page_images.get("medium") or fallback_global
            if original:
                pages.append({"original": str(original), "fallback": str(fallback or "")})
    else:
        original = single.get("original_image_url") or single.get("originalImageUrl") or fallback_global
        if original:
            pages.append({"original": str(original), "fallback": str(fallback_global or "")})
    return pages



def parse_blocked_author_ids(payload):
    """从前端传来的拉黑名单里取出作者 ID 集合。"""
    value = (payload or {}).get("blocked_author_ids")
    result = set()
    if isinstance(value, (list, tuple, set)):
        for item in value:
            try:
                author_id = int(item)
            except (TypeError, ValueError):
                continue
            if author_id > 0:
                result.add(author_id)
    return result


def passes_filters(illust, r18, work_type, min_bookmarks, r18_only=False, exclude_r18g=False,
                   blocked_authors=None):
    """统一的预览过滤：R18（不含/包含/仅）/ R-18G / 拉黑作者 / 作品类型 / 最少收藏数。"""
    if blocked_authors:
        author_id = _int(get(get(illust, "user", default={}) or {}, "id", default=0))
        if author_id and author_id in blocked_authors:
            return False
    if exclude_r18g and is_r18g_work(illust):
        return False
    x_restrict = _int(get(illust, "x_restrict", "xRestrict", default=0))
    if r18_only:
        if x_restrict <= 0:
            return False
    elif not r18 and x_restrict > 0:
        return False
    illust_type = str(get(illust, "type", default="illust") or "illust").lower()
    tag_names = {str(t).strip().lower() for t in illust_tags(illust)}
    manga_like = (
        illust_type == "manga"
        or bool(tag_names & {"漫画", "マンガ", "manga", "4コマ", "4コマ漫画", "一コマ漫画"})
    )
    if work_type == "manga" and not manga_like:
        return False
    if work_type == "illust" and illust_type != "illust":
        return False
    bookmarks = _int(get(illust, "total_bookmarks", "totalBookmarks", default=0))
    if bookmarks < min_bookmarks:
        return False
    return True


# ---------------------------------------------------------------------------
# 请求参数解析
# ---------------------------------------------------------------------------

# AI 生成痕迹识别相关标签（用于判断作品是否 AI 作品）
AI_TAG_MARKERS = {
    "ai", "ai生成", "aiイラスト", "ai-generated", "aiart", "aigenerated",
    "ai画像", "ai创作", "ai創作", "生成ai", "aicg", "stable diffusion",
    "novelai", "midjourney", "comfyui", "pixai", "sd", "sdxl",
}
AI_SEARCH_SUFFIXES = ("AI生成", "AIイラスト")

# 元数据暴露情况的字段说明（用于扫描结果里的“暴露情况”描述）
EXPOSURE_KEY_LABELS = {
    "parameters": "生成参数（提示词/负面提示词/采样参数）",
    "prompt": "提示词或工作流数据",
    "workflow": "ComfyUI 工作流",
    "comment": "注释（常含 NovelAI 参数）",
    "sd-metadata": "Stable Diffusion 元数据",
    "software": "生成软件信息",
    "description": "图像描述文本",
    "imagedescription": "图像描述文本",
    "usercomment": "用户注释",
    "xpcomment": "Windows 注释",
    "xpkeywords": "Windows 关键词",
    "xptitle": "Windows 标题",
    "xpauthor": "Windows 作者",
    "title": "标题文本",
    "artist": "作者信息",
    "copyright": "版权信息",
    "source": "来源信息",
    "model_hash": "模型哈希",
    "scan:matched_strings": "文本扫描命中的生成内容",
    "format": "隐写格式标识",
    "json": "完整元数据 JSON",
    "uc": "负面提示词",
    "negative_prompt": "负面提示词",
    "negativeprompt": "负面提示词",
    "steps": "采样步数",
    "sampler": "采样器",
    "seed": "随机种子",
    "scale": "CFG / 提示词权重",
    "model": "模型信息",
    "v4_prompt": "NovelAI v4 提示词结构",
    "v4_negative_prompt": "NovelAI v4 负面提示词",
    "char_captions": "角色提示词",
    "scheduler": "调度器",
    "noise_schedule": "噪声调度",
}
HIGH_RISK_FIELD_KEYS = ("parameters", "prompt", "workflow", "sd-metadata", "comment", "matched_strings")


def describe_exposure(fields, markers, file_count=1):
    """把命中字段归纳成人类可读的「暴露情况」。

    AI 扫描结果和「查看数据残留」共用这一套判定，避免两处给出不同等级。
    """
    categories = []
    seen_categories = set()
    sources = set()
    keys = []
    for field_key in fields.keys():
        module_key = field_key.split(":", 1)[1] if ":" in field_key else field_key
        parts = module_key.split(":")
        if parts:
            sources.add(str(parts[0]).upper())
        key = parts[-1].lower() if parts else module_key.lower()
        keys.append(key)
        label = EXPOSURE_KEY_LABELS.get(key)
        if not label:
            if key.startswith("xp"):
                label = "Windows 文本字段"
            elif key in ("software",):
                label = "生成软件信息"
            else:
                label = f"{key} 字段"
        if label not in seen_categories:
            seen_categories.add(label)
            categories.append(label)

    marker_text = " ".join(str(marker).lower() for marker in markers)
    high_risk_tokens = (
        "stable diffusion", "novelai", "comfyui", "midjourney", "<lora:",
        "model_hash", "negative prompt", "steps", "sampler", "cfg scale", "parameters",
    )
    is_high = any(key in HIGH_RISK_FIELD_KEYS for key in keys) or any(
        token in marker_text for token in high_risk_tokens
    )
    level = "高" if is_high else ("中" if fields else "低")

    source_text = "、".join(sorted(sources)) or "图片"
    if categories:
        summary = (
            f"在 {source_text} 元数据中发现 {len(fields)} 个残留字段"
            f"（涉及 {file_count} 个文件）：{'、'.join(categories[:6])}。"
        )
    else:
        summary = "发现可疑图片元数据，但未能归类具体字段。"
    if is_high:
        summary += "这些内容可能暴露完整提示词、采样器/步数/种子、模型或 LoRA 名称，以及生成流程。"
    else:
        summary += "这些内容可能暴露使用的生成软件或文本注释信息。"

    return {
        "level": level,
        "summary": summary,
        "categories": categories[:8],
        "field_count": len(fields),
        "sources": sorted(sources),
        "files": file_count,
    }


def is_ai_work(illust):
    """判断作品是否 AI 作品：Pixiv 的 illust_ai_type=2，或标签带明显 AI 标记。"""
    flag = _int(get(illust, "illust_ai_type", "illustAiType", "ai_type", "aiType", default=0))
    if flag == 2:
        return True
    for name in illust_tags(illust):
        low = name.strip().lower()
        if low in AI_TAG_MARKERS:
            return True
        if any(token in low for token in ("ai生成", "aiイラスト", "ai-generated", "aiart", "生成ai", "ai画像", "ai创作")):
            return True
    return False


def parse_tags(value):
    """tags 支持数组或字符串（逗号 / 空白分隔）。"""
    if value is None:
        return []
    parts = []
    if isinstance(value, str):
        parts = re.split(r"[,，、\s]+", value.strip())
    elif isinstance(value, (list, tuple, set)):
        for item in value:
            if isinstance(item, str):
                parts.extend(re.split(r"[,，、\s]+", item.strip()))
            elif item is not None:
                parts.append(str(item).strip())
    else:
        parts = [str(value).strip()]
    result = []
    seen = set()
    for part in parts:
        part = str(part).strip().strip("#")
        if part and part.lower() not in seen:
            seen.add(part.lower())
            result.append(part)
    return result


def parse_ids(value):
    """ids 支持数组、数字、字符串（含 pixiv 链接 / 逗号分隔）。"""
    if value is None:
        return []
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [int(value)] if int(value) > 0 else []
    if isinstance(value, str):
        chunks = [c for c in re.split(r"[,，\s]+", value.strip()) if c]
    elif isinstance(value, (list, tuple, set)):
        chunks = list(value)
    else:
        chunks = [value]

    result = []
    seen = set()
    for chunk in chunks:
        if isinstance(chunk, bool):
            continue
        if isinstance(chunk, (int, float)):
            work_id = int(chunk)
        else:
            text = str(chunk).strip()
            if not text:
                continue
            m = re.search(r"(?:artworks|illust_id=|/i/)(\d+)", text)
            if m:
                work_id = int(m.group(1))
            elif re.fullmatch(r"\d+", text):
                work_id = int(text)
            else:
                nums = re.findall(r"\d+", text)
                if not nums:
                    continue
                work_id = int(nums[-1])
        if work_id > 0 and work_id not in seen:
            seen.add(work_id)
            result.append(work_id)
    return result


def _is_generic_tag(name):
    return str(name or "").strip().lower() in GENERIC_TAGS


def _is_style_tag(name):
    low = str(name or "").lower()
    return any(keyword.lower() in low for keyword in STYLE_KEYWORDS)


# ---------------------------------------------------------------------------
# 预览：标签模式
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 预览：翻页余量
# ---------------------------------------------------------------------------

# 一次抓 pages 页却只取 limit 条时，多出来的候选不能扔 —— 扔了就等于把整页跳过，
# 而 next_url 已经翻到后面去了，那批作品再也拿不回来。
# 这里把余量存进进程内的一次性令牌，下一批先发余量，发完再回到真实 next_url。
_PREVIEW_CARRY = OrderedDict()
_PREVIEW_CARRY_TTL = 600.0
_PREVIEW_CARRY_MAX = 32
_PREVIEW_CARRY_PREFIX = "carry:"
_preview_carry_lock = threading.Lock()


def _carry_put(payload):
    token = uuid.uuid4().hex[:12]
    with _preview_carry_lock:
        _PREVIEW_CARRY[token] = {**payload, "at": time.time()}
        while len(_PREVIEW_CARRY) > _PREVIEW_CARRY_MAX:
            _PREVIEW_CARRY.popitem(last=False)
    return token


def _carry_take(token):
    with _preview_carry_lock:
        entry = _PREVIEW_CARRY.pop(token, None)
    if not entry:
        return None
    if time.time() - entry.get("at", 0) > _PREVIEW_CARRY_TTL:
        return None
    return entry


def preview_by_tag(client, payload, budget, warnings):
    tags = parse_tags(payload.get("tags"))
    if not tags:
        raise PixivError("标签模式需要至少一个标签（tags）", 400)

    seed_ids = set(parse_ids(payload.get("ids")))
    r18 = _bool(payload.get("r18"), False)
    r18_only = _bool(payload.get("r18_only"), False)
    exclude_r18g = _bool(payload.get("exclude_r18g"), True)
    blocked_authors = parse_blocked_author_ids(payload)
    work_type = str(payload.get("work_type") or "all").lower()
    sort_key = str(payload.get("sort") or "date").lower()
    sort = "popular_desc" if sort_key.startswith("popular") else "date_desc"
    limit = _clamp_int(payload.get("limit"), 1, 100, 20)
    min_bookmarks = max(0, _int(payload.get("min_bookmarks"), 0))
    pages = _clamp_int(payload.get("pages"), 1, 10, 1)
    skip_existing = _bool(payload.get("skip_existing"), False)
    cursor_raw = payload.get("cursor")
    cursor_main = ""
    cursor_manga = ""
    if isinstance(cursor_raw, dict):
        cursor_main = str(cursor_raw.get("main") or "").strip()
        cursor_manga = str(cursor_raw.get("manga") or "").strip()
    else:
        cursor_main = str(cursor_raw or "").strip()
    is_cursor = bool(cursor_main or cursor_manga)

    # 上一批没发完的余量优先发；令牌耗尽后 cursor 回到真实 next_url
    carry = None
    if cursor_main.startswith(_PREVIEW_CARRY_PREFIX):
        carry = _carry_take(cursor_main[len(_PREVIEW_CARRY_PREFIX):])
        if carry is not None:
            cursor_main = carry.get("next_main") or ""
            cursor_manga = carry.get("next_manga") or ""
            is_cursor = bool(cursor_main or cursor_manga)
        else:
            # 服务重启或令牌过期：别拿 "carry:xxx" 当 URL 去打，从头开始
            cursor_main = ""
            cursor_manga = ""
            is_cursor = False
            warnings.append("上一批剩余候选已过期（服务可能重启过），已从第一页重新开始")

    word = " ".join(tags)
    raw_illusts = []
    sort_state = {"sort": sort}

    def collect_search(search_word, page_limit, page_url=None):
        """按关键词翻页收集；热度排序不可用时自动降级为最新排序。"""
        collected_next = page_url
        for page_index in range(page_limit):
            if budget.left() <= 0:
                warnings.append("预览 API 调用次数达到上限，已停止继续翻页")
                break
            try:
                data = client.search_illust(search_word, sort=sort_state["sort"], budget=budget, page_url=collected_next)
            except PixivError as exc:
                if page_index == 0 and not collected_next and sort_state["sort"] == "popular_desc":
                    warnings.append("按热度排序不可用，已自动降级为按最新排序")
                    sort_state["sort"] = "date_desc"
                    try:
                        data = client.search_illust(search_word, sort="date_desc", budget=budget)
                    except PixivError as exc2:
                        warnings.append(f"搜索「{search_word}」失败：{exc2}")
                        return None
                elif page_index == 0:
                    raise
                else:
                    warnings.append(f"「{search_word}」第 {page_index + 1} 页获取失败：{exc}")
                    break
            raw_illusts.extend(get(data, "illusts", default=[]) or [])
            collected_next = get(data, "next_url", "nextUrl", default=None)
            if not collected_next:
                break
        return collected_next

    # cursor 表示「下一批」：只从上一批的 next_url 继续一页，避免重复和变慢。
    if carry is not None:
        # 余量已经在手上，这一批不用再打 API
        next_url = cursor_main
        next_manga = cursor_manga
    else:
        page_limit = 1 if is_cursor else pages
        if is_cursor:
            next_url = collect_search(word, 1, page_url=cursor_main or None) if cursor_main else ""
        else:
            next_url = collect_search(word, page_limit)
        next_manga = ""

        # 漫画模式额外搜索「标签 + 漫画」：第一批补搜，翻页时继续漫画搜索的 cursor。
        if work_type == "manga":
            if is_cursor:
                next_manga = (
                    collect_search(word + " 漫画", 1, page_url=cursor_manga or None)
                    if cursor_manga else ""
                ) or ""
            else:
                next_manga = collect_search(word + " 漫画", min(2, pages)) or ""

    # 去重（同一作品可能重复出现）
    unique = []
    seen = set()
    for illust in raw_illusts:
        work_id = _int(get(illust, "id", default=0))
        if work_id <= 0 or work_id in seen or work_id in seed_ids:
            continue
        seen.add(work_id)
        unique.append(illust)

    candidates_count = len(unique)
    downloaded_ids = scan_downloaded_ids()
    max_bookmarks = max([_int(get(i, "total_bookmarks", "totalBookmarks", default=0)) for i in unique], default=0)

    requested_lower = {t.lower() for t in tags}
    items = []
    for illust in unique:
        if not passes_filters(illust, r18, work_type, min_bookmarks, r18_only, exclude_r18g, blocked_authors):
            continue
        bookmarks = _int(get(illust, "total_bookmarks", "totalBookmarks", default=0))
        # score 归一化到 0~1：收藏越多越靠前，但保留基础分避免全为 0
        if max_bookmarks > 0:
            score = 0.55 + 0.45 * (bookmarks / max_bookmarks)
        else:
            score = 1.0
        match_tags = [t for t in illust_tags(illust) if t.lower() in requested_lower]
        item = build_item(illust, match_tags, score, downloaded_ids)
        if skip_existing and item["already_downloaded"]:
            continue
        items.append(item)

    items.sort(key=lambda x: (-x["score"], -x["bookmarks"]))
    # 余量先发：上一批没排进 limit 的候选接着排，不再被 next_url 甩在后面
    if carry is not None:
        items = list(carry.get("items") or []) + items
    surplus = items[limit:]
    items = items[:limit]

    if work_type == "manga":
        cursor_out = {"main": next_url or "", "manga": next_manga or ""}
        if not cursor_out["main"] and not cursor_out["manga"]:
            cursor_out = ""
    else:
        cursor_out = next_url or ""
    if surplus:
        # 还有没发完的候选：把真实 cursor 一起存进去，余量发完再回到它
        token = _carry_put({
            "items": surplus,
            "next_main": next_url or "",
            "next_manga": next_manga or "",
        })
        cursor_out = (_PREVIEW_CARRY_PREFIX + token) if work_type != "manga" else {
            "main": _PREVIEW_CARRY_PREFIX + token, "manga": ""
        }
    exhausted = not bool(cursor_out)

    return {
        "mode": "tag",
        "items": items,
        "seed": {"tags": [], "ids": sorted(seed_ids), "warnings": []},
        "candidates": candidates_count,
        "next_cursor": cursor_out,
        "exhausted": exhausted,
    }


# ---------------------------------------------------------------------------
# 预览：按作者
# ---------------------------------------------------------------------------

def preview_by_user(client, payload, budget, warnings):
    """拉某个作者的作品列表（参考 PixivUtil2 / gallery-dl 的按作者下载）。

    cursor 语义和标签模式一致：第一次抓 pages 页、只返回前 limit 条，
    余量交给同一套 carry 机制，不会因为"只显示 20 条"而跳过整页。
    """
    user_id = _int(payload.get("user_id") or payload.get("userId"), 0)
    if user_id <= 0:
        raise PixivError("按作者模式需要一个作者 ID（user_id）", 400)
    r18 = _bool(payload.get("r18"), False)
    r18_only = _bool(payload.get("r18_only"), False)
    exclude_r18g = _bool(payload.get("exclude_r18g"), True)
    blocked_authors = parse_blocked_author_ids(payload)
    work_type = str(payload.get("work_type") or "all").lower()
    limit = _clamp_int(payload.get("limit"), 1, 100, 20)
    min_bookmarks = max(0, _int(payload.get("min_bookmarks"), 0))
    pages = _clamp_int(payload.get("pages"), 1, 10, 2)
    skip_existing = _bool(payload.get("skip_existing"), False)
    cursor_raw = payload.get("cursor")
    cursor = str(cursor_raw or "").strip()
    carry = None
    if cursor.startswith(_PREVIEW_CARRY_PREFIX):
        carry = _carry_take(cursor[len(_PREVIEW_CARRY_PREFIX):])
        if carry is None:
            warnings.append("上一批剩余候选已过期，已从第一页重新开始")

    raw_illusts = []
    next_url = ""
    if carry is not None:
        raw_illusts = list(carry.get("raw") or [])
        next_url = carry.get("next_url") or ""
    else:
        page_url = cursor or None
        for page_index in range(1 if page_url else pages):
            if budget.left() <= 0:
                warnings.append("预览 API 调用次数达到上限，已停止继续翻页")
                break
            try:
                data = client.user_illusts(user_id, page_url=page_url, budget=budget)
            except PixivError as exc:
                if page_index == 0:
                    raise
                warnings.append(f"作者 {user_id} 第 {page_index + 1} 页获取失败：{exc}")
                break
            raw_illusts.extend(get(data, "illusts", default=[]) or [])
            page_url = get(data, "next_url", "nextUrl", default=None)
            next_url = page_url or ""
            if not page_url:
                break

    unique = []
    seen = set()
    for illust in raw_illusts:
        work_id = _int(get(illust, "id", default=0))
        if work_id <= 0 or work_id in seen:
            continue
        seen.add(work_id)
        unique.append(illust)

    downloaded_ids = scan_downloaded_ids()
    items = []
    for illust in unique:
        if not passes_filters(illust, r18, work_type, min_bookmarks, r18_only, exclude_r18g, blocked_authors):
            continue
        item = build_item(illust, [], 1.0, downloaded_ids)
        if skip_existing and item["already_downloaded"]:
            continue
        items.append(item)
    items.sort(key=lambda entry: entry.get("create_date") or "", reverse=True)

    if carry is not None:
        items = list(carry.get("items") or []) + items
    surplus = items[limit:]
    items = items[:limit]
    cursor_out = next_url or ""
    if surplus:
        token = _carry_put({"items": surplus, "raw": [], "next_url": next_url or ""})
        cursor_out = _PREVIEW_CARRY_PREFIX + token

    return {
        "mode": "user",
        "items": items,
        "seed": {"tags": [], "ids": [user_id], "warnings": []},
        "candidates": len(unique),
        "next_cursor": cursor_out,
        "exhausted": not bool(cursor_out),
    }


# ---------------------------------------------------------------------------
# 预览：逛逛（排行 / 新作 / 关注）
# ---------------------------------------------------------------------------

# 与 carry 令牌区分：这个是"下一页从哪开始"的状态，直接编码在 cursor 里，无状态
BROWSE_STATE_PREFIX = "state:"


def _browse_state_encode(state):
    raw = json.dumps(state, separators=(",", ":")).encode("utf-8")
    return BROWSE_STATE_PREFIX + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _browse_state_decode(cursor):
    if not str(cursor).startswith(BROWSE_STATE_PREFIX):
        return None
    payload = str(cursor)[len(BROWSE_STATE_PREFIX):]
    payload += "=" * (-len(payload) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")).decode("utf-8"))
    except Exception:  # noqa: BLE001 - 非法 cursor 当作从头开始
        return None
    return data if isinstance(data, dict) else None


BROWSE_SOURCES = ("recommended", "ranking", "new", "follow", "users", "following", "tag", "ai_tag")


def _build_user_card(preview):
    """把 user_previews 的一条转成前端画师卡。"""
    user = get(preview, "user", default={}) or {}
    if not user and _int(get(preview, "id", default=0)) > 0:
        # /v1/user/following 直接返回 user 对象，不是 user_previews
        user = preview
    images = get(user, "profile_image_urls", "profileImageUrls", default={}) or {}
    thumb = images.get("medium") or images.get("px_170x170") or ""
    illusts = get(preview, "illusts", default=[]) or get(user, "illusts", default=[]) or []
    samples = [illust_thumb_url(item) for item in illusts[:3] if isinstance(item, dict)]
    return {
        "id": _int(get(user, "id", default=0)),
        "name": str(get(user, "name", default="") or ""),
        "account": str(get(user, "account", default="") or ""),
        "thumb": "/api/thumb?u=" + urllib.parse.quote(str(thumb), safe="") if thumb else "",
        "samples": samples,
        "preview_count": len(illusts),
    }


def _browse_fetch(client, source, state, tag, ranking_mode, budget):
    """按来源取一页数据（统一封装，翻页状态放在 state 里）。"""
    page_url = state.get("next_url") or None
    if source == "ranking":
        return client.illust_ranking(ranking_mode, state.get("offset", 0), budget=budget)
    if source == "recommended":
        return client.illust_recommended(page_url, state.get("offset", 0), budget=budget)
    if source == "new":
        return client.illust_new(state.get("max_id") or None, budget=budget)
    if source == "follow":
        if page_url:
            # /v2/illust/follow 会带 next_url；不顺着它翻会一直拿第一页，
            # 下一批全是重复 → 前端误判“到底了”
            return client.api_get(page_url, budget=budget)
        return client.illust_follow(state.get("offset", 0), budget=budget)
    if source == "users":
        return client.user_recommended(page_url, state.get("offset", 0), budget=budget)
    if source == "following":
        client_user = STATE.client.user if STATE.client else None
        user = client_user if isinstance(client_user, dict) else {}
        user_id = _int(user.get("id", 0))
        if user_id <= 0:
            raise PixivError("请先连接账号，再查看关注的画师", 400)
        return client.user_following(user_id, state.get("offset", 0), budget=budget)
    if page_url:
        return client.search_illust(tag, budget=budget, page_url=page_url)
    return client.search_illust(tag, sort="date_desc", budget=budget)


AI_BROWSE_TAGS = ("AI生成", "AIイラスト")


def _browse_ai_tag(client, state, budget, warnings):
    """「AI 标签」：按 AI 标签搜索，只留 AI 作品。

    注意：Pixiv 不为 AI 作品提供相关推荐（related 返回 0 条），普通作品的
    相关里也不会混进 AI 作品，所以这里只能走标签搜索，而不是 related。
    """
    tags = list(AI_BROWSE_TAGS)
    tag_index = int(state.get("tag_index") or 0)
    if tag_index >= len(tags):
        return [], {}
    word = tags[tag_index]
    page_url = state.get("next_url") or None
    if budget.left() <= 0:
        warnings.append("预览 API 调用次数达到上限，已停止继续翻页")
        return [], {}
    data = client.search_illust(word, sort="date_desc", page_url=page_url, budget=budget)
    illusts = get(data, "illusts", default=[]) or []
    next_url = get(data, "next_url", "nextUrl", default=None)
    if next_url:
        state["next_url"] = next_url
    else:
        # 这个标签翻到底了，换下一个 AI 标签；都翻完就到底
        next_index = tag_index + 1
        state.pop("next_url", None)
        if next_index >= len(tags):
            state = {}
        else:
            state["tag_index"] = next_index
    raw = [illust for illust in illusts if is_ai_work(illust)]
    return raw, state

def preview_by_browse(client, payload, budget, warnings):
    """像逛 P 站一样浏览：为你推荐 / 排行榜 / 新作 / 关注 / 推荐画师 / 标签。

    只读接口，不动账号数据；翻页状态编码进 cursor，余量仍走 carry 机制。
    """
    source = str(payload.get("source") or "recommended").lower()
    if source not in BROWSE_SOURCES:
        source = "recommended"
    tag = str(payload.get("tag") or "").strip()
    if source == "tag" and not tag:
        source = "recommended"
    ranking_mode = str(payload.get("ranking_mode") or "day").lower()
    if ranking_mode not in RANKING_MODES:
        ranking_mode = "day"
    r18 = _bool(payload.get("r18"), False)
    r18_only = _bool(payload.get("r18_only"), False)
    exclude_r18g = _bool(payload.get("exclude_r18g"), True)
    blocked_authors = parse_blocked_author_ids(payload)
    work_type = str(payload.get("work_type") or "all").lower()
    limit = _clamp_int(payload.get("limit"), 1, 100, 20)
    min_bookmarks = max(0, _int(payload.get("min_bookmarks"), 0))
    pages = _clamp_int(payload.get("pages"), 1, 10, 2)
    skip_existing = _bool(payload.get("skip_existing"), False)
    cursor = str(payload.get("cursor") or "").strip()

    carry = None
    state = {}
    if cursor.startswith(_PREVIEW_CARRY_PREFIX):
        carry = _carry_take(cursor[len(_PREVIEW_CARRY_PREFIX):])
        if carry is None:
            warnings.append("上一批剩余候选已过期，已从头重新开始")
    elif cursor:
        decoded = _browse_state_decode(cursor)
        if decoded is None:
            warnings.append("浏览位置已失效，已从头重新开始")
        else:
            state = decoded

    raw_illusts = []
    users = []
    if carry is not None:
        raw_illusts = list(carry.get("raw") or [])
        users = list(carry.get("users") or [])
        state = carry.get("state") or {}
    elif source == "ai_tag":
        raw_illusts, state = _browse_ai_tag(client, state, budget, warnings)
    else:
        seen = set()
        seen_users = set()
        for page_index in range(pages):
            if budget.left() <= 0:
                warnings.append("预览 API 调用次数达到上限，已停止继续翻页")
                break
            try:
                data = _browse_fetch(client, source, state, tag, ranking_mode, budget)
            except PixivError as exc:
                if page_index == 0:
                    if source == "ranking" and "400" in str(exc):
                        raise PixivError(
                            f"这个榜单 Pixiv 暂时没返回数据（{exc}）。换一个榜单或稍后再试。",
                            exc.status or 502,
                        ) from exc
                    raise
                warnings.append(f"第 {page_index + 1} 页获取失败：{exc}")
                break

            next_url = get(data, "next_url", "nextUrl", default=None)
            if next_url:
                state["next_url"] = next_url
            else:
                state.pop("next_url", None)

            if source in ("users", "following"):
                previews = get(data, "user_previews", "userPreviews", default=None)
                if previews is None:
                    previews = get(data, "users", default=[]) or []
                fresh = 0
                for preview in previews:
                    if not isinstance(preview, dict):
                        continue
                    card = _build_user_card(preview)
                    if card["id"] <= 0 or card["id"] in seen_users:
                        continue
                    seen_users.add(card["id"])
                    users.append(card)
                    fresh += 1
                if not previews or fresh == 0:
                    state = {}
                    break
                if not next_url:
                    state["offset"] = int(state.get("offset", 0)) + 30
                continue

            illusts = get(data, "illusts", default=[]) or []
            fresh = 0
            for illust in illusts:
                work_id = _int(get(illust, "id", default=0))
                if work_id <= 0 or work_id in seen:
                    continue
                seen.add(work_id)
                raw_illusts.append(illust)
                fresh += 1
            if source == "new" and illusts:
                last_id = _int(get(illusts[-1], "id", default=0))
                if last_id > 0:
                    state["max_id"] = last_id
            elif not next_url:
                # 没有 next_url 的接口（榜单/关注）用 offset 往前推
                state["offset"] = int(state.get("offset", 0)) + 30
            if not illusts or fresh == 0:
                # 翻到头了
                state = {}
                break

    downloaded_ids = scan_downloaded_ids()
    items = []
    for illust in raw_illusts:
        if not passes_filters(illust, r18, work_type, min_bookmarks, r18_only, exclude_r18g, blocked_authors):
            continue
        item = build_item(illust, [], 1.0, downloaded_ids)
        if skip_existing and item["already_downloaded"]:
            continue
        items.append(item)

    if carry is not None:
        items = list(carry.get("items") or []) + items
    surplus = items[limit:]
    items = items[:limit]

    if source in ("users", "following"):
        surplus_users = users[limit:]
        users = users[:limit]
    else:
        surplus_users = []
        users = []

    if surplus or surplus_users:
        token = _carry_put({
            "items": surplus,
            "users": surplus_users,
            "raw": [],
            "state": state,
        })
        cursor_out = _PREVIEW_CARRY_PREFIX + token
    elif state:
        cursor_out = _browse_state_encode(state)
    else:
        cursor_out = ""

    return {
        "mode": "browse",
        "source": source,
        "ranking_mode": ranking_mode if source == "ranking" else "",
        "tag": tag if source == "tag" else "",
        "items": items,
        "users": users,
        "seed": {"tags": [], "ids": [], "warnings": []},
        "candidates": len(raw_illusts) or len(users),
        "next_cursor": cursor_out,
        "exhausted": not bool(cursor_out),
    }


# 热门标签缓存：逛的时候会反复点，没必要每次都打接口
_TRENDING_CACHE = {"at": 0.0, "items": []}
_TRENDING_TTL = 600.0
_TRENDING_LOCK = threading.RLock()


def api_trending_tags(force=False):
    now = time.time()
    with _TRENDING_LOCK:
        if not force and _TRENDING_CACHE["items"] and now - _TRENDING_CACHE["at"] < _TRENDING_TTL:
            return {"ok": True, "tags": list(_TRENDING_CACHE["items"]), "cached": True}
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]
    data = STATE.client.trending_tags(budget=ApiBudget(2))
    tags = []
    for entry in get(data, "trend_tags", default=[]) or []:
        if not isinstance(entry, dict):
            continue
        name = str(get(entry, "tag", "name", default="") or "").strip()
        if not name:
            continue
        illust = get(entry, "illust", default={}) or {}
        tags.append({
            "tag": name,
            "translated": str(get(entry, "translated_name", "translatedName", default="") or ""),
            "thumb": illust_thumb_url(illust) if isinstance(illust, dict) and illust else "",
        })
    with _TRENDING_LOCK:
        _TRENDING_CACHE["at"] = now
        _TRENDING_CACHE["items"] = tags
    return {"ok": True, "tags": tags, "cached": False}


def api_illust_peek(illust_id):
    """作品详情：给"逛"的时候看大图用，不下载任何东西。"""
    work_id = _int(illust_id, 0)
    if work_id <= 0:
        raise PixivError("作品 ID 无效", 400)
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]
    detail = STATE.client.illust_detail(work_id, budget=ApiBudget(2))
    pages = []
    for index, page in enumerate(build_pages(detail)[:40]):
        url = str(page.get("original") or page.get("fallback") or "")
        if not url:
            continue
        pages.append({
            "page": index,
            "url": url,
            "thumb": "/api/thumb?u=" + urllib.parse.quote(url, safe=""),
        })
    return {
        "ok": True,
        "item": build_item(detail, [], 1.0, scan_downloaded_ids()),
        "pages": pages,
        "tags": illust_tags(detail),
        "author": illust_author(detail),
    }


def api_illust_raw(illust_id):
    """作品的原始数据：Pixiv ``/v1/illust/detail`` 原样返回，供页面核对字段。"""
    work_id = _int(illust_id, 0)
    if work_id <= 0:
        raise PixivError("作品 ID 无效", 400)
    _ensure_client_token()
    payload = STATE.client.illust_detail_raw(work_id, budget=ApiBudget(4))
    if not isinstance(payload, dict):
        raise PixivError("接口返回的数据格式不对", 502)
    return {"ok": True, "id": work_id, "data": payload}


# ---------------------------------------------------------------------------
# 逛逛：扫描作品第一页的 AI 痕迹
# ---------------------------------------------------------------------------

BROWSE_SCAN_MAX = 20
BROWSE_SCAN_CACHE = {}          # work_id -> 结果（进程内，图片内容不会变）
BROWSE_SCAN_LOCK = threading.RLock()
_BROWSE_SCAN_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="browse-scan")


def _png_text_only(data):
    """从 PNG 开头取出文字块，拼成 1x1 小图交给检查器；还没读到像素数据就返回 None。

    思路参考 deepestevan/pixiv-ai-metadata-scanner（只读文件头）。
    """
    signature = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(signature):
        return None

    def chunk(kind, body):
        return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")

    offset, kept = 8, []
    while offset + 12 <= len(data):
        size = int.from_bytes(data[offset:offset + 4], "big")
        kind = data[offset + 4:offset + 8]
        if kind == b"IDAT":
            if not kept:
                return None
            header = chunk(b"IHDR", (1).to_bytes(4, "big") * 2 + bytes((8, 2, 0, 0, 0)))
            return (signature + header + b"".join(kept)
                    + chunk(b"IDAT", zlib.compress(bytes(4))) + chunk(b"IEND", b""))
        if kind in (b"tEXt", b"iTXt", b"zTXt", b"eXIf"):
            kept.append(data[offset:offset + 12 + size])
        offset += 12 + size
    return None


def _inspect_bytes(data, suffix):
    fd, temp_path = tempfile.mkstemp(prefix="browse-scan-", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        return dict(_inspect_image(temp_path) or {})
    finally:
        _silent_remove(temp_path)


def _scan_fetch_bytes(url, timeout=20, early=None):
    """下载一页原图（用于扫描），有大小上限。early 在读到开头后判断能否提前结束。"""
    session = build_http_session()
    try:
        response = session.get(url, headers=IMG_HEADERS, timeout=(8, timeout), stream=True)
    except requests.RequestException as exc:
        raise PixivError(f"下载失败：{exc}", 502) from exc
    try:
        if response.status_code != 200:
            raise PixivError(f"下载失败：HTTP {response.status_code}", 502)
        content_type = str(response.headers.get("Content-Type") or "")
        if content_type and not content_type.startswith("image/"):
            raise PixivError(f"返回的不是图片（{content_type}）", 502)
        chunks = []
        total = 0
        for chunk in response.iter_content(65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > MAX_LOCAL_UPLOAD:
                raise PixivError("图片过大，已跳过", 413)
            chunks.append(chunk)
            if early and total >= 256 * 1024:
                head = b"".join(chunks)
                if early(head):
                    return head
                early = None  # 只试一次，没命中就接着下完整张
        return b"".join(chunks)
    finally:
        response.close()


def _residue_detail(result):
    """把完整元数据收成一个可展开的对象，供页面「查看数据残留」用。"""
    fields = {}
    for name, value in (result.get("fields") or {}).items():
        fields[str(name)] = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return {
        "format": str(result.get("format") or ""),
        "has_metadata": bool(result.get("has_metadata")),
        "damaged": bool(result.get("damaged")),
        "fields": fields,
        "evidence": str(result.get("evidence") or ""),
        "markers": [str(m) for m in (result.get("generation_markers") or [])],
        "notes": [str(n) for n in (result.get("notes") or [])][:10],
        "field_count": len(fields),
        "exposure": describe_exposure(fields, result.get("generation_markers") or []),
    }


def _scan_and_inspect(work_id, url, quick=False):
    """下载第一页并做文本/隐写深扫，返回精简结论和完整残留数据。

    quick=True 时先读 256KB 的文件头；如果 PNG 文本块里已经明确命中 AI
    标记，就返回一份 partial 结果，点击「查看完整数据」时再补齐 LSB /
    Alpha 深扫。没有在头部命中的 PNG 仍会完整下载，避免漏掉隐写内容。
    """
    suffix = os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower() or ".png"
    if suffix not in ALLOWED_UPLOAD_EXT:
        suffix = ".png"
    found = {}
    partial = False
    if quick:
        def early(head):
            small = _png_text_only(head)
            verdict = _inspect_bytes(small, ".png") if small else {}
            if verdict.get("has_ai_markers"):
                found.update(verdict)
            return bool(found)

        data = _scan_fetch_bytes(url, early=early)
        if found:
            result = dict(found)
            partial = True
        else:
            result = _inspect_bytes(data, suffix)
    else:
        data = _scan_fetch_bytes(url)
        result = _inspect_bytes(data, suffix)
    family, model = detect_model_family(result.get("fields"))
    if family != "unknown":
        result["evidence"] = f"{ {'anima': 'Anima', 'sdxl': 'SDXL 系'}[family]} · {model}　{result.get('evidence') or ''}"
    return {
        "id": work_id,
        "ok": bool(result.get("ok")),
        "ai": bool(result.get("has_ai_markers")),
        "markers": [str(m) for m in (result.get("generation_markers") or [])][:10],
        "evidence": str(result.get("evidence") or "")[:200],
        "field_count": len(result.get("fields") or {}),
        "damaged": bool(result.get("damaged")),
        "bytes": len(data),
        "error": str(result.get("error") or ""),
        "partial": partial,
        "detail": _residue_detail(result),
    }


def api_browse_scan(payload):
    """给"逛逛"里已加载的作品扫描第一页：有 AI 痕迹就标出来。

    结果按作品 ID 缓存，重复扫同一批是秒回。
    """
    if _inspect_image is None:
        raise PixivError("metadata_inspect.py 未加载，无法扫描", 500)
    ids = parse_ids(payload.get("ids"))[:BROWSE_SCAN_MAX]
    quick = _bool(payload.get("quick"), False)
    if not ids:
        raise PixivError("请提供要扫描的作品 ID", 400)
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]

    started = time.time()
    results = {}
    pending = []
    with BROWSE_SCAN_LOCK:
        for work_id in ids:
            cached = BROWSE_SCAN_CACHE.get(work_id)
            if cached and not (not quick and cached.get("partial")):
                entry = dict(cached)
                entry["cached"] = True
                results[str(work_id)] = entry
            else:
                pending.append(work_id)

    # 第一段：串行拿详情（API 客户端不是线程安全的），收集第一页地址
    urls = {}
    for work_id in pending:
        try:
            detail = STATE.client.illust_detail(work_id, budget=ApiBudget(2))
        except PixivError as exc:
            results[str(work_id)] = {
                "id": work_id, "ok": False, "ai": False, "error": exc.message,
            }
            continue
        pages = build_pages(detail)
        if not pages:
            results[str(work_id)] = {
                "id": work_id, "ok": False, "ai": False, "error": "没有可下载的页面",
            }
            continue
        if str(pages[0].get("kind") or "") == "ugoira" or str(
            get(detail, "type", default="") or ""
        ).lower() == "ugoira":
            results[str(work_id)] = {
                "id": work_id, "ok": False, "ai": False, "error": "动图（ugoira）跳过",
            }
            continue
        url = str(pages[0].get("original") or pages[0].get("fallback") or "")
        if not url:
            results[str(work_id)] = {
                "id": work_id, "ok": False, "ai": False, "error": "没有原图地址",
            }
            continue
        urls[work_id] = url

    # 第二段：并行下载 + 检查
    if urls:
        futures = {
            _BROWSE_SCAN_POOL.submit(_scan_and_inspect, work_id, url, quick): work_id
            for work_id, url in urls.items()
        }
        for future in as_completed(futures):
            work_id = futures[future]
            try:
                results[str(work_id)] = future.result()
            except Exception as exc:  # noqa: BLE001 - 单个失败不影响整批
                results[str(work_id)] = {
                    "id": work_id, "ok": False, "ai": False, "error": str(exc),
                }

    with BROWSE_SCAN_LOCK:
        for key, value in results.items():
            if value.get("ok"):
                old = BROWSE_SCAN_CACHE.get(int(key))
                # 快速头部结果不能覆盖已经拿到的完整深扫结果。
                if value.get("partial") and old and not old.get("partial"):
                    continue
                BROWSE_SCAN_CACHE[int(key)] = {k: v for k, v in value.items() if k != "cached"}
        dlq.remember(sys.modules[__name__], {k: v.get("ai") for k, v in results.items() if v.get("ok")})
        if len(BROWSE_SCAN_CACHE) > 2000:
            BROWSE_SCAN_CACHE.clear()

    return {
        "ok": True,
        "results": results,
        "scanned": len(urls),
        "skipped": len(ids) - len(urls),
        "elapsed_ms": int((time.time() - started) * 1000),
    }


def clear_browse_scan_cache():
    """启动时清空上次的逛逛扫描结果缓存。"""
    with BROWSE_SCAN_LOCK:
        count = len(BROWSE_SCAN_CACHE)
        BROWSE_SCAN_CACHE.clear()
    return count


def _ensure_client_token():
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]
    if not STATE.client.refresh_token:
        raise PixivError("尚未连接 Pixiv，请先填写 refresh_token", 401)
    STATE.client.ensure_token()


def api_bookmark(payload):
    """收藏作品到 Pixiv（公开 / 私密），收藏后能在 P 站收藏夹里看到。"""
    work_id = _int(payload.get("id") or payload.get("illust_id"), 0)
    if work_id <= 0:
        raise PixivError("作品 ID 无效", 400)
    restrict = "private" if str(payload.get("restrict") or "").lower() == "private" else "public"
    _ensure_client_token()
    STATE.client.illust_bookmark_add(work_id, restrict=restrict, budget=ApiBudget(2))
    safe_print(f"[收藏] 作品 {work_id} → {restrict}", flush=True)
    return {"ok": True, "id": work_id, "restrict": restrict}


def api_pbm(payload):
    """P 站收藏：取消收藏，或分页读取自己的公开 / 私密收藏。"""
    _ensure_client_token()
    if payload.get("action") == "remove":
        work_id = _int(payload.get("id"), 0)
        if work_id <= 0:
            raise PixivError("作品 ID 无效", 400)
        STATE.client.illust_bookmark_delete(work_id, budget=ApiBudget(2))
        return {"ok": True}
    restrict = "private" if str(payload.get("restrict") or "").lower() == "private" else "public"
    params = {"user_id": int((STATE.client.user or {}).get("id") or 0), "restrict": restrict}
    if not params["user_id"]:
        raise PixivError("还没有读到账号信息，请重新连接账号", 401)
    if payload.get("next"):
        params["max_bookmark_id"] = str(payload["next"])
    data = STATE.client.api_get("/v1/user/bookmarks/illust", params=params, budget=ApiBudget(2))
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(data.get("next_url") or "").query)
    return {"ok": True, "restrict": restrict,
            "items": [build_item(i, [], 1.0, set()) for i in data.get("illusts") or []],
            "next": (query.get("max_bookmark_id") or [""])[0]}


def api_user_profile(payload):
    """作者头像和关注状态；只给了作品 ID 时先查出作者。"""
    user_id = _int(payload.get("user_id"), 0)
    work_id = _int(payload.get("work_id"), 0)
    _ensure_client_token()
    if user_id <= 0 and work_id > 0:
        user_id = illust_author(STATE.client.illust_detail(work_id, budget=ApiBudget(2)))["id"]
    if user_id <= 0:
        raise PixivError("画师 ID 无效", 400)
    data = STATE.client.user_detail(user_id, budget=ApiBudget(2))
    user = data.get("user") or {}
    profile = data.get("profile") or {}
    avatar = (user.get("profile_image_urls") or {}).get("medium") or ""
    return {
        "ok": True, "id": user_id, "name": str(user.get("name") or ""),
        "followed": bool(user.get("is_followed")),
        "avatar": "/api/thumb?u=" + urllib.parse.quote(avatar, safe="") if avatar else "",
        "total": _int(profile.get("total_illusts"), 0) + _int(profile.get("total_manga"), 0),
    }


def api_user_follow(payload):
    """关注画师（公开 / 私密），关注后能在 P 站的关注列表里看到。"""
    user_id = _int(payload.get("user_id") or payload.get("id"), 0)
    if user_id <= 0:
        raise PixivError("画师 ID 无效", 400)
    restrict = "private" if str(payload.get("restrict") or "").lower() == "private" else "public"
    _ensure_client_token()
    if payload.get("remove"):
        STATE.client.user_follow_delete(user_id, budget=ApiBudget(2))
        return {"ok": True, "user_id": user_id, "followed": False}
    STATE.client.user_follow_add(user_id, restrict=restrict, budget=ApiBudget(2))
    safe_print(f"[关注] 画师 {user_id} → {restrict}", flush=True)
    return {"ok": True, "user_id": user_id, "restrict": restrict}


# ---------------------------------------------------------------------------
# 界面背景图（存在 输出/.ui/，只在本机）
# ---------------------------------------------------------------------------

UI_SUBDIR = ".ui"
BACKGROUND_MAX_BYTES = 16 * 1024 * 1024
BACKGROUND_EXT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


def _ui_dir():
    target = os.path.join(STATE.output_dir, UI_SUBDIR)
    os.makedirs(target, exist_ok=True)
    return target


def _sniff_image_ext(raw):
    """按文件头判断图片类型，避免把任意文件当背景。"""
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if raw.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return ".webp"
    return ""


def find_ui_background():
    target = _ui_dir()
    for ext in BACKGROUND_EXT_TYPES:
        path = os.path.join(target, "background" + ext)
        if os.path.isfile(path):
            return path
    return ""


def api_ui_background_set(raw, filename=""):
    if not raw:
        raise PixivError("没有收到图片数据", 400)
    if len(raw) > BACKGROUND_MAX_BYTES:
        raise PixivError("图片太大（上限 16MB）", 400)
    ext = _sniff_image_ext(raw)
    if not ext:
        raise PixivError("只支持 PNG / JPG / GIF / WEBP 图片", 400)
    folder = _ui_dir()
    for name in os.listdir(folder):
        if name.startswith("background."):
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass
    path = os.path.join(folder, "background" + ext)
    with open(path, "wb") as handle:
        handle.write(raw)
    safe_print(f"[界面] 背景图已保存：{path}（{len(raw) // 1024} KB）", flush=True)
    return {"ok": True, "bytes": len(raw), "ext": ext}


def api_ui_background_clear():
    folder = _ui_dir()
    removed = 0
    for name in os.listdir(folder):
        if name.startswith("background."):
            try:
                os.remove(os.path.join(folder, name))
                removed += 1
            except OSError:
                pass
    safe_print(f"[界面] 已清除背景图（{removed} 个文件）", flush=True)
    return {"ok": True, "removed": removed}


UI_PRESET_LIMIT = 3
UI_PRESET_SETTING_KEYS = ("blur", "glassBlur", "maskBlur", "cardAlpha", "btnAlpha", "font")
BUILTIN_UI_PRESET_ID = "38a16019"
UI_PRESET_RETIRED_IDS = {"5fe3a741"}  # 2.0 安装包自带的旧版「雾」，3.0 由内置预设接管
BUILTIN_UI_PRESET_BG = os.path.join(WEB_DIR, "backgrounds", "mist.jpg")
BUILTIN_UI_PRESET_SETTINGS = {
    "blur": 4, "glassBlur": 4, "maskBlur": 2,
    "cardAlpha": 0.59, "btnAlpha": 0.59, "font": "default",
}


def _preset_root():
    folder = os.path.join(_ui_dir(), "presets")
    os.makedirs(folder, exist_ok=True)
    return folder


def _preset_bg_path(folder):
    for ext in BACKGROUND_EXT_TYPES:
        path = os.path.join(folder, "background" + ext)
        if os.path.isfile(path):
            return path
    return ""


def _read_preset_meta(folder):
    meta_path = os.path.join(folder, "meta.json")
    try:
        with open(meta_path, "r", encoding="utf-8") as handle:
            meta = json.load(handle)
    except (OSError, ValueError):
        return None
    return meta if isinstance(meta, dict) else None


def _list_presets():
    root = _preset_root()
    presets = []
    for name in os.listdir(root):
        folder = os.path.join(root, name)
        if not os.path.isdir(folder):
            continue
        meta = _read_preset_meta(folder)
        if not meta:
            continue
        if str(meta.get("id") or name) in {BUILTIN_UI_PRESET_ID, *UI_PRESET_RETIRED_IDS}:
            continue  # 同 id 的本机预设已被内置版本接管
        presets.append({
            "id": str(meta.get("id") or name),
            "name": str(meta.get("name") or "未命名"),
            "created": float(meta.get("created") or 0),
            "hasBg": bool(_preset_bg_path(folder)),
            "settings": meta.get("settings") if isinstance(meta.get("settings"), dict) else {},
        })
    presets.sort(key=lambda item: item.get("created") or 0)
    return _builtin_ui_presets() + presets


def _clean_preset_settings(settings):
    result = {}
    if not isinstance(settings, dict):
        return result
    for key in ("blur", "glassBlur", "maskBlur"):
        value = settings.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            result[key] = int(max(0, min(24, round(value))))
    for key in ("cardAlpha", "btnAlpha"):
        value = settings.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            result[key] = round(max(0.0, min(1.0, float(value))), 3)
    font = str(settings.get("font") or "default")
    result["font"] = "kuaile" if font == "kuaile" else "default"
    return result


def _builtin_ui_presets():
    return [{
        "id": BUILTIN_UI_PRESET_ID,
        "name": "雾",
        "created": 0,
        "hasBg": os.path.isfile(BUILTIN_UI_PRESET_BG),
        "settings": dict(BUILTIN_UI_PRESET_SETTINGS),
        "builtin": True,
    }]


def api_ui_presets_list():
    return {"ok": True, "limit": UI_PRESET_LIMIT, "defaultId": BUILTIN_UI_PRESET_ID, "presets": _list_presets()}


def api_ui_presets_save(payload):
    name = str(payload.get("name") or "").strip()[:24] or "未命名"
    settings = _clean_preset_settings(payload.get("settings"))
    if sum(1 for preset in _list_presets() if not preset.get("builtin")) >= UI_PRESET_LIMIT:
        raise PixivError(f"最多保存 {UI_PRESET_LIMIT} 个预设，先删一个再存", 400)
    preset_id = uuid.uuid4().hex[:8]
    folder = os.path.join(_preset_root(), preset_id)
    os.makedirs(folder, exist_ok=True)
    current_bg = find_ui_background()
    if current_bg:
        ext = os.path.splitext(current_bg)[1].lower() or ".png"
        shutil.copyfile(current_bg, os.path.join(folder, "background" + ext))
    meta = {
        "id": preset_id,
        "name": name,
        "created": time.time(),
        "settings": settings,
    }
    with open(os.path.join(folder, "meta.json"), "w", encoding="utf-8") as handle:
        json.dump(meta, handle, ensure_ascii=False, indent=2)
    safe_print(f"[界面] 已保存外观预设「{name}」（{preset_id}）", flush=True)
    return {"ok": True, "id": preset_id, "presets": _list_presets()}


def api_ui_presets_apply(payload):
    preset_id = re.sub(r"[^0-9a-fA-F]", "", str(payload.get("id") or ""))
    if not preset_id:
        raise PixivError("预设 ID 无效", 400)
    builtin = next((p for p in _builtin_ui_presets() if p["id"] == preset_id), None)
    if builtin:
        meta = {"name": builtin["name"], "settings": builtin["settings"]}
        preset_bg = BUILTIN_UI_PRESET_BG if builtin.get("hasBg") else ""
    else:
        folder = os.path.join(_preset_root(), preset_id)
        meta = _read_preset_meta(folder)
        if not meta:
            raise PixivError("预设不存在", 404)
        preset_bg = _preset_bg_path(folder)
    if preset_bg:
        for name in os.listdir(_ui_dir()):
            if name.startswith("background."):
                try:
                    os.remove(os.path.join(_ui_dir(), name))
                except OSError:
                    pass
        ext = os.path.splitext(preset_bg)[1].lower() or ".png"
        shutil.copyfile(preset_bg, os.path.join(_ui_dir(), "background" + ext))
    safe_print(f"[界面] 已应用外观预设「{meta.get('name')}」", flush=True)
    return {
        "ok": True,
        "settings": _clean_preset_settings(meta.get("settings")),
        "hasBg": bool(preset_bg),
    }


def api_ui_presets_delete(payload):
    preset_id = re.sub(r"[^0-9a-fA-F]", "", str(payload.get("id") or ""))
    if not preset_id:
        raise PixivError("预设 ID 无效", 400)
    if preset_id == BUILTIN_UI_PRESET_ID:
        raise PixivError("内置预设不能删除", 400)
    folder = os.path.join(_preset_root(), preset_id)
    if os.path.isdir(folder):
        shutil.rmtree(folder, ignore_errors=True)
    return {"ok": True, "presets": _list_presets()}


# ---------------------------------------------------------------------------
# 预览：只取指定作品
# ---------------------------------------------------------------------------

def preview_by_ids(client, payload, budget, warnings):
    """只取指定的作品 ID，不做任何相似度检索。

    对应朋友提的"我只想弄这两个"：给几个 ID，就返回这几个，
    没删/没隐藏就一定能拿到；单个 ID 失败不影响其它。
    """
    ids = parse_ids(payload.get("ids"))[:MAX_IDS_PREVIEW]
    if not ids:
        raise PixivError("请提供至少一个作品 ID", 400)
    skip_existing = _bool(payload.get("skip_existing"), False)
    r18 = _bool(payload.get("r18"), False)
    r18_only = _bool(payload.get("r18_only"), False)
    exclude_r18g = _bool(payload.get("exclude_r18g"), True)
    blocked_authors = parse_blocked_author_ids(payload)
    work_type = str(payload.get("work_type") or "all").lower()
    min_bookmarks = max(0, _int(payload.get("min_bookmarks"), 0))
    downloaded_ids = scan_downloaded_ids()
    items = []
    errors = []
    filtered = []
    for work_id in ids:
        if budget.left() <= 0:
            warnings.append(f"API 调用次数达到上限，剩余 {len(ids) - len(items) - len(errors) - len(filtered)} 个 ID 未获取")
            break
        try:
            detail = client.illust_detail(work_id, budget=budget)
        except PixivError as exc:
            errors.append({"id": work_id, "message": exc.message})
            continue
        if not passes_filters(detail, r18, work_type, min_bookmarks, r18_only, exclude_r18g, blocked_authors):
            filtered.append({"id": work_id, "reason": "不符合当前筛选（R-18 / R-18G / 拉黑作者 / 类型 / 收藏数）"})
            continue
        item = build_item(detail, [], 1.0, downloaded_ids)
        if skip_existing and item["already_downloaded"]:
            continue
        items.append(item)
    if filtered:
        warnings.append(f"{len(filtered)} 个作品被当前筛选排除")
    if errors:
        warnings.append(f"{len(errors)} 个作品 ID 获取失败")
    return {
        "mode": "ids",
        "items": items,
        "errors": errors,
        "filtered": filtered,
        "seed": {"tags": [], "ids": ids, "warnings": []},
        "candidates": len(ids),
        "next_cursor": "",
        "exhausted": True,
    }


# 一次最多取多少个指定作品（每个都要一次详情请求）
MAX_IDS_PREVIEW = 100


# ---------------------------------------------------------------------------
# 预览：相似模式
# ---------------------------------------------------------------------------

def preview_by_similar(client, payload, budget, warnings):
    seed_ids_requested = parse_ids(payload.get("ids"))
    if not seed_ids_requested:
        raise PixivError("相似模式需要至少一个作品 ID（ids）", 400)
    seed_ids_requested = seed_ids_requested[:10]

    r18 = _bool(payload.get("r18"), False)
    r18_only = _bool(payload.get("r18_only"), False)
    exclude_r18g = _bool(payload.get("exclude_r18g"), True)
    blocked_authors = parse_blocked_author_ids(payload)
    work_type = str(payload.get("work_type") or "all").lower()
    limit = _clamp_int(payload.get("limit"), 1, 100, 20)
    min_bookmarks = max(0, _int(payload.get("min_bookmarks"), 0))
    seed_tag_limit = _clamp_int(payload.get("seed_tag_limit"), 1, 12, 6)
    include_related = _bool(payload.get("include_related"), True)
    skip_existing = _bool(payload.get("skip_existing"), False)

    # 1) 取种子作品详情
    seed_illusts = []
    seed_ids_used = []
    for work_id in seed_ids_requested:
        if budget.left() <= 0:
            warnings.append("预览 API 调用次数达到上限，已停止继续获取种子详情")
            break
        try:
            detail = client.illust_detail(work_id, budget=budget)
        except PixivError as exc:
            warnings.append(f"种子作品 {work_id} 详情获取失败：{exc}")
            continue
        x_restrict = _int(get(detail, "x_restrict", "xRestrict", default=0))
        if not r18 and x_restrict > 0:
            warnings.append(f"种子作品 {work_id} 属于 R18，已忽略")
            continue
        seed_illusts.append(detail)
        seed_ids_used.append(work_id)

    if not seed_illusts:
        raise PixivError("没有可用的种子作品（可能均为 R18 或获取失败）", 400)

    # 2) 抽取种子标签并计算 DF 权重
    seed_count = len(seed_illusts)
    # 作者名本身常被当成标签（如画师名），它更像“同一作者”而非画风，排除掉
    author_names = set()
    for illust in seed_illusts:
        user = get(illust, "user", default={}) or {}
        for key in ("name", "account"):
            value = str(get(user, key, default="") or "").strip().lower()
            if value:
                author_names.add(value)
    tag_seed_ids = {}  # 标签名 → 出现的种子作品 id 集合
    for illust in seed_illusts:
        work_id = _int(get(illust, "id", default=0))
        for name in illust_tags(illust):
            if _is_generic_tag(name):
                continue
            if name.strip().lower() in author_names:
                continue
            tag_seed_ids.setdefault(name, set()).add(work_id)

    manual_tags = [t for t in parse_tags(payload.get("tags"))[:10] if not _is_generic_tag(t)]
    if not tag_seed_ids and not manual_tags:
        warnings.append("种子作品没有可用的特征标签，只能依赖相关推荐")
    tag_weights = {}
    for name, holders in tag_seed_ids.items():
        df = len(holders)
        weight = 0.6 + 0.8 * (df / max(1, seed_count))
        if _is_style_tag(name):
            weight += 0.5
        tag_weights[name] = min(2.0, weight)
    # 手动标签和种子标签一起用：手动标签代表明确意图，权重给高一点
    for name in manual_tags:
        tag_weights[name] = max(tag_weights.get(name, 0.0), 1.4)
    total_weight = sum(tag_weights.values()) or 1.0

    seed_tags = []
    for name, weight in sorted(tag_weights.items(), key=lambda kv: (-kv[1], kv[0])):
        seed_tags.append({
            "name": name,
            "weight": round(weight, 3),
            "count": len(tag_seed_ids.get(name, ())),
            "style": _is_style_tag(name),
        })

    # 3) 收集候选：相关推荐 + 高权重标签搜索
    candidates = {}  # id → {"illust": {...}, "sources": set()}

    def add_candidate(illust, source):
        work_id = _int(get(illust, "id", default=0))
        if work_id <= 0 or work_id in seed_ids_used:
            return
        entry = candidates.get(work_id)
        if entry is None:
            candidates[work_id] = {"illust": illust, "sources": {source}}
        else:
            entry["sources"].add(source)

    if include_related:
        for illust in seed_illusts:
            if budget.left() <= 0:
                warnings.append("预览 API 调用次数达到上限，已停止获取相关推荐")
                break
            work_id = _int(get(illust, "id", default=0))
            try:
                related = client.illust_related(work_id, budget=budget)
            except PixivError as exc:
                warnings.append(f"作品 {work_id} 的相关推荐获取失败：{exc}")
                continue
            for candidate in get(related, "illusts", default=[]) or []:
                add_candidate(candidate, "related")

    tag_names_by_weight = sorted(tag_weights.keys(), key=lambda n: -tag_weights[n])
    for tag in tag_names_by_weight[:seed_tag_limit]:
        if budget.left() <= 0:
            warnings.append("预览 API 调用次数达到上限，已停止标签搜索")
            break
        search_word = (tag + " 漫画") if work_type == "manga" else tag
        data = None
        try:
            data = client.search_illust(search_word, sort="popular_desc", budget=budget)
        except PixivError as exc:
            warnings.append(f"标签「{search_word}」按热度搜索失败，已降级为按最新排序（{exc}）")
            try:
                data = client.search_illust(search_word, sort="date_desc", budget=budget)
            except PixivError as exc2:
                warnings.append(f"标签「{search_word}」搜索失败：{exc2}")
                continue
        for candidate in get(data, "illusts", default=[]) or []:
            add_candidate(candidate, f"tag:{tag}")

    # 4) 打分与过滤
    downloaded_ids = scan_downloaded_ids()
    items = []
    for work_id, entry in candidates.items():
        illust = entry["illust"]
        if not passes_filters(illust, r18, work_type, min_bookmarks, r18_only, exclude_r18g, blocked_authors):
            continue
        candidate_tags = illust_tags(illust)
        matched = [t for t in candidate_tags if t in tag_weights]
        matched_weight = sum(tag_weights[t] for t in matched)
        score = 0.45 * (matched_weight / total_weight)
        if "related" in entry["sources"]:
            score += 0.35  # 相关推荐来源加成
        item = build_item(illust, matched, min(1.0, score), downloaded_ids)
        if skip_existing and item["already_downloaded"]:
            continue
        items.append(item)

    items.sort(key=lambda x: (-x["score"], -x["bookmarks"]))
    items = items[:limit]

    return {
        "mode": "similar",
        "items": items,
        "seed": {
            "tags": seed_tags[:20],
            "ids": seed_ids_used,
            "warnings": [],
        },
        "candidates": len(candidates),
    }


class RelatedCrawl:
    """按 Pixiv「相关推荐」一层层往下爬：种子 → 相关 → 相关的相关。

    每次 next_batch 只返回还没出现过的作品；frontier 保留未展开的作品，
    所以「下一批」会继续从上次停下的地方往下走，不会重复上一批。
    """

    def __init__(self, session_id, seed_ids, config):
        self.id = session_id
        self.config = config
        self.created_at = time.time()
        self.lock = threading.RLock()
        self.visited = set(int(i) for i in seed_ids)
        self.excluded = set(int(i) for i in (config.get("exclude_ids") or []))
        self.seed_ids = list(self.visited)
        self.frontier = collections.deque()
        self.pending = collections.deque()
        self.returned_ids = set()
        self.exhausted = False
        self.batch_index = 0
        self.calls = 0
        self.warnings = []
        self.seed_ids_used = []
        self._prepare_seeds(seed_ids)

    def _prepare_seeds(self, seed_ids):
        budget = ApiBudget(MAX_PREVIEW_CALLS)
        for work_id in seed_ids:
            if budget.left() <= 0:
                self.warnings.append("种子详情获取达到调用上限")
                break
            try:
                detail = STATE.client.illust_detail(work_id, budget=budget)
            except PixivError as exc:
                self.warnings.append(f"种子作品 {work_id} 详情获取失败：{exc}")
                continue
            x_restrict = _int(get(detail, "x_restrict", "xRestrict", default=0))
            if not self.config.get("r18") and x_restrict > 0:
                self.warnings.append(f"种子作品 {work_id} 属于 R18，已跳过")
                continue
            self.seed_ids_used.append(work_id)
            self.frontier.append((work_id, 0))
        if not self.frontier:
            raise PixivError("没有可用的种子作品（可能均为 R18 或获取失败）", 400)

    def _enqueue_related(self, work_id, layer, budget):
        if budget.left() <= 0:
            return
        try:
            data = STATE.client.illust_related(work_id, budget=budget)
        except PixivError as exc:
            self.warnings.append(f"作品 {work_id} 的相关推荐获取失败：{exc}")
            return
        self.calls += 1
        illusts = list(get(data, "illusts", default=[]) or [])
        # 相关推荐可能还有下一页：只补一页，避免一次展开太慢。
        next_url = str(data.get("next_url") or data.get("nextUrl") or "")
        if next_url and budget.left() > 0:
            try:
                more = STATE.client.api_get(next_url, budget=budget)
                illusts.extend(get(more, "illusts", default=[]) or [])
                self.calls += 1
            except PixivError:
                pass
        for illust in illusts:
            candidate_id = _int(get(illust, "id", default=0))
            if candidate_id <= 0 or candidate_id in self.visited:
                continue
            self.visited.add(candidate_id)
            # 不满足筛选条件的作品也继续展开，避免一票否决整条链。
            self.frontier.append((candidate_id, layer + 1))
            if passes_filters(illust, self.config["r18"], self.config["work_type"],
                              self.config["min_bookmarks"],
                              exclude_r18g=self.config.get("exclude_r18g", True),
                              blocked_authors=set(self.config.get("blocked_author_ids") or [])):
                self.pending.append((illust, layer + 1, candidate_id))

    def _take_pending(self, count, items, downloaded_ids):
        while self.pending and len(items) < count:
            illust, layer, candidate_id = self.pending.popleft()
            if candidate_id in self.returned_ids:
                continue
            self.returned_ids.add(candidate_id)
            if candidate_id in self.excluded:
                continue
            if self.config.get("ai_only") and not is_ai_work(illust):
                continue
            if self.config.get("skip_existing"):
                work_id = _int(get(illust, "id", default=0))
                if work_id in downloaded_ids:
                    continue
            score = max(0.35, 0.92 - layer * 0.025)
            item = build_item(illust, [], score, downloaded_ids)
            item["layer"] = layer
            item["related"] = True
            items.append(item)

    def next_batch(self, count):
        with self.lock:
            count = max(1, min(50, int(count or 20)))
            budget = ApiBudget(max(12, min(MAX_PREVIEW_CALLS, count * 2)))
            downloaded_ids = scan_downloaded_ids()
            items = []
            self._take_pending(count, items, downloaded_ids)
            while len(items) < count and self.frontier and budget.left() > 0:
                work_id, layer = self.frontier.popleft()
                self._enqueue_related(work_id, layer, budget)
                self._take_pending(count, items, downloaded_ids)
            if not items and not self.frontier and not self.pending:
                self.exhausted = True
            self.batch_index += 1
            return {
                "items": items,
                "batch": self.batch_index,
                "exhausted": self.exhausted and not self.pending and not self.frontier,
                "stats": self.stats(),
            }

    def stats(self):
        with self.lock:
            return {
                "visited": len(self.visited),
                "frontier": len(self.frontier),
                "pending": len(self.pending),
                "returned": len(self.returned_ids),
                "calls": self.calls,
                "batch": self.batch_index,
                "seeds": len(self.seed_ids_used),
            }

    def snapshot(self):
        return {"session_id": self.id, "stats": self.stats(), "warnings": self.warnings[-8:]}


def normalize_related_config(payload):
    seed_ids = parse_ids(payload.get("ids"))[:10]
    if not seed_ids:
        raise PixivError("相关推荐模式需要至少一个种子作品 ID", 400)
    work_type = str(payload.get("work_type") or "all").lower()
    if work_type not in ("all", "manga", "illust"):
        work_type = "all"
    return {
        "ids": seed_ids,
        "exclude_ids": parse_ids(payload.get("exclude_ids"))[:500],
        "r18": _bool(payload.get("r18"), False),
        "exclude_r18g": _bool(payload.get("exclude_r18g"), True),
        "blocked_author_ids": sorted(parse_blocked_author_ids(payload)),
        "seed_ids": parse_ids(payload.get("seed_ids"))[:50],
        "work_type": work_type,
        "min_bookmarks": max(0, _int(payload.get("min_bookmarks"), 0)),
        "batch_size": _clamp_int(payload.get("batch_size"), 1, 50, 20),
        "skip_existing": _bool(payload.get("skip_existing"), False),
    }


def api_related_start(payload):
    config = normalize_related_config(payload)
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]
    if not STATE.client.refresh_token:
        raise PixivError("尚未连接 Pixiv，请先填写 refresh_token", 401)
    STATE.client.ensure_token()
    now = time.time()
    with STATE.related_lock:
        for session_id, old in list(STATE.related_sessions.items()):
            if now - old.created_at > 3600:
                STATE.related_sessions.pop(session_id, None)
        if len(STATE.related_sessions) > 12:
            oldest = min(STATE.related_sessions.items(), key=lambda pair: pair[1].created_at)
            STATE.related_sessions.pop(oldest[0], None)
        session_id = uuid.uuid4().hex[:12]
        crawl = RelatedCrawl(session_id, config["ids"], config)
        STATE.related_sessions[session_id] = crawl
    batch = crawl.next_batch(config["batch_size"])
    return {
        "ok": True,
        "mode": "related",
        "session_id": session_id,
        "items": batch["items"],
        "batch": batch["batch"],
        "exhausted": batch["exhausted"],
        "stats": batch["stats"],
        "warnings": crawl.warnings[-8:],
        "seed": {"ids": crawl.seed_ids_used},
    }


def api_related_next(payload):
    session_id = str(payload.get("session_id") or "").strip()
    with STATE.related_lock:
        crawl = STATE.related_sessions.get(session_id)
    if crawl is None:
        raise PixivError("相关推荐会话已过期，请重新开始", 404)
    batch_size = _clamp_int(payload.get("batch_size"), 1, 50, crawl.config.get("batch_size", 20))
    batch = crawl.next_batch(batch_size)
    return {
        "ok": True,
        "mode": "related",
        "session_id": session_id,
        "items": batch["items"],
        "batch": batch["batch"],
        "exhausted": batch["exhausted"],
        "stats": batch["stats"],
        "warnings": crawl.warnings[-8:],
    }



def do_preview(payload):
    """预览入口：分发 tag / similar / user 三种模式。"""
    started = time.time()
    mode = str(payload.get("mode") or "tag").lower()
    if mode not in ("tag", "similar", "user", "browse", "ids"):
        raise PixivError(f"不支持的 mode：{mode}", 400)

    # 若从未连接过但存在密钥文件，则使用内存中的 refresh_token 惰性登录
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]

    budget = ApiBudget(MAX_PREVIEW_CALLS)
    warnings = []
    calls_before = STATE.client.calls

    if mode == "tag":
        result = preview_by_tag(STATE.client, payload, budget, warnings)
    elif mode == "user":
        result = preview_by_user(STATE.client, payload, budget, warnings)
    elif mode == "browse":
        result = preview_by_browse(STATE.client, payload, budget, warnings)
    elif mode == "ids":
        result = preview_by_ids(STATE.client, payload, budget, warnings)
    else:
        result = preview_by_similar(STATE.client, payload, budget, warnings)

    elapsed_ms = int((time.time() - started) * 1000)
    api_calls = max(0, STATE.client.calls - calls_before)
    result["seed"]["warnings"] = list(warnings)
    return {
        "ok": True,
        "mode": result["mode"],
        "items": result["items"],
        # 「推荐画师」这类来源返回的是画师卡而不是作品卡
        "users": result.get("users", []),
        "seed": result["seed"],
        "stats": {
            "candidates": result["candidates"],
            "kept": len(result["items"]),
            "api_calls": api_calls,
            "elapsed_ms": elapsed_ms,
        },
        "warnings": warnings,
        "next_cursor": result.get("next_cursor", ""),
        "exhausted": result.get("exhausted", False),
        "errors": result.get("errors", []),
    }


# ---------------------------------------------------------------------------
# 缩略图代理（LRU 内存缓存）
# ---------------------------------------------------------------------------

class ThumbCache:
    """内存 LRU：最多 200 张 / 50MB。"""

    def __init__(self, max_items=200, max_bytes=50 * 1024 * 1024):
        self.max_items = max_items
        self.max_bytes = max_bytes
        self.lock = threading.Lock()
        self.data = OrderedDict()  # url → (content_type, bytes)
        self.total_bytes = 0

    def get(self, url):
        with self.lock:
            item = self.data.get(url)
            if item is None:
                return None
            self.data.move_to_end(url)
            return item

    def put(self, url, content_type, body):
        size = len(body)
        if size > self.max_bytes:
            return
        with self.lock:
            old = self.data.pop(url, None)
            if old is not None:
                self.total_bytes -= len(old[1])
            self.data[url] = (content_type, body)
            self.total_bytes += size
            while self.data and (len(self.data) > self.max_items or self.total_bytes > self.max_bytes):
                _, evicted = self.data.popitem(last=False)
                self.total_bytes -= len(evicted[1])


THUMB_CACHE = ThumbCache()


def fetch_thumb(url):
    """下载缩略图/原图（带防盗链头），返回 (content_type, bytes)。"""
    cached = THUMB_CACHE.get(url)
    if cached is not None:
        return cached

    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        raise PixivError("缩略图地址无效", 400) from None
    if parsed.scheme != "https" or parsed.hostname not in THUMB_ALLOWED_HOSTS:
        raise PixivError("只允许代理 i.pximg.net / i-cf.pximg.net 的图片", 400)

    try:
        resp = STATE.thumb_session.get(url, headers=IMG_HEADERS, timeout=20)
    except requests.RequestException as exc:
        raise PixivError(f"缩略图下载失败：{exc}", 502) from exc
    if resp.status_code != 200:
        raise PixivError(f"缩略图下载失败：HTTP {resp.status_code}", 404)

    ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip()
    if not ctype.startswith("image/"):
        ctype = "image/jpeg"
    body = resp.content
    if not body:
        raise PixivError("缩略图内容为空", 404)
    THUMB_CACHE.put(url, ctype, body)
    return ctype, body


# ---------------------------------------------------------------------------
# 下载任务
# ---------------------------------------------------------------------------

class WorkCancelled(Exception):
    """作品下载被取消。"""


class RateLimiter:
    """全任务共享的下载限速（参考 gallery-dl 的 --limit-rate）。

    多个作品并发下载时，限速必须合并计算，否则 4 个线程各限 512KB/s
    实际就是 2MB/s。做法是维护一个"下一次可写入时刻"，
    每个 chunk 按自己的大小把时刻往后推，写之前睡到那个时刻。
    """

    # 允许 0.25 秒的突发，避免每个 64KB 块都精确睡一下导致速度抖动
    BURST_SECONDS = 0.25

    def __init__(self, kbps):
        try:
            self.bytes_per_second = max(0, int(kbps)) * 1024.0
        except (TypeError, ValueError):
            self.bytes_per_second = 0.0
        self._lock = threading.Lock()
        self._next_at = time.monotonic()

    @property
    def enabled(self):
        return self.bytes_per_second > 0

    def consume(self, size):
        """按本次写入的字节数等待。限速为 0 时立即返回。"""
        if not self.enabled or size <= 0:
            return
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_at - self.BURST_SECONDS)
            self._next_at = start + size / self.bytes_per_second
            wait = self._next_at - now - self.BURST_SECONDS
        if wait > 0:
            time.sleep(wait)


class DownloadJob:
    """一个异步下载任务。"""

    def __init__(self, job_id, works, concurrency=4, pages_limit=0, skip_existing=True):
        self.id = job_id
        # 直接下到「作品」目录：下载完就是库里的作品，不用再跑目录收敛
        self.output_dir = os.path.join(STATE.output_dir, "作品")
        self.concurrency = concurrency
        self.pages_limit = pages_limit
        self.skip_existing = skip_existing
        self.lock = threading.RLock()
        self.cancel_event = threading.Event()
        self.stop_event = threading.Event()
        self.session = build_http_session()  # 图片下载专用（不带 API 限速）
        self.limiter = RateLimiter(STATE.settings.get("download_limit_kbps") or 0)

        created = now_ms()
        self.state = "running"
        self.phase = "preparing"
        self.created_at = created
        self.started_at = created
        self.finished_at = None
        self.total_works = len(works)
        self.done_works = 0
        self.skipped_works = 0
        self.failed_works = 0
        self.cancelled_works = 0
        self.total_pages = 0
        self.done_pages = 0
        self.total_bytes = 0
        self.speed_bps = 0.0
        self.speed_pages = 0.0
        self.eta_seconds = None
        self.speed_series = []
        self.current = []
        self.errors = []
        self.log = []
        self._items = []
        for work in works:
            page_count = _int(work.get("page_count"), 0)
            self._items.append({
                "id": _int(work.get("id"), 0),
                "title": str(work.get("title") or ""),
                "state": "queued",
                "pages": page_count,
                "pages_done": 0,
                "bytes": 0,
                "dir": None,
                "error": None,
                "_known_pages": page_count,
                "_detail": None,
                "_pages": [],
                "_tags": [],
                "_type": "",
            })

    # -- 日志 --------------------------------------------------------------

    def _log(self, level, text):
        entry = {"t": now_ms(), "level": str(level), "text": str(text)}
        with self.lock:
            self.log.append(entry)
            if len(self.log) > 80:
                del self.log[:-80]
        safe_print(f"[{time.strftime('%H:%M:%S')}] [{self.id}] [{level}] {text}", flush=True)

    # -- 状态 --------------------------------------------------------------

    def is_running(self):
        with self.lock:
            return self.state == "running"

    def snapshot(self):
        """生成前端轮询用的完整快照。"""
        with self.lock:
            current_time = now_ms()
            elapsed = round(max(0.0, ((self.finished_at or current_time) - self.started_at) / 1000.0), 2)
            items = [{
                "id": item["id"],
                "title": item["title"],
                "state": item["state"],
                "pages": item["pages"],
                "pages_done": item["pages_done"],
                "bytes": item["bytes"],
                "dir": item["dir"],
                "error": item["error"],
            } for item in self._items]
            return {
                "id": self.id,
                "state": self.state,
                "phase": self.phase,
                "created_at": self.created_at,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "total_works": self.total_works,
                "done_works": self.done_works,
                "skipped_works": self.skipped_works,
                "failed_works": self.failed_works,
                "cancelled_works": self.cancelled_works,
                "total_pages": self.total_pages,
                "done_pages": self.done_pages,
                "total_bytes": self.total_bytes,
                "speed_bps": round(self.speed_bps, 1),
                "speed_pages": round(self.speed_pages, 2),
                "eta_seconds": self.eta_seconds,
                "elapsed_seconds": elapsed,
                "speed_series": [dict(sample) for sample in self.speed_series[-60:]],
                "current": [dict(entry) for entry in self.current],
                "items": items,
                "errors": [dict(entry) for entry in self.errors],
                "log": [dict(entry) for entry in self.log[-80:]],
                "output_dir": self.output_dir,
            }

    # -- 速度采样 ----------------------------------------------------------

    def _sampler_loop(self):
        """每 0.5s 采样一次，按最近 2s 窗口计算速度、ETA 与速度曲线。"""
        samples = deque()  # (monotonic, done_pages, total_bytes)
        while not self.stop_event.wait(0.5):
            mono = time.monotonic()
            stamp = now_ms()
            with self.lock:
                pages = self.done_pages
                total_bytes = self.total_bytes
            samples.append((mono, pages, total_bytes))
            while len(samples) > 2 and mono - samples[0][0] > 2.0:
                samples.popleft()
            bps = 0.0
            pps = 0.0
            if len(samples) >= 2:
                dt = samples[-1][0] - samples[0][0]
                if dt > 0:
                    bps = max(0.0, (samples[-1][2] - samples[0][2]) / dt)
                    pps = max(0.0, (samples[-1][1] - samples[0][1]) / dt)
            with self.lock:
                remaining = max(0, self.total_pages - pages)
                if pps > 0 and remaining > 0:
                    eta = int(math.ceil(remaining / pps))
                elif remaining == 0:
                    eta = 0
                else:
                    eta = None
                self.speed_bps = bps
                self.speed_pages = pps
                self.eta_seconds = eta
                self.speed_series.append({"t": stamp, "bps": round(bps, 1), "pps": round(pps, 2)})
                if len(self.speed_series) > 60:
                    del self.speed_series[:-60]

    # -- 跳过 / 失败 -------------------------------------------------------

    def _maybe_skip(self, item, expected_pages):
        """已存在判定：目录存在 + info.json 存在 + 已下载页数 ≥ 应抓页数。"""
        if not self.skip_existing or expected_pages <= 0:
            return False
        work_dir = find_work_dir(item["id"])
        if not work_dir:
            return False
        # 完整性只看页文件：以前还要求 info.json 存在，结果"有页文件但 info.json 没写成"
        # 的目录既被预览当成已下载、又被这里当成不存在，用户开着跳过已下载就永远补不回来。
        have = count_page_files(work_dir, item["id"])
        if have < expected_pages:
            return False
        with self.lock:
            item["state"] = "skipped"
            item["dir"] = work_dir
            item["pages"] = expected_pages
            item["pages_done"] = have
            self.skipped_works += 1
        self._log("info", f"已存在，跳过 {item['id']}（{have}/{expected_pages} 页）")
        return True

    def _fail(self, item, message):
        with self.lock:
            item["state"] = "failed"
            item["error"] = str(message)
            self.failed_works += 1
            self.errors.append({"id": item["id"], "message": str(message)})
        self._log("error", f"作品 {item['id']} 失败：{message}")

    # -- 准备阶段 ----------------------------------------------------------

    def _prepare(self):
        self._log("info", f"开始准备 {len(self._items)} 个作品")
        for item in self._items:
            if self.cancel_event.is_set():
                return
            work_id = item["id"]
            if work_id <= 0:
                self._fail(item, "作品 ID 无效")
                continue

            # 已知页数时先做一次免 API 的跳过检查
            if item["_known_pages"] > 0:
                expected_known = item["_known_pages"]
                if self.pages_limit > 0:
                    expected_known = min(expected_known, self.pages_limit)
                if self._maybe_skip(item, expected_known):
                    continue

            try:
                detail = STATE.client.illust_detail(work_id)
            except PixivError as exc:
                self._fail(item, f"获取详情失败：{exc}")
                continue
            except Exception as exc:  # noqa: BLE001
                self._fail(item, f"获取详情异常：{exc}")
                continue

            item["_detail"] = detail
            item["_type"] = str(get(detail, "type", default="illust") or "illust").lower()
            title = str(get(detail, "title", default="") or "").strip()
            if title:
                item["title"] = title
            item["_tags"] = illust_tag_pairs(detail)

            # ugoira（动图）不再跳过：build_pages 会给一个指向打包 zip 的"页"，
            # 下完后转成 gif（参考 PixivUtil2 / gallery-dl 的做法）

            pages = build_pages(detail)
            if not pages:
                self._fail(item, "未找到可下载的图片地址")
                continue
            total = len(pages)
            if self.pages_limit > 0:
                total = min(total, self.pages_limit)
            if total <= 0:
                self._fail(item, "页数为 0")
                continue

            # 拿到详情后一定用真实页数再判一次：前端传来的 page_count 可能偏小，
            # 10 页的作品只要目录里有 1 页就会被误判"已存在"，剩下的页永远漏下。
            if self._maybe_skip(item, total):
                continue

            with self.lock:
                item["_pages"] = pages[:total]
                item["pages"] = total
                self.total_pages += total
            self._log("info", f"准备完成 {work_id}《{item['title']}》（{total} 页）")

        with self.lock:
            total_pages = self.total_pages
        self._log("info", f"解析完成，共 {total_pages} 页待下载")

    # -- 下载阶段 ----------------------------------------------------------

    def _download_all(self):
        queued = [item for item in self._items if item["state"] == "queued"]
        if not queued:
            self._log("info", "没有需要下载的作品")
            return
        self.phase = "downloading"
        self._log("info", f"开始下载：{len(queued)} 个作品，并发 {self.concurrency}")
        with ThreadPoolExecutor(max_workers=self.concurrency) as pool:
            futures = [pool.submit(self._download_work, item) for item in queued]
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as exc:  # noqa: BLE001
                    self._log("error", f"下载线程异常：{exc}")

    def _download_work(self, item):
        if self.cancel_event.is_set():
            return
        work_id = item["id"]
        current = {
            "id": work_id,
            "title": item["title"],
            "pages_done": 0,
            "pages_total": item["pages"],
        }
        with self.lock:
            item["state"] = "downloading"
            self.current.append(current)

        work_dir = None
        try:
            work_dir = os.path.join(self.output_dir, f"{work_id}_{safe_title(item['title'])}")
            os.makedirs(work_dir, exist_ok=True)
            item["dir"] = work_dir
            for index, page in enumerate(item["_pages"]):
                if self.cancel_event.is_set():
                    raise WorkCancelled()
                written = self._fetch_page(work_id, index, page, work_dir)
                with self.lock:
                    item["pages_done"] = index + 1
                    item["bytes"] += written
                    current["pages_done"] = index + 1
                    self.done_pages += 1
            if any(page.get("kind") == "ugoira" for page in item["_pages"]):
                self._convert_ugoira(work_id, item, work_dir)
            with self.lock:
                item["state"] = "done"
                self.done_works += 1
            self._log("info", f"完成 {work_id}《{item['title']}》（{item['pages']} 页 / {format_bytes(item['bytes'])}）")
        except WorkCancelled:
            with self.lock:
                # 取消不是失败：单独记一个状态，否则"重试失败作品"会把用户主动
                # 取消的作品全部再下一遍
                item["state"] = "cancelled"
                item["error"] = "已取消"
                self.cancelled_works += 1
            self._log("warn", f"已取消 {work_id}《{item['title']}》")
        except Exception as exc:  # noqa: BLE001
            self._fail(item, str(exc))
        finally:
            with self.lock:
                self.current = [entry for entry in self.current if entry is not current]
                state = item["state"]
            # 只有真正下完才写 info.json 并登记索引。失败/取消的作品以前也会写，
            # 留下"page_count 完整 + 实际只有一两页"的目录，被索引和预览当成已下载，
            # 后续永远不会补页。
            if state == "done":
                self._write_info(item, work_dir)
                _register_work_dir(work_dir)
            elif work_dir:
                self._mark_incomplete(work_dir, item, state)

    def _convert_ugoira(self, work_id, item, work_dir):
        """把 ugoira 的打包 zip 合成 gif（参考 PixivUtil2 的做法）。

        Pillow 是可选依赖：没装就保留 zip 原包，并在日志里说清楚，
        这样至少帧数据还在，装好 Pillow 后可以再转。
        """
        zip_path = os.path.join(work_dir, f"{work_id}_ugoira.zip")
        gif_path = os.path.join(work_dir, f"{work_id}_ugoira.gif")
        if not os.path.isfile(zip_path):
            return
        if os.path.isfile(gif_path):
            return
        try:
            from PIL import Image  # noqa: PLC0415 - 可选依赖
        except Exception:  # noqa: BLE001
            self._log("warn", f"{work_id} 是动图，但没有 Pillow，已保留 zip 原包")
            return
        images = []
        try:
            with zipfile.ZipFile(zip_path) as archive:
                names = sorted(
                    name for name in archive.namelist()
                    if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
                )
                if not names:
                    self._log("warn", f"{work_id} 的 zip 里没有图片帧")
                    return
                if len(names) > MAX_UGOIRA_FRAMES:
                    names = names[:MAX_UGOIRA_FRAMES]
                for name in names:
                    with archive.open(name) as handle:
                        frame = Image.open(io.BytesIO(handle.read())).convert("RGBA")
                        images.append(frame)
            delays = item["_pages"][0].get("delays") or []
            durations = [max(20, int(value)) for value in delays[: len(images)]]
            while len(durations) < len(images):
                durations.append(durations[-1] if durations else 66)
            images[0].save(
                gif_path,
                save_all=True,
                append_images=images[1:],
                duration=durations,
                loop=0,
                disposal=2,
            )
            self._log("info", f"{work_id} 动图已合成 gif（{len(images)} 帧）")
        except Exception as exc:  # noqa: BLE001 - 转 gif 失败不该让作品算失败
            self._log("warn", f"{work_id} 动图合成 gif 失败（{exc}），已保留 zip 原包")

    def _mark_incomplete(self, work_dir, item, state):
        """给没下完的作品目录留一个标记，别让残缺目录冒充完整作品。"""
        if not work_dir or not os.path.isdir(work_dir):
            return
        payload = {
            "id": item["id"],
            "state": state,
            "pages_done": item.get("pages_done") or 0,
            "pages_total": item.get("pages") or 0,
            "error": item.get("error") or "",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()),
        }
        path = os.path.join(work_dir, INCOMPLETE_MARKER)
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def _fetch_page(self, work_id, index, page, work_dir):
        """下载单页，支持 .part 断点续传；失败重试 2 次；原图失败回退 large。"""
        urls = [page["original"]]
        if page.get("fallback") and page["fallback"] != page["original"]:
            urls.append(page["fallback"])

        timeout_setting = max(5, int(STATE.settings.get("download_timeout") or 25))
        limiter = getattr(self, "limiter", None)
        last_error = ""
        for url in urls:
            ext = guess_ext("", url)
            if page.get("filename"):
                # ugoira 的打包 zip 不是图片：文件名由 build_pages 决定，扩展名不靠猜
                stem, suffix = os.path.splitext(page["filename"])
                final_path = os.path.join(work_dir, f"{work_id}_{stem or 'page'}{suffix or '.bin'}")
            else:
                final_path = os.path.join(work_dir, f"{work_id}_p{index:02d}{ext}")
            part_path = final_path + ".part"
            for attempt in range(3):  # 首次 + 2 次重试
                if self.cancel_event.is_set():
                    raise WorkCancelled()
                existing = 0
                try:
                    if os.path.isfile(part_path):
                        existing = os.path.getsize(part_path)
                except OSError:
                    existing = 0
                headers = dict(IMG_HEADERS)
                if existing > 0:
                    headers["Range"] = f"bytes={existing}-"
                try:
                    resp = self.session.get(
                        url, headers=headers, timeout=(10, timeout_setting), stream=True
                    )
                except requests.RequestException as exc:
                    last_error = f"网络错误：{exc}"
                    if attempt < 2:
                        time.sleep(0.8 * (attempt + 1))
                        continue
                    break

                try:
                    status = resp.status_code
                    if status == 416:
                        # 本地 .part 与远端不匹配，丢掉后重试整页
                        _silent_remove(part_path)
                        last_error = "HTTP 416（续传范围无效）"
                        if attempt < 2:
                            time.sleep(0.5 * (attempt + 1))
                            continue
                        break
                    if status in (200, 206):
                        # 光看状态码不够：代理/门户拦截时常回 200 + 一个 HTML 错误页，
                        # 那会被当成图片写进 .part 再 replace 成正式页，作品记成功；
                        # 续传时服务端若忽略 Range 回了别的区间，就会把两段拼进同一文件。
                        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                        if ctype and not ctype.startswith("image/") and ctype not in (
                            "application/octet-stream", "binary/octet-stream",
                        ):
                            last_error = f"响应不是图片（{ctype}），可能被代理或门户拦截"
                            _silent_remove(part_path)
                            if attempt < 2:
                                time.sleep(0.5 * (attempt + 1))
                                continue
                            break
                        expected_total = 0
                        if status == 206:
                            content_range = resp.headers.get("Content-Range") or ""
                            match = re.match(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", content_range.strip())
                            if match and int(match.group(1)) != existing:
                                last_error = (
                                    f"续传位置不匹配（本地 {existing} 字节，"
                                    f"服务端从 {match.group(1)} 开始）"
                                )
                                _silent_remove(part_path)
                                if attempt < 2:
                                    time.sleep(0.5 * (attempt + 1))
                                    continue
                                break
                            if match and match.group(3) != "*":
                                expected_total = int(match.group(3))
                        else:
                            expected_total = _int(resp.headers.get("Content-Length"), 0)
                        # 有 Content-Encoding 时响应体会被自动解压，长度对不上是正常的
                        if (resp.headers.get("Content-Encoding") or "").strip().lower() not in (
                            "", "identity",
                        ):
                            expected_total = 0
                        mode = "ab" if (status == 206 and existing > 0) else "wb"
                        written = existing if mode == "ab" else 0
                        bad_content = False
                        try:
                            with open(part_path, mode) as handle:
                                for chunk in resp.iter_content(chunk_size=65536):
                                    if self.cancel_event.is_set():
                                        raise WorkCancelled()
                                    if not chunk:
                                        continue
                                    handle.write(chunk)
                                    written += len(chunk)
                                    with self.lock:
                                        self.total_bytes += len(chunk)
                                    if limiter is not None:
                                        limiter.consume(len(chunk))
                            if written <= 0:
                                raise RuntimeError("响应内容为空")
                            if expected_total and written != expected_total:
                                bad_content = True
                                raise RuntimeError(
                                    f"内容长度不符（写入 {written} 字节，声明 {expected_total} 字节）"
                                )
                            os.replace(part_path, final_path)
                            return written
                        except WorkCancelled:
                            raise
                        except Exception as exc:  # noqa: BLE001 - 写入失败可重试
                            if bad_content:
                                # 内容被截断/污染，留着 .part 会从坏数据继续续传
                                _silent_remove(part_path)
                            last_error = f"写入失败：{exc}"
                            if attempt < 2:
                                time.sleep(0.7 * (attempt + 1))
                                continue
                            break

                    if status in (403, 404, 410):
                        # 原图可能被限制：换 fallback（large）再试
                        last_error = f"HTTP {status}"
                        break
                    if status == 429 or status >= 500:
                        last_error = f"HTTP {status}"
                        if attempt < 2:
                            time.sleep(1.0 * (attempt + 1))
                            continue
                        break
                    last_error = f"HTTP {status}"
                    break
                finally:
                    try:
                        resp.close()
                    except Exception:  # noqa: BLE001
                        pass

        raise RuntimeError(f"第 {index + 1} 页下载失败（{last_error or '未知错误'}）")

    # -- 下载后分类：有数据残留 / 无残留 ---------------------------------

    def _classify_works(self):
        """下载完逐个检查：有数据残留的挪到 <输出>/有数据/，干净的留在 作品/。"""
        if _inspect_image is None:
            return
        with self.lock:
            targets = [
                (item["id"], item.get("dir"))
                for item in self._items
                if item.get("state") == "done" and item.get("dir")
            ]
        if not targets:
            return
        self.phase = "checking"
        self._log("info", f"开始检查数据残留（{len(targets)} 个作品，每作品最多 3 页）…")
        residue_root = os.path.join(STATE.output_dir, RESIDUE_DIR_NAME)
        checked = 0
        moved = 0
        for work_id, work_dir in targets:
            if self.cancel_event.is_set():
                self._log("info", "已取消，停止数据残留检查")
                break
            try:
                result = _inspect_work_dir(work_dir)
            except Exception as exc:  # noqa: BLE001 - 单个检查失败不影响其它
                self._log("warn", f"{work_id} 检查失败：{exc}")
                continue
            checked += 1
            if not result.get("has_metadata"):
                continue
            try:
                _write_residue_report(work_dir, result)
            except Exception as exc:  # noqa: BLE001
                self._log("warn", f"{work_id} 写检查报告失败：{exc}")
            target = os.path.join(residue_root, os.path.basename(work_dir))
            try:
                os.makedirs(residue_root, exist_ok=True)
                if os.path.exists(target):
                    target = target + "_" + uuid.uuid4().hex[:4]
                shutil.move(work_dir, target)
            except OSError as exc:
                self._log("warn", f"{work_id} 移动到 有数据/ 失败：{exc}")
                continue
            for item in self._items:
                if item["id"] == work_id:
                    item["dir"] = target
                    break
            _forget_work_dir(work_id)
            _register_work_dir(target)
            dlq.remember(sys.modules[__name__], {work_id: bool(result.get("markers"))}, 1)
            _library_cache["at"] = 0.0
            moved += 1
            self._log("warn", f"{work_id}《{os.path.basename(target).split('_', 1)[-1]}》有数据残留，已移动到 有数据/")
        self._log("info", f"数据残留检查完成：检查 {checked} 个，{moved} 个有残留已分开保存")

    def _write_info(self, item, work_dir):
        """写 info.json（含全部元数据与原图地址），失败只记日志。"""
        if not work_dir or not item.get("_detail"):
            return
        detail = item["_detail"]
        info = {
            "id": item["id"],
            "title": item["title"],
            "type": item["_type"],
            "page_count": len(item["_pages"]),
            "pages_downloaded": item["pages_done"],
            "x_restrict": _int(get(detail, "x_restrict", "xRestrict", default=0)),
            "total_bookmarks": _int(get(detail, "total_bookmarks", "totalBookmarks", default=0)),
            "width": _int(get(detail, "width", default=0)),
            "height": _int(get(detail, "height", default=0)),
            "create_date": str(get(detail, "create_date", "createDate", default="") or ""),
            "tags": item["_tags"],
            "author": illust_author(detail),
            "original_urls": [
                {"index": index, "url": page["original"], "fallback": page["fallback"]}
                for index, page in enumerate(item["_pages"])
            ],
            "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()),
        }
        path = os.path.join(work_dir, "info.json")
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(info, handle, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
        except OSError as exc:
            _silent_remove(tmp)
            self._log("warn", f"写入 info.json 失败 {os.path.basename(work_dir)}：{exc}")

    # -- 主流程 ------------------------------------------------------------

    def run(self):
        threading.Thread(target=self._sampler_loop, name=f"speed-{self.id}", daemon=True).start()
        try:
            # 下载前先确保登录状态可用，失败直接让整个任务进入 error
            STATE.client.ensure_token()
            self._prepare()
            if not self.cancel_event.is_set():
                self._download_all()
                if not self.cancel_event.is_set() and getattr(self, "classify", True):
                    self._classify_works()
        except PixivError as exc:
            with self.lock:
                self.state = "error"
            self._log("error", f"无法连接 Pixiv：{exc}")
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            with self.lock:
                self.state = "error"
            self._log("error", f"任务异常：{exc}")
        finally:
            with self.lock:
                self.stop_event.set()
                if self.state == "running":
                    if self.cancel_event.is_set():
                        self.state = "cancelled"
                    elif self.done_works == 0 and self.failed_works > 0:
                        # 一个都没下成却报 done，只轮询 state 的调用方会以为成功了
                        self.state = "error"
                    else:
                        self.state = "done"
                self.phase = "finished"
                self.finished_at = now_ms()
                self.speed_bps = 0.0
                self.speed_pages = 0.0
                self.eta_seconds = 0
                if not self.speed_series:
                    elapsed = max((self.finished_at - self.started_at) / 1000.0, 0.001)
                    self.speed_series.append({
                        "t": self.finished_at,
                        "bps": round(self.total_bytes / elapsed, 1),
                        "pps": round(self.done_pages / elapsed, 2),
                    })
                self.current = []
                final_state = self.state
            self._log("info", f"任务结束（{final_state}）：成功 {self.done_works}，跳过 {self.skipped_works}，失败 {self.failed_works}")
            with STATE.jobs_lock:
                if STATE.active_job is self:
                    STATE.active_job = None


# ---------------------------------------------------------------------------
# 任务注册表辅助
# ---------------------------------------------------------------------------

def normalize_download_works(payload):
    """解析下载请求中的 items / ids，返回 [{id,title,page_count}]。"""
    works = []
    seen = set()
    raw_items = payload.get("items")
    if isinstance(raw_items, list) and raw_items:
        for entry in raw_items:
            if isinstance(entry, dict):
                work_id = _int(entry.get("id"), 0)
                title = str(entry.get("title") or "")
                page_count = _int(entry.get("page_count") or entry.get("pages"), 0)
            else:
                work_id = _int(entry, 0)
                title = ""
                page_count = 0
            if work_id <= 0 or work_id in seen:
                continue
            seen.add(work_id)
            works.append({"id": work_id, "title": title, "page_count": page_count})
    if not works:
        for work_id in parse_ids(payload.get("ids")):
            if work_id <= 0 or work_id in seen:
                continue
            seen.add(work_id)
            works.append({"id": work_id, "title": "", "page_count": 0})
    return works


def prune_jobs(keep=30):
    """只保留最近 keep 个任务（内存友好）。"""
    with STATE.jobs_lock:
        if len(STATE.jobs) <= keep:
            return
        finished = [(job_id, job) for job_id, job in STATE.jobs.items() if not job.is_running()]
        finished.sort(key=lambda pair: pair[1].created_at)
        for job_id, job in finished[: len(STATE.jobs) - keep]:
            if STATE.active_job is job:
                continue
            STATE.jobs.pop(job_id, None)


# ---------------------------------------------------------------------------
# AI 元数据扫描任务（持续批次）
# ---------------------------------------------------------------------------

AI_SCAN_DIR_NAME = "AI元数据扫描"
IMAGE_FILE_RE = re.compile(
    r"^(?:\d+_p\d+\.(?:jpg|jpeg|png|webp|gif)|\d+_ugoira\.gif)$", re.IGNORECASE
)
# 没下完的作品目录里留这个标记（点开头，不会被当成图片，也不影响作品库遍历）
INCOMPLETE_MARKER = ".incomplete.json"
# 动图转 gif 时的帧数上限（Pillow 要把所有帧读进内存）
MAX_UGOIRA_FRAMES = 600


_MODEL_NAME_RE = re.compile(r'(?:\bModel|"ckpt_name"|"unet_name"|"clip_name")\\?"?\s*:\s*\\?"?([^",\n\\]+)')
_FAMILY_RULES = (
    ("anima", re.compile(r"anima(?!gine|l|te|ti)|qwen_3_06b", re.I)),
    ("sdxl", re.compile(r"sd_?xl|illustrious|ilxl|noob|pony|animagine", re.I)),
)


def detect_model_family(fields):
    """只看模型名字段，不看提示词（提示词里的 ponytail 之类会误判）。"""
    text = "\n".join(str(value) for value in (fields or {}).values())
    names = [name.strip() for name in _MODEL_NAME_RE.findall(text) if name.strip()]
    for family, rule in _FAMILY_RULES:
        for name in names:
            if rule.search(name):
                return family, name[:80]
    if "CLIPTextEncodeSDXL" in text:
        return "sdxl", (names[0][:80] if names else "")
    return "unknown", (names[0][:80] if names else "")


class ScanJob:
    """AI 元数据扫描：持续发现 AI 作品 → 每批直接下载 → 检查原图元数据。"""

    # 连续这么多轮没发现新作品就自动收工，避免空转
    MAX_EMPTY_ROUNDS = 6

    def __init__(self, scan_id, config):
        self.id = scan_id
        self.config = config
        self.lock = threading.RLock()
        self.cancel_event = threading.Event()
        self.state = "running"
        self.phase = "preparing"
        self.error = None
        self.created_at = now_ms()
        self.started_at = self.created_at
        self.finished_at = None
        self.batch_size = int(config.get("batch_size") or 10)
        self.batch_index = 0
        self.inspected_total = 0
        self.downloaded_total = 0
        self.hits_total = 0
        self.failed_total = 0
        self.empty_rounds = 0
        self.seen_ids = set()
        self.seed_ids = set(config.get("ids") or [])
        # 确认弹窗里用户看到的那批作品：先扫它们，再继续按方向收集
        self._seed_queue = []
        for raw_id in config.get("seed_ids") or []:
            try:
                seed_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            if seed_id > 0 and seed_id not in self._seed_queue:
                self._seed_queue.append(seed_id)
        self.seed_ids.update(self._seed_queue)
        self.current_batch = []
        self.downloader = None
        self.batches = []
        self.works = []
        self.hits = []
        self.log = []
        self.session_dir = ""
        self.session_rel = ""
        self.report_path = ""
        self._words = []
        self._word_cursor = 0
        self._word_next = {}
        self._pool = []
        self._pool_ids = set()
        # 本批失败过的 id：放回池子重试一次，别让一次 429 把作品永久丢掉
        self._retried_ids = set()
        self._related_crawl = None
        self._related_pending = []

    # -- 日志 / 状态 -------------------------------------------------------

    def _log(self, level, text):
        entry = {"t": now_ms(), "level": str(level), "text": str(text)}
        with self.lock:
            self.log.append(entry)
            if len(self.log) > 120:
                del self.log[:-120]
        safe_print(f"[{time.strftime('%H:%M:%S')}] [扫描 {self.id}] [{level}] {text}", flush=True)

    def is_running(self):
        with self.lock:
            return self.state == "running"

    def stop(self):
        self.cancel_event.set()
        downloader = self.downloader
        if downloader is not None:
            downloader.cancel_event.set()

    def snapshot(self):
        with self.lock:
            current_time = now_ms()
            elapsed = round(max(0.0, ((self.finished_at or current_time) - self.started_at) / 1000.0), 2)
            downloader = self.downloader
            download = None
            if downloader is not None:
                try:
                    ds = downloader.snapshot()
                    download = {
                        key: ds.get(key)
                        for key in ("state", "done_pages", "total_pages", "done_works", "total_works",
                                    "total_bytes", "speed_bps", "speed_pages", "current")
                    }
                except Exception:  # noqa: BLE001
                    download = None
            return {
                "id": self.id,
                "state": self.state,
                "phase": self.phase,
                "error": self.error,
                "created_at": self.created_at,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "elapsed_seconds": elapsed,
                "batch_size": self.batch_size,
                "batch_index": self.batch_index,
                "inspected_total": self.inspected_total,
                "downloaded_total": self.downloaded_total,
                "hits_total": self.hits_total,
                "failed_total": self.failed_total,
                "current_batch": [dict(entry) for entry in self.current_batch],
                "download": download,
                "hits": [dict(entry) for entry in self.hits[-60:]],
                "batches": [dict(entry) for entry in self.batches],
                "log": [dict(entry) for entry in self.log[-80:]],
                "session_dir": self.session_dir,
                "session_rel": self.session_rel,
                "hits_rel": self._hits_rel(),
                "report_path": self.report_path,
                "output_dir": STATE.output_dir,
                "config": {
                    "mode": self.config.get("mode"),
                    "tags": list(self.config.get("tags") or []),
                    "ids": list(self.config.get("ids") or []),
                    "r18": bool(self.config.get("r18")),
                    "min_bookmarks": int(self.config.get("min_bookmarks") or 0),
                    "pages_limit": int(self.config.get("pages_limit") or 0),
                    "concurrency": int(self.config.get("concurrency") or 4),
                    "seed_tag_limit": int(self.config.get("seed_tag_limit") or 6),
                    "include_related": bool(self.config.get("include_related")),
                    "max_batches": int(self.config.get("max_batches") or 0),
                    "max_disk_gb": float(self.config.get("max_disk_gb") or 0),
                },
            }

    # -- 准备 --------------------------------------------------------------

    def _hits_rel(self):
        if not self.session_dir:
            return ""
        path = os.path.join(self.session_dir, "命中作品")
        if not os.path.isdir(path):
            return ""
        return os.path.relpath(path, STATE.output_dir).replace("\\", "/")

    def get_work(self, work_id):
        with self.lock:
            for work in self.works:
                if _int(work.get("id"), 0) == _int(work_id, 0):
                    return work
        return None

    def _describe_exposure(self, file_results, fields, markers):
        """把命中字段归纳成人类可读的“暴露情况”。"""
        file_count = len({entry.get("file") for entry in file_results if entry.get("file")})
        return describe_exposure(fields, markers, file_count)

    def _write_metadata_record(self, work_dir, record):
        try:
            path = os.path.join(work_dir, "metadata_scan.json")
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(record, handle, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
        except OSError as exc:
            self._log("warn", f"写入 metadata_scan.json 失败 {record.get('id')}：{exc}")
            _silent_remove(os.path.join(work_dir, "metadata_scan.json.tmp"))

    def _relocate_hit(self, record):
        """把命中作品从 batch 目录移到会话的「命中作品」文件夹，和普通作品隔离。"""
        src = os.path.join(STATE.output_dir, str(record.get("dir") or "").replace("/", os.sep))
        if not os.path.isdir(src):
            return
        hits_root = os.path.join(self.session_dir, "命中作品")
        try:
            os.makedirs(hits_root, exist_ok=True)
        except OSError as exc:
            self._log("warn", f"创建命中作品目录失败：{exc}")
            return
        base = os.path.basename(src.rstrip("\\/"))
        dest = os.path.join(hits_root, base)
        suffix = 2
        while os.path.exists(dest):
            dest = os.path.join(hits_root, f"{base}_{suffix}")
            suffix += 1
        try:
            shutil.move(src, dest)
        except OSError as exc:
            self._log("warn", f"移动命中作品 {record.get('id')} 失败，保留在批次目录：{exc}")
            return
        record["dir"] = os.path.relpath(dest, STATE.output_dir).replace("\\", "/")
        record["isolated"] = True
        self._write_metadata_record(dest, record)

    def _prepare(self):
        STATE.client.ensure_token()
        root = os.path.join(STATE.output_dir, AI_SCAN_DIR_NAME)
        os.makedirs(root, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        session_name = f"{stamp}_{self.id[:6]}"
        self.session_dir = os.path.join(root, session_name)
        os.makedirs(self.session_dir, exist_ok=True)
        self.session_rel = os.path.relpath(self.session_dir, STATE.output_dir).replace("\\", "/")
        self.report_path = os.path.join(self.session_dir, "report.json")
        self._load_previous_scanned()
        self._load_words()
        self._log("info", f"扫描会话目录：{self.session_dir}")

    def _load_previous_scanned(self):
        """把历史扫描报告里的作品 ID 载入 seen，避免重启后重复扫同一批。"""
        if not self.config.get("skip_scanned", True):
            return
        root = os.path.join(STATE.output_dir, AI_SCAN_DIR_NAME)
        if os.path.isdir(root):
            try:
                sessions = [entry.path for entry in os.scandir(root) if entry.is_dir()]
            except OSError:
                sessions = []
            # 以前只看最近 8 个会话：更早的会话一旦超出，里面的作品会被重新下载。
            # 报告很小（几 KB），全读一遍远比重复下载便宜。
            for path in sessions:
                report = os.path.join(path, "report.json")
                if not os.path.isfile(report):
                    continue
                try:
                    with open(report, encoding="utf-8") as handle:
                        data = json.load(handle)
                except (OSError, ValueError):
                    continue
                for work in data.get("works", []) or []:
                    work_id = _int(work.get("id"), 0)
                    if work_id > 0:
                        self.seen_ids.add(work_id)

        # 报告可能缺失（进程被强杀时整批都没写），但磁盘上的作品目录还在。
        # 光信 report 会导致这些作品被重新下载成第二份目录，所以再补一遍索引 ——
        # 只补"扫描目录下的"或"带扫描记录的"，普通下载作品不在 skip_scanned 的语义里。
        index = _library_index()
        if index is not None:
            try:
                for work in index.all_works():
                    rel = str(work.get("dir_rel") or "")
                    if work.get("has_scan") or rel.startswith(AI_SCAN_DIR_NAME + "/"):
                        work_id = _int(work.get("work_id"), 0)
                        if work_id > 0:
                            self.seen_ids.add(work_id)
            except Exception:  # noqa: BLE001 - 索引坏了不影响扫描本身
                pass
        if self.seen_ids:
            self._log("info", f"已跳过历史扫描过的作品 {len(self.seen_ids)} 个")

    def _collect_seed_tags(self):
        """按作品找相似时，从种子作品提取画风标签，并收集相关推荐里的 AI 作品。"""
        seed_illusts = []
        author_names = set()
        for work_id in list(self.config.get("ids") or [])[:10]:
            try:
                detail = STATE.client.illust_detail(work_id)
            except PixivError as exc:
                self._log("warn", f"种子作品 {work_id} 详情获取失败：{exc}")
                continue
            seed_illusts.append(detail)
            user = get(detail, "user", default={}) or {}
            for key in ("name", "account"):
                value = str(get(user, key, default="") or "").strip().lower()
                if value:
                    author_names.add(value)

        holders = {}
        for illust in seed_illusts:
            work_id = _int(get(illust, "id", default=0))
            for name in illust_tags(illust):
                if _is_generic_tag(name) or name.strip().lower() in author_names:
                    continue
                holders.setdefault(name, set()).add(work_id)
        seed_count = max(1, len(seed_illusts))
        ranked = []
        for name, works in holders.items():
            weight = 0.6 + 0.8 * (len(works) / seed_count)
            if _is_style_tag(name):
                weight += 0.5
            ranked.append((min(2.0, weight), name))
        ranked.sort(key=lambda pair: (-pair[0], pair[1]))

        if self.config.get("include_related"):
            for illust in seed_illusts:
                work_id = _int(get(illust, "id", default=0))
                try:
                    related = STATE.client.illust_related(work_id)
                except PixivError as exc:
                    self._log("warn", f"种子 {work_id} 相关推荐失败：{exc}")
                    continue
                for candidate in get(related, "illusts", default=[]) or []:
                    self._add_pool_candidate(candidate)
        return [name for _weight, name in ranked]

    def _add_pool_candidate(self, illust):
        work_id = _int(get(illust, "id", default=0))
        if work_id <= 0 or work_id in self.seen_ids or work_id in self._pool_ids or work_id in self.seed_ids:
            return
        if not is_ai_work(illust):
            return
        if not passes_filters(
            illust,
            bool(self.config.get("r18")),
            str(self.config.get("work_type") or "all"),
            int(self.config.get("min_bookmarks") or 0),
            exclude_r18g=bool(self.config.get("exclude_r18g", True)),
            blocked_authors=set(self.config.get("blocked_author_ids") or []),
        ):
            return
        self._pool_ids.add(work_id)
        self._pool.append(illust)

    def _load_words(self):
        mode = self.config.get("mode") or "tag"
        if mode == "related":
            self._words = []
            seed_ids = list(self.config.get("ids") or [])[:10]
            crawl_config = {
                "r18": bool(self.config.get("r18")),
                "exclude_r18g": bool(self.config.get("exclude_r18g", True)),
                "blocked_author_ids": list(self.config.get("blocked_author_ids") or []),
                "work_type": str(self.config.get("work_type") or "all"),
                "min_bookmarks": int(self.config.get("min_bookmarks") or 0),
                "batch_size": self.batch_size,
                "skip_existing": False,
                "ai_only": True,
            }
            self._related_crawl = RelatedCrawl(
                f"{self.id}-related", seed_ids, crawl_config
            )
            self._related_pending = []
            self._log("info", f"相关推荐扫描：从 {len(self._related_crawl.seed_ids_used)} 个种子开始")
            return
        words = []
        if mode == "similar":
            tags = self._collect_seed_tags()
            limit = int(self.config.get("seed_tag_limit") or 6)
            for tag in tags[:limit]:
                words.append(f"{tag} AI生成")
            for tag in tags[: max(1, limit // 2)]:
                words.append(f"{tag} AIイラスト")
        else:
            tags = list(self.config.get("tags") or [])
            base = " ".join(tags)
            if any(token in base.lower() for token in ("ai生成", "aiイラスト")):
                words.append(base)
            else:
                words.extend(f"{base} {suffix}" for suffix in AI_SEARCH_SUFFIXES)
                words.append(base)
                if len(tags) > 1:
                    for tag in tags[:4]:
                        words.append(f"{tag} AI生成")

        deduped = []
        seen_words = set()
        for word in words:
            word = str(word or "").strip()
            if not word or word.lower() in seen_words:
                continue
            seen_words.add(word.lower())
            deduped.append(word)
        if not deduped:
            deduped = ["AI生成"]
        self._words = deduped
        preview = " / ".join(deduped[:6]) + (" …" if len(deduped) > 6 else "")
        self._log("info", f"搜索词：{preview}")

    # -- 发现 --------------------------------------------------------------

    def _drain_seed_queue(self, batch):
        """先把确认弹窗里的作品放进第一批，保证用户看到的和实际扫描的一致。"""
        while self._seed_queue and len(batch) < self.batch_size and not self.cancel_event.is_set():
            work_id = self._seed_queue.pop(0)
            if work_id in self.seen_ids:
                continue
            try:
                detail = STATE.client.illust_detail(work_id)
            except PixivError as exc:
                self._log("warn", f"确认列表里的作品 {work_id} 获取失败：{exc}")
                continue
            if not is_ai_work(detail):
                self._log("info", f"确认列表里的作品 {work_id} 不是 AI 作品，已跳过")
                continue
            if not passes_filters(
                detail,
                bool(self.config.get("r18")),
                str(self.config.get("work_type") or "all"),
                int(self.config.get("min_bookmarks") or 0),
                exclude_r18g=bool(self.config.get("exclude_r18g", True)),
                blocked_authors=set(self.config.get("blocked_author_ids") or []),
            ):
                continue
            self.seen_ids.add(work_id)
            batch.append(detail)

    def _drain_pool(self, batch):
        while self._pool and len(batch) < self.batch_size:
            illust = self._pool.pop(0)
            work_id = _int(get(illust, "id", default=0))
            if work_id in self.seen_ids or work_id in self.seed_ids:
                continue
            self.seen_ids.add(work_id)
            batch.append(illust)

    def _discover_related_batch(self, batch):
        """相关推荐模式：沿 related 队列找 AI 作品，供扫描批次使用。"""
        if self._seed_queue:
            self._drain_seed_queue(batch)
            if len(batch) >= self.batch_size:
                return batch
        if self._related_crawl is None:
            return batch
        attempts = 0
        pending = self._related_pending
        while len(batch) < self.batch_size and not self.cancel_event.is_set():
            while pending and len(batch) < self.batch_size:
                illust = pending.pop(0)
                work_id = _int(get(illust, "id", default=0))
                if work_id <= 0 or work_id in self.seen_ids or work_id in self.seed_ids:
                    continue
                self.seen_ids.add(work_id)
                batch.append(illust)
            if len(batch) >= self.batch_size:
                break
            data = self._related_crawl.next_batch(max(30, self.batch_size * 4))
            items = data.get("items") or []
            if not items and data.get("exhausted"):
                self._log("info", "相关推荐队列已走完")
                break
            pending.extend(items)
            attempts += 1
            if attempts > max(6, self.batch_size):
                break
            if not items:
                self.cancel_event.wait(0.8)
        return batch

    def _discover_batch(self):
        batch = []
        if self.config.get("mode") == "related":
            return self._discover_related_batch(batch)
        self._drain_seed_queue(batch)
        if len(batch) >= self.batch_size:
            return batch
        self._drain_pool(batch)
        attempts = 0
        max_attempts = max(10, self.batch_size * 2)
        while len(batch) < self.batch_size and not self.cancel_event.is_set() and attempts < max_attempts:
            self._drain_pool(batch)
            if len(batch) >= self.batch_size:
                break
            word = self._words[self._word_cursor % len(self._words)]
            self._word_cursor += 1
            next_url = self._word_next.get(word)
            try:
                data = STATE.client.search_illust(word, sort="date_desc", page_url=next_url)
            except PixivError as exc:
                self._log("warn", f"搜索「{word}」失败：{exc}")
                # 别清游标：清成 None 下一轮会从第 1 页重新开始，
                # 第 1 页的结果早已在 seen_ids 里，扫描原地打转还白烧配额
                attempts += 1
                self.cancel_event.wait(2.0)
                continue
            self._word_next[word] = get(data, "next_url", "nextUrl", default=None)
            illusts = get(data, "illusts", default=[]) or []
            if not illusts:
                self._word_next[word] = None
            for illust in illusts:
                self._add_pool_candidate(illust)
            self._drain_pool(batch)
            attempts += 1
            if len(batch) < self.batch_size:
                self.cancel_event.wait(0.6)
        return batch

    # -- 下载 + 检查 -------------------------------------------------------

    def _run_batch(self, illusts):
        self.batch_index += 1
        index = self.batch_index
        batch_dir = os.path.join(self.session_dir, f"batch_{index:03d}")
        os.makedirs(batch_dir, exist_ok=True)
        works = [{
            "id": _int(get(illust, "id", default=0)),
            "title": str(get(illust, "title", default="") or ""),
            "page_count": _int(get(illust, "page_count", "pageCount", default=0), 0),
        } for illust in illusts]

        with self.lock:
            self.current_batch = [{
                "id": work["id"], "title": work["title"], "state": "queued",
                "pages": work["page_count"], "pages_done": 0, "hit": False,
            } for work in works]
            self.phase = "downloading"
        self._log("info", f"第 {index} 批：下载 {len(works)} 个 AI 作品")

        job = DownloadJob(
            f"scan-{self.id}-{index}",
            works,
            concurrency=int(self.config.get("concurrency") or 4),
            pages_limit=1,  # 检查只看第一页，不必先下整本
            skip_existing=False,
        )
        job.output_dir = batch_dir
        job.classify = False  # 分类和搬移由扫描任务自己做
        job._log = lambda level, text: self._log(level, f"[批次{index}] {text}")  # noqa: E731
        if self.cancel_event.is_set():
            # 停止请求可能正好落在"发现完成 → downloader 赋值"之间，
            # 这里必须把取消传递下去，否则整批还会照常下完
            job.cancel_event.set()
        self.downloader = job
        try:
            job.run()
        finally:
            self.downloader = None

        with self.lock:
            self.phase = "inspecting"
            self.downloaded_total += job.done_works
            self.failed_total += job.failed_works

        records = []
        batch_hits = 0
        item_hit = {}
        pending_relocate = []
        for item in list(job._items):
            if item.get("state") == "done" and item.get("dir"):
                record = self._inspect_work(item, index)
                if record is None:
                    continue
                records.append(record)
                item_hit[record["id"]] = bool(record.get("has_metadata"))
                with self.lock:
                    self.inspected_total += 1
                    if record.get("has_metadata"):
                        self.hits_total += 1
                        batch_hits += 1
                        self.hits.append(self._hit_summary(record))
                        exposure = record.get("exposure") or {}
                        self._log("warn", f"命中元数据 {record['id']}《{record['title'][:24]}》：{exposure.get('summary') or ', '.join(record.get('fields', {}).keys())[:80]}")
                if record.get("has_metadata"):
                    # 搬目录是几十 MB 的 IO，绝不能放在锁里做：
                    # 前端每秒轮询 snapshot()、停止按钮也要拿这把锁，命中越多界面越卡
                    pending_relocate.append(record)
            elif item.get("state") == "failed":
                self._log("warn", f"作品 {item['id']} 下载失败：{item.get('error') or '未知错误'}")

        if pending_relocate and self.config.get("full_hits", True) and not self.cancel_event.is_set():
            self._download_full_hits(works, pending_relocate, batch_dir, index)
        for record in pending_relocate:
            self._relocate_hit(record)
        if not self.config.get("keep_misses", True):
            self._drop_misses(records, batch_dir)

        self._requeue_failed(job._items)

        with self.lock:
            self.works.extend(records)
            self.batches.append({
                "index": index,
                "dir": os.path.relpath(batch_dir, STATE.output_dir).replace("\\", "/"),
                "works": len(works),
                "downloaded": job.done_works,
                "hits": batch_hits,
            })
            for entry in self.current_batch:
                entry["hit"] = item_hit.get(entry["id"], False)
                job_item = next((it for it in job._items if it["id"] == entry["id"]), None)
                if job_item is not None:
                    entry["state"] = job_item.get("state") or entry["state"]
                    entry["pages"] = job_item.get("pages") or entry["pages"]
                    entry["pages_done"] = job_item.get("pages_done") or 0
                if entry["hit"]:
                    entry["state"] = "hit"
        self._write_report()
        self._log("info", f"第 {index} 批完成：下载 {job.done_works}，命中 {batch_hits}")

    def _download_full_hits(self, works, hits, batch_dir, index):
        """只给命中的作品补下整本。"""
        wanted = {record["id"] for record in hits}
        job = DownloadJob(
            f"scan-{self.id}-{index}-full",
            [work for work in works if work["id"] in wanted],
            concurrency=int(self.config.get("concurrency") or 4),
            pages_limit=int(self.config.get("pages_limit") or 0),
            skip_existing=False,
        )
        job.output_dir = batch_dir
        job.classify = False  # 分类和搬移由扫描任务自己做
        job._log = lambda level, text: self._log(level, f"[批次{index} 整本] {text}")  # noqa: E731
        if self.cancel_event.is_set():
            job.cancel_event.set()
        self.downloader = job
        try:
            job.run()
        finally:
            self.downloader = None
        if job.failed_works:
            self._log("warn", f"{job.failed_works} 个命中作品整本下载失败，已保留第一页")

    def _drop_misses(self, records, batch_dir):
        """删掉未命中作品的检查用图片；只删本批目录里面的子目录。"""
        root = os.path.abspath(batch_dir)
        for record in records:
            if record.get("has_metadata") or record.get("damaged_files") or not record.get("dir"):
                continue
            path = os.path.abspath(os.path.join(STATE.output_dir, record["dir"]))
            if not path.startswith(root + os.sep):
                continue
            shutil.rmtree(path, ignore_errors=True)
            _forget_work_dir(record["id"])
            record["dir"] = ""

    def _goal_reached(self):
        goal = int(self.config.get("hits_goal") or 0)
        limit = int(self.config.get("max_inspect") or 0)
        if goal and self.hits_total >= goal:
            self._log("info", f"已找到 {self.hits_total} 个命中，达到目标，自动结束")
            return True
        if limit and self.inspected_total >= limit:
            self._log("info", f"已检查 {self.inspected_total} 个，达到上限，自动结束")
            return True
        return False

    def _requeue_failed(self, items):
        """本批下载失败的作品放回池子，整个会话里再试一次。

        发现阶段一看到作品就写进 seen_ids，而失败只打一行日志：
        一次超时/429 之后，这个 id 会被后续所有发现步骤当成"见过"过滤掉，
        本次扫描再也不会尝试。这里把它拎出来、清掉 seen 标记、放回池子。
        """
        for item in items:
            if item.get("state") != "failed":
                continue
            work_id = item.get("id")
            if not work_id or work_id in self._retried_ids:
                continue
            self._retried_ids.add(work_id)
            self.seen_ids.discard(work_id)
            self._pool_ids.discard(work_id)
            detail = item.get("_detail")
            self._pool.append(detail if isinstance(detail, dict) else {
                "id": work_id, "title": item.get("title") or "",
            })
            self._log("info", f"作品 {work_id} 失败，已放回队列重试一次")

    def _inspect_work(self, item, batch_index):
        work_id = item["id"]
        work_dir = item["dir"]
        detail = item.get("_detail") or {}
        try:
            files = sorted(
                name for name in os.listdir(work_dir)
                if IMAGE_FILE_RE.match(name) and not name.endswith(".part")
            )
        except OSError as exc:
            self._log("warn", f"检查 {work_id} 时无法读取目录：{exc}")
            return None

        file_results = []
        family, model_name = "unknown", ""
        markers = set()
        fields = {}
        evidence = ""
        # AI 元数据扫描只扫每个作品的第一页（用户要求，速度也快很多）
        for name in files[:1]:
            path = os.path.join(work_dir, name)
            if _inspect_image is None:
                result = {"ok": False, "error": "metadata_inspect.py 未加载", "format": "unknown",
                          "has_metadata": False, "has_ai_markers": False, "damaged": False,
                          "generation_markers": [], "fields": {}, "evidence": ""}
            else:
                try:
                    result = _inspect_image(path)
                except Exception as exc:  # noqa: BLE001
                    result = {"ok": False, "error": str(exc), "format": "unknown",
                              "has_metadata": False, "has_ai_markers": False, "damaged": False,
                              "generation_markers": [], "fields": {}, "evidence": ""}
            # 命中判定用"有没有 AI 痕迹"，不是"有没有任何元数据"：
            # 只有 EXIF Artist 的普通图不该算命中，装了 Lightroom 的照片也不该算
            has = bool(result.get("has_ai_markers", result.get("has_metadata")))
            has_any = bool(result.get("has_metadata"))
            family, model_name = detect_model_family(result.get("fields"))
            wanted = self.config.get("families") or []
            if has and wanted and family not in wanted:
                self._log("info", f"{work_id} 有生成参数，但模型是 {model_name or '未知'}，不在所选系列")
                has = False
            file_markers = [str(marker) for marker in (result.get("generation_markers") or [])]
            markers.update(file_markers)
            result_fields = result.get("fields") or {}
            for key, value in list(result_fields.items())[:12]:
                full_key = f"{name}:{key}"
                if len(fields) < 16 and full_key not in fields:
                    fields[full_key] = str(value)[:4000]
            if has and not evidence:
                evidence = str(result.get("evidence") or "")[:300]
            file_results.append({
                "file": name,
                "format": result.get("format"),
                "has_metadata": has,
                "has_any_metadata": has_any,
                "damaged": bool(result.get("damaged")),
                "markers": file_markers[:12],
                "fields": list(result_fields.keys())[:12],
                "evidence": str(result.get("evidence") or "")[:300],
                "error": result.get("error"),
            })

        has_metadata = any(entry["has_metadata"] for entry in file_results)
        has_any_metadata = any(entry.get("has_any_metadata") for entry in file_results)
        damaged_files = sum(1 for entry in file_results if entry.get("damaged"))
        tags = [pair.get("name") for pair in illust_tag_pairs(detail)]
        sorted_markers = sorted(markers)
        exposure = self._describe_exposure(file_results, fields, sorted_markers) if has_metadata else {
            "level": "无", "summary": "", "categories": [], "field_count": 0, "sources": [], "files": 0,
        }
        record = {
            "id": work_id,
            "title": str(item.get("title") or ""),
            "author": illust_author(detail),
            "type": str(get(detail, "type", default="illust") or "illust"),
            "ai_type": _int(get(detail, "illust_ai_type", "illustAiType", default=0)),
            "page_count": _int(get(detail, "page_count", "pageCount", default=len(file_results)), len(file_results)),
            "x_restrict": _int(get(detail, "x_restrict", "xRestrict", default=0)),
            "tags": tags[:30],
            "batch": batch_index,
            "dir": os.path.relpath(work_dir, STATE.output_dir).replace("\\", "/"),
            "thumb_url": illust_thumb_url(detail),
            "family": family,
            "model": model_name,
            "has_metadata": has_metadata,
            # 有元数据的作品（可能只是 Artist）单独记一份，和"命中 AI 痕迹"区分开
            "has_any_metadata": has_any_metadata,
            "damaged_files": damaged_files,
            "markers": sorted_markers,
            "fields": fields,
            "evidence": evidence,
            "exposure": exposure,
            "files": file_results,
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()),
        }
        self._write_metadata_record(work_dir, record)
        return record

    def _hit_summary(self, record):
        return {
            "id": record["id"],
            "title": record["title"],
            "family": record.get("family"),
            "model": record.get("model"),
            "author": record.get("author") or {},
            "ai_type": record.get("ai_type"),
            "x_restrict": record.get("x_restrict"),
            "batch": record.get("batch"),
            "thumb_url": record.get("thumb_url") or "",
            "markers": list(record.get("markers") or [])[:8],
            "field_keys": list((record.get("fields") or {}).keys())[:6],
            "field_count": len(record.get("fields") or {}),
            "evidence": record.get("evidence") or "",
            "exposure": record.get("exposure") or {},
            "dir": record.get("dir") or "",
            "isolated": bool(record.get("isolated")),
            "page_count": record.get("page_count"),
        }

    # -- 报告 --------------------------------------------------------------

    @staticmethod
    def _atomic_write_text(path, text):
        """原子写文本：成功返回 True，失败打警告并返回 False（别假装写成功了）。

        临时文件名必须唯一：主任务和重试任务、或两个扫描同时写同一路径时，
        固定用 ``path + ".tmp"`` 会互相截断，最后落盘的内容可能是另一份。
        """
        directory = os.path.dirname(os.path.abspath(path)) or "."
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".tmp-", suffix=".json", dir=directory)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(text)
                # Windows 上两个线程同时 replace 到同一路径，会有一方短暂拿到
                # "拒绝访问"；重试几次就过去了，不必把这个抖动报给用户
                last_error = None
                for _ in range(5):
                    try:
                        os.replace(tmp, path)
                        return True
                    except PermissionError as exc:
                        last_error = exc
                        time.sleep(0.02)
                raise last_error
            except OSError:
                _silent_remove(tmp)
                raise
        except OSError as exc:
            safe_print(f"[警告] 写入失败 {path}：{exc}", flush=True)
            return False

    def _write_report(self):
        if not self.session_dir:
            return
        with self.lock:
            works = list(self.works)
            batches = list(self.batches)
            stats = {
                "inspected": self.inspected_total,
                "downloaded": self.downloaded_total,
                "hits": self.hits_total,
                "failed": self.failed_total,
                "batches": self.batch_index,
            }
            config = {
                "mode": self.config.get("mode"),
                "tags": list(self.config.get("tags") or []),
                "ids": list(self.config.get("ids") or []),
                "r18": bool(self.config.get("r18")),
                "min_bookmarks": int(self.config.get("min_bookmarks") or 0),
                "pages_limit": int(self.config.get("pages_limit") or 0),
                "batch_size": self.batch_size,
            }
        payload = {
            "scan_id": self.id,
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started_at / 1000.0)),
            "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "state": self.state,
            "session": self.session_rel,
            "config": config,
            "stats": stats,
            "batches": batches,
            "works": works,
        }
        self._atomic_write_text(
            self.report_path,
            json.dumps(payload, ensure_ascii=False, indent=2),
        )
        self._atomic_write_text(os.path.join(self.session_dir, "report.md"), self._build_markdown(payload))

    def _build_markdown(self, payload):
        lines = [
            "# AI 元数据扫描报告",
            "",
            f"- 开始时间：{payload['started_at']}",
            f"- 扫描方向：{'按作品找相似' if payload['config']['mode'] == 'similar' else '按标签搜索'}",
            f"- 条件：{json.dumps(payload['config'], ensure_ascii=False)}",
            f"- 批次：{payload['stats']['batches']}，下载 {payload['stats']['downloaded']} 个，检查 {payload['stats']['inspected']} 个，命中 {payload['stats']['hits']} 个",
            "",
            "## 命中作品",
            "",
        ]
        hits = [work for work in payload["works"] if work.get("has_metadata")]
        if not hits:
            lines.append("本次没有发现残留生成参数。")
        for work in hits:
            lines.append(f"### [{work['id']}](https://www.pixiv.net/artworks/{work['id']}) {work.get('title') or ''}")
            lines.append("")
            lines.append(f"- 作者：{(work.get('author') or {}).get('name') or '未知'}")
            lines.append(f"- 页数：{work.get('page_count')}　批次：{work.get('batch')}")
            lines.append(f"- 目录：{work.get('dir')}")
            exposure = work.get("exposure") or {}
            if exposure.get("summary"):
                lines.append(f"- 暴露情况（{exposure.get('level') or '?'}）：{exposure['summary']}")
            if work.get("markers"):
                lines.append(f"- 特征：{', '.join(work['markers'])}")
            if work.get("fields"):
                lines.append(f"- 字段：{', '.join(list(work['fields'].keys())[:12])}")
                lines.append("- 原始字段值（截断）：")
                for key, value in list(work["fields"].items())[:12]:
                    cleaned = str(value)[:800].replace("\n", " ").replace("\r", " ")
                    lines.append(f"  - `{key}`：{cleaned}")
            if work.get("evidence"):
                lines.append(f"- 证据：{work['evidence']}")
            lines.append("")
        lines.append("## 未命中的作品")
        lines.append("")
        misses = [work for work in payload["works"] if not work.get("has_metadata")]
        if not misses:
            lines.append("无。")
        for work in misses:
            lines.append(f"- {work['id']} {work.get('title') or ''}")
        lines.append("")
        return "\n".join(lines)

    # -- 主流程 ------------------------------------------------------------

    def _session_size_bytes(self):
        total = 0
        try:
            for root, _dirs, files in os.walk(self.session_dir):
                for name in files:
                    try:
                        total += os.path.getsize(os.path.join(root, name))
                    except OSError:
                        pass
        except OSError:
            pass
        return total

    def run(self):
        try:
            self._prepare()
            while not self.cancel_event.is_set() and not self._goal_reached():
                max_batches = int(self.config.get("max_batches") or 0)
                if max_batches and self.batch_index >= max_batches:
                    self._log("info", f"已达到设置的最大批次 {max_batches}，停止扫描")
                    break
                max_disk_gb = float(self.config.get("max_disk_gb") or 0)
                if max_disk_gb and self._session_size_bytes() >= max_disk_gb * 1024 ** 3:
                    self._log("warn", f"扫描目录已达到 {max_disk_gb:g} GB 上限，停止扫描")
                    break
                self.phase = "discovering"
                batch = self._discover_batch()
                if self.cancel_event.is_set():
                    break
                if not batch:
                    # 持续扫描时"搜到的全是见过的"迟早是常态。以前这里只会每 10 秒
                    # 重试一次、永远不停：max_batches 只在有批次时自增，磁盘上限也因为
                    # 没有新目录而永不触发，用户设的上限形同虚设。
                    self.empty_rounds += 1
                    if self.empty_rounds >= self.MAX_EMPTY_ROUNDS:
                        self._log("info", f"连续 {self.empty_rounds} 轮没有发现新的作品，自动结束扫描")
                        break
                    wait = min(10 * self.empty_rounds, 60)
                    self._log("warn", f"本轮没有发现新的 AI 作品，{wait} 秒后重试"
                                      f"（连续 {self.empty_rounds}/{self.MAX_EMPTY_ROUNDS} 轮）")
                    self.phase = "waiting"
                    self.cancel_event.wait(wait)
                    continue
                self.empty_rounds = 0
                self._run_batch(batch)
                self.cancel_event.wait(1.5)
        except PixivError as exc:
            with self.lock:
                self.state = "error"
                self.error = str(exc)
            self._log("error", f"扫描中止：{exc}")
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            with self.lock:
                self.state = "error"
                self.error = str(exc)
            self._log("error", f"扫描异常：{exc}")
        finally:
            downloader = self.downloader
            if downloader is not None:
                downloader.cancel_event.set()
            with self.lock:
                if self.state == "running":
                    self.state = "stopped" if self.cancel_event.is_set() else "done"
                self.phase = "finished"
                self.finished_at = now_ms()
                self.downloader = None
            try:
                self._write_report()
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            self._log("info", f"扫描结束：下载 {self.downloaded_total} 个，检查 {self.inspected_total} 个，命中 {self.hits_total} 个")
            with STATE.scans_lock:
                if STATE.active_scan is self:
                    STATE.active_scan = None


def normalize_scan_config(payload):
    mode = str(payload.get("mode") or "tag").lower()
    if mode not in ("tag", "similar", "related"):
        raise PixivError(f"不支持的扫描方向：{mode}", 400)
    tags = parse_tags(payload.get("tags"))
    ids = parse_ids(payload.get("ids"))[:10]
    if mode == "tag" and not tags:
        raise PixivError("AI 扫描需要至少一个标签", 400)
    if mode in ("similar", "related") and not ids:
        raise PixivError("AI 扫描需要至少一个种子作品 ID", 400)
    default_batch = _clamp_int(STATE.settings.get("scan_batch_size"), 1, 50, 10)
    max_batches = _clamp_int(
        payload.get("max_batches", STATE.settings.get("scan_max_batches")), 0, 1000,
        int(STATE.settings.get("scan_max_batches") or 0),
    )
    try:
        max_disk_gb = max(0.0, float(payload.get("max_disk_gb", STATE.settings.get("scan_max_disk_gb", 0))))
    except (TypeError, ValueError):
        max_disk_gb = float(STATE.settings.get("scan_max_disk_gb") or 0)
    # 作品类型：和预览用同一个校验，别让"漫画"在现场被静默改成"全部"
    work_type = str(payload.get("work_type") or "all").lower()
    if work_type not in ("all", "manga", "illust"):
        work_type = "all"
    return {
        "mode": mode,
        "tags": tags[:10],
        "ids": ids,
        "r18": _bool(payload.get("r18"), False),
        "exclude_r18g": _bool(payload.get("exclude_r18g"), True),
        "blocked_author_ids": sorted(parse_blocked_author_ids(payload)),
        "seed_ids": parse_ids(payload.get("seed_ids"))[:50],
        "work_type": work_type,
        "min_bookmarks": max(0, _int(payload.get("min_bookmarks"), 0)),
        "seed_tag_limit": _clamp_int(payload.get("seed_tag_limit"), 1, 12, 6),
        "include_related": _bool(payload.get("include_related"), True),
        "pages_limit": max(0, _int(payload.get("pages_limit"), 0)),
        "concurrency": _clamp_int(payload.get("concurrency"), 1, 8, 4),
        "hits_goal": max(0, _int(payload.get("hits_goal"), 0)),
        "max_inspect": max(0, _int(payload.get("max_inspect"), 0)),
        "keep_misses": _bool(payload.get("keep_misses"), True),
        "full_hits": _bool(payload.get("full_hits"), True),
        "skip_scanned": _bool(payload.get("skip_scanned"), True),
        "families": [f for f in (payload.get("families") or []) if f in ("anima", "sdxl", "unknown")],
        "batch_size": _clamp_int(payload.get("batch_size"), 1, 50, default_batch),
        "max_batches": max_batches,
        "max_disk_gb": max_disk_gb,
        "skip_scanned": _bool(payload.get("skip_scanned"), True),
    }


def api_scan_start(payload):
    config = normalize_scan_config(payload)
    if not STATE.client.refresh_token and not STATE.key_data.get("refresh_token"):
        raise PixivError("尚未连接 Pixiv，请先填写 refresh_token", 401)
    with STATE.jobs_lock:
        active = STATE.active_job
        if active is not None and active.is_running():
            raise PixivError("普通下载任务进行中，请先等待完成", 409)
    with STATE.scans_lock:
        scan = STATE.active_scan
        if scan is not None and scan.is_running():
            raise PixivError("已有 AI 元数据扫描在运行", 409)
        scan_id = uuid.uuid4().hex[:12]
        scan = ScanJob(scan_id, config)
        STATE.scans[scan_id] = scan
        STATE.active_scan = scan
        finished = [(sid, item) for sid, item in STATE.scans.items() if not item.is_running()]
        finished.sort(key=lambda pair: pair[1].created_at)
        for sid, _item in finished[: max(0, len(STATE.scans) - 10)]:
            STATE.scans.pop(sid, None)
    threading.Thread(target=scan.run, name=f"scan-{scan_id}", daemon=True).start()
    safe_print(f"[扫描] 创建 AI 元数据扫描 {scan_id}", flush=True)
    return {"ok": True, "scan_id": scan_id}


def api_scan_snapshot(scan_id):
    with STATE.scans_lock:
        scan = STATE.scans.get(scan_id)
    if scan is None:
        raise PixivError("扫描任务不存在", 404)
    return {"ok": True, "scan": scan.snapshot()}


def api_scan_stop(scan_id):
    with STATE.scans_lock:
        scan = STATE.scans.get(scan_id)
    if scan is None:
        raise PixivError("扫描任务不存在", 404)
    if not scan.is_running():
        raise PixivError("扫描已经结束", 400)
    scan.stop()
    return {"ok": True}


def api_scan_active():
    with STATE.scans_lock:
        scan = STATE.active_scan
    if scan is None:
        return {"ok": True, "scan_id": None, "scan": None}
    return {"ok": True, "scan_id": scan.id, "scan": scan.snapshot()}


def api_scan_hit(scan_id, work_id):
    """按需返回单个命中作品的完整元数据，供前端展开查看。"""
    with STATE.scans_lock:
        scan = STATE.scans.get(scan_id)
    if scan is None:
        raise PixivError("扫描任务不存在", 404)
    record = scan.get_work(work_id)
    if record is None:
        raise PixivError("该扫描记录里没有这个作品", 404)
    return {"ok": True, "hit": record}


# --- 历史扫描 ---------------------------------------------------------------

def _scan_history_root():
    return os.path.join(STATE.output_dir, "AI元数据扫描")


def _validate_scan_session(session):
    name = str(session or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise PixivError("非法的扫描会话名", 400)
    root = os.path.abspath(_scan_history_root())
    path = os.path.abspath(os.path.join(root, name))
    if not path.lower().startswith(root.lower() + os.sep):
        raise PixivError("非法的扫描会话路径", 400)
    if not os.path.isdir(path):
        raise PixivError("扫描会话不存在", 404)
    return name, path


def _load_scan_report(session):
    name, path = _validate_scan_session(session)
    report = os.path.join(path, "report.json")
    if not os.path.isfile(report):
        raise PixivError("该扫描会话没有 report.json", 404)
    try:
        with open(report, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise PixivError(f"读取扫描报告失败：{exc}", 500) from exc
    if not isinstance(data, dict):
        raise PixivError("扫描报告格式不正确", 500)
    return name, path, data


def _report_hit_summary(work):
    return {
        "id": _int(work.get("id"), 0),
        "title": str(work.get("title") or ""),
        "author": work.get("author") or {},
        "batch": work.get("batch"),
        "thumb_url": work.get("thumb_url") or "",
        "markers": list(work.get("markers") or [])[:8],
        "field_keys": list((work.get("fields") or {}).keys())[:6],
        "field_count": len(work.get("fields") or {}),
        "evidence": work.get("evidence") or "",
        "exposure": work.get("exposure") or {},
        "dir": work.get("dir") or "",
        "page_count": work.get("page_count"),
        "ai_type": work.get("ai_type"),
        "x_restrict": work.get("x_restrict"),
    }


def api_scan_history():
    root = _scan_history_root()
    sessions = []
    try:
        entries = [entry for entry in os.scandir(root) if entry.is_dir()]
    except OSError:
        entries = []
    entries.sort(key=lambda entry: entry.name, reverse=True)
    limit = _clamp_int(STATE.settings.get("history_limit"), 5, 200, 30)
    for entry in entries[:limit]:
        report = os.path.join(entry.path, "report.json")
        if not os.path.isfile(report):
            continue
        try:
            with open(report, encoding="utf-8") as handle:
                data = json.load(handle)
            stats = data.get("stats") or {}
            config = data.get("config") or {}
            sessions.append({
                "session": entry.name,
                "started_at": data.get("started_at") or "",
                "updated_at": data.get("updated_at") or "",
                "state": data.get("state") or "",
                "stats": stats,
                "mode": config.get("mode") or "",
                "tags": config.get("tags") or [],
                "ids": config.get("ids") or [],
                "batch_size": config.get("batch_size") or 0,
            })
        except (OSError, ValueError):
            continue
    return {"ok": True, "sessions": sessions}


def api_scan_history_hits(session, query, offset=0, limit=20, level=""):
    name, path, data = _load_scan_report(session)
    works = [work for work in (data.get("works") or []) if work.get("has_metadata")]
    needle = str(query or "").strip().lower()
    if needle:
        def match(work):
            blob = " ".join([
                str(work.get("title") or ""),
                str(work.get("id") or ""),
                " ".join((work.get("fields") or {}).keys()),
                " ".join(work.get("markers") or []),
                str(work.get("evidence") or ""),
            ]).lower()
            return needle in blob
        works = [work for work in works if match(work)]
    if level:
        works = [work for work in works
                 if str((work.get("exposure") or {}).get("level") or "") == level]
    works.sort(key=lambda work: _int(work.get("id"), 0))
    total = len(works)
    offset = max(0, min(offset, total))
    limit = max(1, min(limit, 100))
    page = works[offset:offset + limit]
    return {
        "ok": True,
        "session": name,
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": [_report_hit_summary(work) for work in page],
        "report": {
            "started_at": data.get("started_at") or "",
            "stats": data.get("stats") or {},
            "mode": (data.get("config") or {}).get("mode") or "",
        },
    }


def api_scan_history_hit(session, work_id):
    _name, _path, data = _load_scan_report(session)
    for work in data.get("works") or []:
        if _int(work.get("id"), 0) == _int(work_id, 0):
            return {"ok": True, "hit": work}
    raise PixivError("该扫描报告里没有这个作品", 404)


def api_scan_history_export(session, fmt="csv"):
    _name, _path, data = _load_scan_report(session)
    works = [work for work in (data.get("works") or []) if work.get("has_metadata")]
    fmt = (fmt or "csv").lower()
    if fmt == "json":
        return {
            "ok": True,
            "filename": f"{session}_hits.json",
            "content": json.dumps(works, ensure_ascii=False, indent=2),
            "content_type": "application/json; charset=utf-8",
        }
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "title", "author", "level", "batch", "field_count",
                     "fields", "markers", "exposure", "dir", "pixiv_url"])
    for work in works:
        exposure = work.get("exposure") or {}
        writer.writerow([
            work.get("id"),
            work.get("title") or "",
            (work.get("author") or {}).get("name") or "",
            exposure.get("level") or "",
            work.get("batch") or "",
            len(work.get("fields") or {}),
            " | ".join((work.get("fields") or {}).keys()),
            " | ".join(work.get("markers") or []),
            exposure.get("summary") or "",
            work.get("dir") or "",
            f"https://www.pixiv.net/artworks/{work.get('id')}",
        ])
    return {
        "ok": True,
        "filename": f"{session}_hits.csv",
        "content": output.getvalue(),
        "content_type": "text/csv; charset=utf-8",
    }


def api_job_retry(job_id):
    with STATE.jobs_lock:
        job = STATE.jobs.get(job_id)
        if job is None:
            raise PixivError("任务不存在", 404)
        if job.is_running():
            raise PixivError("任务还在运行，不能重试", 409)
        failed = [item for item in job._items if item.get("state") == "failed" and item.get("id")]
        if not failed:
            raise PixivError("没有需要重试的失败作品", 400)
        active = STATE.active_job
        if active is not None and active.is_running():
            raise PixivError("已有任务在运行", 409)
        works = [{
            "id": item["id"],
            "title": item.get("title") or "",
            "page_count": item.get("pages") or 0,
        } for item in failed]
        new_id = uuid.uuid4().hex[:12]
        new_job = DownloadJob(
            new_id, works,
            concurrency=job.concurrency,
            pages_limit=job.pages_limit,
            skip_existing=False,
        )
        STATE.jobs[new_id] = new_job
        STATE.active_job = new_job
    threading.Thread(target=new_job.run, name=f"job-{new_id}", daemon=True).start()
    safe_print(f"[任务] 重试 {len(works)} 个失败作品，新任务 {new_id}", flush=True)
    return {"ok": True, "job_id": new_id, "retry_count": len(works)}


# ---------------------------------------------------------------------------
# 业务处理函数（供 HTTP 层调用）
# ---------------------------------------------------------------------------

def api_config():
    """引导信息。

    这里**不返回** refresh_token 原文：本服务在 loopback 上不为本机进程提供真实
    鉴权（api_token 只是挡网页跨源调用），把第三方凭据放在 HTTP 响应里等于
    谁都能取走。前端改成"密钥文件已就绪"的提示，连接时由后端自己读文件。
    """
    key_data = STATE.key_data or {}
    token = str(key_data.get("refresh_token") or "")
    account = str(key_data.get("account") or "")
    user = STATE.client.user or None
    return {
        "ok": True,
        "user": user,
        "has_key": bool(token),
        "key_file": STATE.key_path or KEY_FILE_IN_DIR,
        "output_dir": STATE.output_dir,
        "input_dir": INPUT_DIR,
        "layout": {
            "three_folders": THREE_FOLDER_LAYOUT,
            "app_dir": APP_DIR if THREE_FOLDER_LAYOUT else BASE_DIR,
            "code_dir": BASE_DIR,
        },
        "version": APP_VERSION,
        "has_default_token": bool(token),
        "key_account": account,
        "api_token": STATE.api_token,
        "auto_login": dict(STATE.auto_login),
        "settings": settings_snapshot(),
    }


def api_connect(payload):
    token = str(payload.get("refresh_token") or "").strip()
    if not token:
        # 前端不再从 /api/config 拿 token 预填输入框，这里用密钥文件兜底，
        # 保持"密钥文件已就绪时直接点连接"的体验。
        token = str((STATE.key_data or {}).get("refresh_token") or "").strip()
    if not token:
        raise PixivError("请填写 refresh_token", 400)
    remember = _bool(payload.get("remember"), False)
    user = STATE.client.login(token)
    saved_path = None
    if remember:
        saved_path = save_key_file(STATE.client.refresh_token or token, user.get("account") or "")
    display = user.get("name") or user.get("account") or ""
    return {
        "ok": True,
        "user": user,
        "message": f"已连接 {display}".strip(),
        "key_file": saved_path or STATE.key_path,
    }


# --- 通行密钥提取（OAuth2 PKCE + 本机工具缓存导入） -----------------------

TOKEN_EXTRACT_LOGIN_URL = "https://app-api.pixiv.net/web/v1/login"
TOKEN_EXTRACT_CALLBACK_URI = "https://app-api.pixiv.net/web/v1/users/auth/pixiv/callback"
TOKEN_LOGIN_HELPER = os.path.join(BASE_DIR, "token_login.py")
TOKEN_EXTRACT_HEADERS = {
    "User-Agent": "PixivIOSApp/7.13.3 (iOS 14.6; iPhone13,2)",
    "app-os-version": "14.6",
    "app-os": "ios",
    "Accept-Language": "zh-CN,zh;q=0.9,ja;q=0.8",
}


def _generate_pkce():
    verifier = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _parse_auth_code(text):
    pasted = str(text or "").strip()
    if not pasted:
        raise PixivError("请粘贴授权码或回调 URL", 400)
    if "code=" in pasted:
        query = pasted.split("?", 1)[1] if "?" in pasted else pasted
        values = urllib.parse.parse_qs(query).get("code") or []
        code = values[0].strip() if values else ""
    else:
        code = pasted
    if not code or any(character.isspace() for character in code):
        raise PixivError("没有在粘贴内容里找到授权码（code），请复制完整回调 URL 或 code 值", 400)
    return code


def _new_pkce_session():
    """创建一个 PKCE 会话，返回 (session_id, login_url)。"""
    now = time.time()
    with STATE.pkce_lock:
        for session_id, old in list(STATE.pkce_sessions.items()):
            if now - old["created_at"] > 1200:
                STATE.pkce_sessions.pop(session_id, None)
        verifier, challenge = _generate_pkce()
        session_id = uuid.uuid4().hex
        STATE.pkce_sessions[session_id] = {"verifier": verifier, "created_at": now}
    params = urllib.parse.urlencode({
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "client": "pixiv-android",
    })
    return session_id, f"{TOKEN_EXTRACT_LOGIN_URL}?{params}"


def _extract_key_from_code(code_text, verifier):
    """用授权码 + code_verifier 换 refresh_token（手动/内置登录窗口共用）。"""
    code = _parse_auth_code(code_text)
    http = build_http_session()
    try:
        response = http.post(
            OAUTH_URL,
            data={
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "include_policy": "true",
                "code": code,
                "code_verifier": verifier,
                "grant_type": "authorization_code",
                "redirect_uri": TOKEN_EXTRACT_CALLBACK_URI,
            },
            headers=TOKEN_EXTRACT_HEADERS,
            timeout=25,
        )
    except requests.RequestException as exc:
        raise PixivError(f"连接 Pixiv 失败：{exc}", 502) from exc
    finally:
        http.close()
    try:
        body = response.json()
    except ValueError as exc:
        raise PixivError(f"Pixiv 返回了非 JSON 响应（HTTP {response.status_code}）", 502) from exc
    if response.status_code != 200 or not body.get("access_token"):
        system_error = ((body.get("errors") or {}).get("system") or {}).get("message") or ""
        reason = body.get("error") or system_error or f"HTTP {response.status_code}"
        raise PixivError(f"授权码换取通行密钥失败（{reason}）。code 约 30 秒内有效，请重新登录再试。", 400)
    refresh_token = str(body.get("refresh_token") or "").strip()
    if not refresh_token:
        raise PixivError("Pixiv 没有返回 refresh_token，请重试", 502)
    user = normalize_user(body.get("user") or {}) or {}
    display = user.get("name") or user.get("account") or "Pixiv 账号"
    return {
        "ok": True,
        "refresh_token": refresh_token,
        "access_token": str(body.get("access_token") or ""),
        "expires_in": int(body.get("expires_in") or 0),
        "user": user,
        "message": f"已提取 {display} 的通行密钥",
    }


def api_token_extract_start(payload):
    """生成一次手动 PKCE 提取会话，返回需要在浏览器打开的 Pixiv 授权地址。"""
    session_id, login_url = _new_pkce_session()
    return {
        "ok": True,
        "session_id": session_id,
        "login_url": login_url,
        "expires_in": 1200,
    }


def api_token_extract_finish(payload):
    """用浏览器登录后拿到的授权码换取 refresh_token。"""
    session_id = str(payload.get("session_id") or "").strip()
    code_text = str(payload.get("code") or payload.get("url") or "").strip()
    if not session_id:
        raise PixivError("提取会话已失效，请重新打开 Pixiv 登录页", 400)
    with STATE.pkce_lock:
        pkce = STATE.pkce_sessions.pop(session_id, None)
    if pkce is None:
        raise PixivError("提取会话不存在或已过期，请重新打开 Pixiv 登录页", 400)
    return _extract_key_from_code(code_text, pkce["verifier"])


# --- 内置登录窗口（pywebview，一键抓取授权码） --------------------------

def _cleanup_auto_logins(now=None):
    now = time.time() if now is None else now
    with STATE.auto_login_lock:
        for session_id, record in list(STATE.auto_logins.items()):
            if now - record["created_at"] <= 1200:
                continue
            proc = record.get("proc")
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
            STATE.auto_logins.pop(session_id, None)


def _watch_auto_login(session_id, proc):
    captured = ""
    helper_error = ""
    try:
        if proc.stdout is not None:
            for raw in proc.stdout:
                line = str(raw).strip()
                if line.startswith("CODE:"):
                    captured = line[5:].strip()
                    break
                if line.startswith("ERROR:"):
                    helper_error = line[6:].strip()
    except (OSError, ValueError):
        pass
    finally:
        try:
            proc.wait(timeout=8)
        except (subprocess.TimeoutExpired, OSError):
            try:
                proc.terminate()
            except OSError:
                pass
    with STATE.auto_login_lock:
        record = STATE.auto_logins.get(session_id)
    if record is None:
        return
    if not captured:
        if record.get("state") != "error":
            record["state"] = "error"
            record["error"] = helper_error or "登录窗口已关闭，还没有完成 Pixiv 登录"
        return
    try:
        result = _extract_key_from_code(captured, record["verifier"])
    except PixivError as exc:
        record["state"] = "error"
        record["error"] = exc.message
        return
    except Exception as exc:  # noqa: BLE001
        record["state"] = "error"
        record["error"] = f"提取失败：{exc}"
        return
    record["state"] = "done"
    record["result"] = result


def api_token_extract_auto_start(payload):
    """启动内置 pywebview 登录窗口，登录完成后自动抓取授权码。"""
    if not os.path.isfile(TOKEN_LOGIN_HELPER):
        raise PixivError("内置登录窗口脚本缺失，请用「从本机工具导入」或手动粘贴", 501)
    if importlib.util.find_spec("webview") is None:
        raise PixivError("未安装 pywebview，无法打开内置登录窗口；请用「从本机工具导入」或手动粘贴", 501)
    _cleanup_auto_logins()
    session_id, login_url = _new_pkce_session()
    with STATE.pkce_lock:
        pkce = STATE.pkce_sessions.pop(session_id, None)
    if not pkce:
        raise PixivError("创建登录会话失败，请重试", 500)

    with STATE.auto_login_lock:
        for old_id, old in list(STATE.auto_logins.items()):
            proc = old.get("proc")
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass
            STATE.auto_logins.pop(old_id, None)
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        try:
            proc = subprocess.Popen(
                [sys.executable, "-u", TOKEN_LOGIN_HELPER, login_url],
                cwd=BASE_DIR,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
        except OSError as exc:
            raise PixivError(f"无法启动登录窗口：{exc}", 500) from exc
        STATE.auto_logins[session_id] = {
            "state": "running",
            "error": "",
            "result": None,
            "verifier": pkce["verifier"],
            "created_at": time.time(),
            "proc": proc,
        }
        STATE.auto_login_proc = proc
    threading.Thread(target=_watch_auto_login, args=(session_id, proc),
                     name=f"auto-login-{session_id[:8]}", daemon=True).start()
    safe_print(f"[密钥] 已打开内置 Pixiv 登录窗口（{session_id[:8]}）", flush=True)
    return {
        "ok": True,
        "session_id": session_id,
        "login_url": login_url,
        "expires_in": 600,
        "message": "登录窗口已打开",
    }


def _auto_login_public(session_id):
    with STATE.auto_login_lock:
        record = STATE.auto_logins.get(session_id)
        if record is None:
            raise PixivError("登录会话不存在或已过期，请重新打开登录窗口", 404)
        state = record["state"]
        if state == "running":
            return {"ok": True, "state": "running"}
        if state == "error":
            return {"ok": False, "state": "error",
                    "error": record.get("error") or "登录未完成"}
        result = record.get("result") or {}
        return {
            "ok": True,
            "state": "done",
            "refresh_token": result.get("refresh_token") or "",
            "user": result.get("user") or {},
            "message": result.get("message") or "已提取通行密钥",
        }


def api_token_extract_auto_status(session_id):
    return _auto_login_public(str(session_id or "").strip())


def api_token_extract_auto_cancel(session_id):
    with STATE.auto_login_lock:
        record = STATE.auto_logins.get(str(session_id or "").strip())
        if record is None:
            return {"ok": True}
        proc = record.get("proc")
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except OSError:
                pass
        record["state"] = "error"
        record["error"] = "已取消登录"
    return {"ok": True}


def _refresh_token_from_json(data, depth=0):
    if depth > 2 or not isinstance(data, dict):
        return None
    for key in ("refresh_token", "refreshToken", "refresh-token", "RefreshToken"):
        value = data.get(key)
        if isinstance(value, str) and len(value.strip()) >= 8:
            return value.strip()
    for value in data.values():
        if isinstance(value, dict):
            found = _refresh_token_from_json(value, depth + 1)
            if found:
                return found
    return None


def _token_account_from_json(data):
    if not isinstance(data, dict):
        return ""
    user = data.get("user")
    if isinstance(user, dict):
        for key in ("account", "name"):
            value = str(user.get(key) or "").strip()
            if value:
                return value
    for key in ("account", "user_account", "user_name", "username", "name"):
        value = str(data.get(key) or "").strip()
        if value:
            return value
    return ""


def _token_source_files():
    home = os.path.expanduser("~")
    appdata = os.environ.get("APPDATA") or ""
    localappdata = os.environ.get("LOCALAPPDATA") or ""
    desktop = os.path.join(home, "Desktop")
    exact = [
        os.path.join(BASE_DIR, "pixiv_通行密钥.json"),
        os.path.join(BASE_DIR, "pixiv_auth.json"),
        os.path.join(desktop, "pixiv_通行密钥.json"),
        os.path.join(desktop, "pixiv_auth.json"),
        os.path.join(home, ".pixiv-token", "token.json"),
        os.path.join(appdata, "osu-Ez2Lazer", "pixiv_auth.json") if appdata else "",
        os.path.join(home, ".config", "pixiv-token-getter", "tokens", "default.token.json"),
    ]
    patterns = [
        os.path.join(home, ".config", "gppt", "*.token.json"),
        os.path.join(home, ".pixiv-token", "*.json"),
        os.path.join(home, ".config", "pixiv-token-getter", "tokens", "*.token.json"),
        os.path.join(appdata, "pixiv-token-getter", "tokens", "*.token.json") if appdata else "",
        os.path.join(appdata, "gppt", "*.token.json") if appdata else "",
        os.path.join(localappdata, "pixiv-token-getter", "tokens", "*.token.json") if localappdata else "",
        os.path.join(desktop, "*", "pixiv_通行密钥.json"),
        os.path.join(desktop, "*", "pixiv_auth.json"),
    ]
    paths = []
    seen = set()
    for path in exact:
        if path and path not in seen and os.path.isfile(path):
            seen.add(path)
            paths.append(path)
    for pattern in patterns:
        if not pattern:
            continue
        for path in sorted(glob.glob(pattern)):
            if path not in seen and os.path.isfile(path):
                seen.add(path)
                paths.append(path)
    return paths


def _token_source_kind(path):
    low = path.lower()
    if "gppt" in low:
        return "gppt"
    if "pixiv-token-getter" in low:
        return "pixiv-token-getter"
    if ".pixiv-token" in low:
        return "pixiv-token"
    if "ez2lazer" in low:
        return "Ez2Lazer"
    if os.path.basename(path) == "pixiv_通行密钥.json":
        return "密钥文件"
    return "密钥文件"


def api_token_sources():
    """扫描本机常见工具的 refresh_token 缓存，供一键导入。"""
    items = []
    seen_tokens = set()
    scanned = 0
    for path in _token_source_files():
        scanned += 1
        try:
            if os.path.getsize(path) > 2 * 1024 * 1024:
                continue
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        token = _refresh_token_from_json(data)
        if not token or token in seen_tokens:
            continue
        seen_tokens.add(token)
        try:
            modified = time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
        except OSError:
            modified = ""
        items.append({
            "source": path,
            "name": os.path.basename(path),
            "kind": _token_source_kind(path),
            "account": _token_account_from_json(data),
            "refresh_token": token,
            "masked": f"{token[:4]}…{token[-4:]}" if len(token) > 10 else "…",
            "modified": modified,
        })
        if len(items) >= 12:
            break
    return {"ok": True, "items": items, "scanned": scanned}


def api_lookup(payload):
    """按 ID 批量取作品摘要，用于「按作品找相似」左侧的种子作品预览。"""
    ids = parse_ids(payload.get("ids"))[:10]
    if not ids:
        raise PixivError("请提供作品 ID", 400)
    if not STATE.client.refresh_token and STATE.key_data.get("refresh_token"):
        STATE.client.refresh_token = STATE.key_data["refresh_token"]
    budget = ApiBudget(len(ids) + 2)
    downloaded_ids = scan_downloaded_ids()
    items = []
    errors = []
    for work_id in ids:
        try:
            detail = STATE.client.illust_detail(work_id, budget=budget)
        except PixivError as exc:
            errors.append({"id": work_id, "message": exc.message})
            continue
        items.append(build_item(detail, [], 1.0, downloaded_ids))
    return {"ok": True, "items": items, "errors": errors}


def api_download(payload):
    works = normalize_download_works(payload)
    if not works:
        raise PixivError("请提供要下载的作品（items 或 ids）", 400)
    if len(works) > 500:
        raise PixivError("一次最多下载 500 个作品", 400)
    if not STATE.client.refresh_token and not STATE.key_data.get("refresh_token"):
        raise PixivError("尚未连接 Pixiv，请先填写 refresh_token", 401)

    concurrency = _clamp_int(payload.get("concurrency"), 1, 8, 4)
    pages_limit = max(0, _int(payload.get("pages_limit"), 0))
    skip_existing = _bool(payload.get("skip_existing"), True)

    with STATE.scans_lock:
        active_scan = STATE.active_scan
        if active_scan is not None and active_scan.is_running():
            raise PixivError("AI 元数据扫描进行中，请先停止扫描", 409)

    job_id = uuid.uuid4().hex[:12]
    dlq.load(sys.modules[__name__])
    # 唯一闸门：已在库的、正在别的任务里的，都不再重复下载
    live = dlq.live_ids(sys.modules[__name__])
    have = scan_downloaded_ids() if skip_existing else set()
    queued = sum(1 for w in works if int(w["id"]) in live)
    already = sum(1 for w in works if int(w["id"]) in have and int(w["id"]) not in live)
    works = [w for w in works if int(w["id"]) not in live and int(w["id"]) not in have]
    if not works:
        return {"ok": True, "job_id": None, "new": 0, "already": already, "queued": queued}
    dlq.make(sys.modules[__name__], job_id, works,
             {"concurrency": concurrency, "pages_limit": pages_limit, "skip_existing": skip_existing})
    dlq.pump(sys.modules[__name__])
    prune_jobs()
    safe_print(f"[任务] 创建下载任务 {job_id}，作品 {len(works)} 个，并发 {concurrency}", flush=True)
    return {"ok": True, "job_id": job_id, "new": len(works), "already": already, "queued": queued}


def api_job_active():
    """正在运行的下载任务。刷新页面后靠它把进度条/日志/取消按钮接回来。"""
    job = STATE.active_job
    if job is None or not job.is_running():
        return {"ok": True, "job_id": None, "job": None}
    return {"ok": True, "job_id": job.id, "job": job.snapshot()}


def api_stop_all():
    """一键停掉所有在跑的任务：AI 扫描 + 所有下载任务。

    这是给"界面卡住、看不到任务也停不掉"准备的兜底：
    不看前端状态，直接把服务端还活着的任务全部取消。
    """
    dlq.stop_all(sys.modules[__name__])
    stopped = []
    with STATE.scans_lock:
        scan = STATE.active_scan
    if scan is not None and scan.is_running():
        try:
            scan.stop()
            stopped.append("scan")
        except Exception:  # noqa: BLE001
            pass
    with STATE.jobs_lock:
        jobs = list(STATE.jobs.values())
        active = STATE.active_job
    if active is not None and active not in jobs:
        jobs.append(active)
    for job in jobs:
        if job is not None and job.is_running():
            job.cancel_event.set()
            try:
                job._log("warn", "收到「全部停止」，正在停止…")
            except Exception:  # noqa: BLE001
                pass
            stopped.append(f"job:{job.id}")
    safe_print(f"[任务] 全部停止：{', '.join(stopped) or '没有在跑的任务'}", flush=True)
    return {"ok": True, "stopped": stopped, "count": len(stopped)}


def api_job_snapshot(job_id):
    with STATE.jobs_lock:
        job = STATE.jobs.get(job_id)
    if job is None:
        raise PixivError("任务不存在", 404)
    return {"ok": True, "job": job.snapshot()}


def api_job_cancel(job_id):
    with STATE.jobs_lock:
        job = STATE.jobs.get(job_id)
    if job is None:
        raise PixivError("任务不存在", 404)
    if not job.is_running():
        raise PixivError("任务已结束，无法取消", 400)
    job.cancel_event.set()
    job._log("warn", "收到取消请求，正在停止…")
    return {"ok": True}


def api_open_output(payload):
    if not hasattr(os, "startfile"):
        raise PixivError("当前平台不支持自动打开文件夹（仅 Windows）", 400)
    kind = str(payload.get("kind") or "output").strip().lower()
    source_dir = STATE.output_dir if kind != "input" else INPUT_DIR
    subdir = str(payload.get("subdir") or "").strip()
    target = os.path.abspath(os.path.join(source_dir, subdir)) if subdir else os.path.abspath(source_dir)
    root = os.path.abspath(source_dir)
    if not (target == root or target.lower().startswith(root.lower() + os.sep)):
        raise PixivError("非法的子目录", 400)
    if not os.path.isdir(target):
        try:
            os.makedirs(target, exist_ok=True)
        except OSError as exc:
            raise PixivError(f"目录不存在：{exc}", 404) from exc
    try:
        os.startfile(target)  # type: ignore[attr-defined]
    except OSError as exc:
        raise PixivError(f"打开目录失败：{exc}", 500) from exc
    return {"ok": True, "dir": target, "kind": kind}


def api_output_stats():
    """输出目录统计。以前把 output 的第一层目录数当作品数 —— 那里现在只有
    "AI元数据扫描" 一个目录，接口会稳定返回 works=1，而实际有几百个作品。"""
    index = _library_index()
    if index is not None:
        try:
            stats = index.summary()
            if stats.get("works"):
                return {
                    "ok": True,
                    "dir": STATE.output_dir,
                    "works": stats["works"],
                    "bytes": stats["bytes"],
                    "dupes": stats["dupes"],
                }
        except Exception:  # noqa: BLE001 - 索引坏了退回扫盘
            pass
    works = 0
    total_bytes = 0
    root = os.path.abspath(STATE.output_dir)
    if os.path.isdir(root):
        try:
            for _work_id, path, _depth in library_index.iter_work_dirs(root):
                works += 1
                for current, _dirs, files in os.walk(path):
                    for name in files:
                        try:
                            total_bytes += os.path.getsize(os.path.join(current, name))
                        except OSError:
                            pass
        except OSError as exc:
            raise PixivError(f"读取输出目录失败：{exc}", 500) from exc
    return {"ok": True, "dir": STATE.output_dir, "works": works, "bytes": total_bytes}


# ---------------------------------------------------------------------------
# 下载库：扫描 output 下的作品目录，提供筛选 / 分类 / 查看
# ---------------------------------------------------------------------------

LIBRARY_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".avif"}
_library_lock = threading.RLock()
_library_cache = {"at": 0.0, "items": [], "facets": {}}
_library_thumb_lock = threading.RLock()
_library_thumbs = OrderedDict()
_library_thumb_bytes = 0
LIBRARY_THUMB_MAX_ITEMS = 120
LIBRARY_THUMB_MAX_BYTES = 60 * 1024 * 1024
# 没有 Pillow 时"缩略图"只能是原图，超过这个大小就拒绝，避免整库原图出站
LIBRARY_THUMB_FALLBACK_MAX = 4 * 1024 * 1024
# 单张原图的读取上限（一次 read() 全进内存）
LIBRARY_FILE_MAX = 64 * 1024 * 1024


def _library_tags(value):
    names = []
    if isinstance(value, list):
        for tag in value:
            if isinstance(tag, dict):
                name = str(tag.get("name") or "").strip()
            else:
                name = str(tag or "").strip()
            if name and name not in names:
                names.append(name)
    return names


def _library_exposure(record):
    exposure = record.get("exposure") if isinstance(record, dict) else None
    if not isinstance(exposure, dict):
        return {}
    return {
        "level": exposure.get("level") or "",
        "summary": exposure.get("summary") or "",
        "field_count": _int(exposure.get("field_count"), 0),
    }


def _library_source(rel_parts):
    if not rel_parts or rel_parts[0] != "AI元数据扫描":
        return "download", "", ""
    session = rel_parts[1] if len(rel_parts) > 1 else ""
    if len(rel_parts) > 2 and rel_parts[2] == "命中作品":
        return "hit", session, ""
    if len(rel_parts) > 2 and str(rel_parts[2]).startswith("batch_"):
        return "scan", session, rel_parts[2]
    return "scan", session, ""


def _library_images(work_dir, work_id, files):
    images = []
    for name in files:
        ext = os.path.splitext(name)[1].lower()
        if ext not in LIBRARY_IMAGE_EXTS:
            continue
        if name.startswith("."):
            continue
        images.append(name)

    def page_key(name):
        m = re.search(r"_p(\d+)", name, re.I)
        return (int(m.group(1)) if m else 9999, name.lower())

    images.sort(key=page_key)
    # <img> 带不了 header，所以把 api_token 放查询参数里。
    # 令牌只下发到已鉴权的 /api/library 响应，其它网页拿不到，也就拼不出这个 URL。
    key = urllib.parse.quote(STATE.api_token, safe="")
    result = []
    for index, name in enumerate(images):
        rel = os.path.relpath(os.path.join(work_dir, name), STATE.output_dir).replace("\\", "/")
        quoted = urllib.parse.quote(rel, safe="")
        result.append({
            "page": index,
            "name": name,
            "url": f"/api/library/file?path={quoted}&k={key}",
            "thumb": f"/api/library/file?path={quoted}&thumb=1&k={key}",
        })
    return result


# 解析过的 info.json / metadata_scan.json 缓存：(路径, mtime, 大小) -> dict
_library_json_cache = {}
_library_json_cache_lock = threading.RLock()
LIBRARY_JSON_CACHE_MAX = 4096


def _library_json(path):
    """按 mtime+大小缓存 JSON 解析结果，避免每次筛选都把 2 MB 记录重读一遍。"""
    try:
        stat = os.stat(path)
    except OSError:
        return {}
    key = (path, stat.st_mtime, stat.st_size)
    with _library_json_cache_lock:
        cached = _library_json_cache.get(key)
    if cached is not None:
        return cached
    data = {}
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    with _library_json_cache_lock:
        if len(_library_json_cache) > LIBRARY_JSON_CACHE_MAX:
            _library_json_cache.clear()
        _library_json_cache[key] = data
    return data


def _library_works():
    """作品清单：优先用索引（一次扫盘 + SQLite），索引不可用才退回 os.walk。"""
    root = os.path.abspath(STATE.output_dir)
    index = _library_index()
    if index is not None:
        try:
            works = index.all_works()
        except Exception:  # noqa: BLE001
            works = []
        if works:
            return root, works
    works = []
    if os.path.isdir(root):
        for work_id, path, _depth in library_index.iter_work_dirs(root):
            rel = os.path.relpath(path, root).replace("\\", "/")
            works.append({"work_id": work_id, "dir_rel": rel, "has_info": 1, "has_scan": 1})
    return root, works


def _library_scan(force=False):
    with _library_lock:
        if not force and _library_cache["items"] and time.time() - _library_cache["at"] < 8:
            return _library_cache["items"], _library_cache["facets"]

    items = []
    facets = {
        "sources": {}, "types": {}, "sessions": {}, "tags": {}, "authors": {},
        "r18": {"yes": 0, "no": 0}, "hit": {"yes": 0, "no": 0},
    }
    root, works = _library_works()

    for work in works:
        work_id = _int(work.get("work_id") or work.get("id"), 0)
        rel_dir = str(work.get("dir_rel") or "")
        if work_id <= 0 or not rel_dir:
            continue
        current = os.path.join(root, rel_dir.replace("/", os.sep))
        try:
            files = [entry.name for entry in os.scandir(current) if entry.is_file()]
        except OSError:
            continue

        info = _library_json(os.path.join(current, "info.json")) if work.get("has_info", 1) else {}
        meta = _library_json(os.path.join(current, "metadata_scan.json")) if work.get("has_scan", 1) else {}
        rel_parts = rel_dir.split("/")
        source, session, batch = _library_source(rel_parts)
        # 迁移到 output/作品/ 之后路径里没有会话信息了，改读 info.json 里记的来源
        origin = info.get("origin") if isinstance(info.get("origin"), dict) else {}
        if origin:
            source = str(origin.get("source") or source)
            session = str(origin.get("session") or session)
            batch = str(origin.get("batch") or batch)
        is_hit = source == "hit" or bool(meta.get("has_metadata"))
        if is_hit:
            source = "hit"
        exposure = _library_exposure(meta)
        tags = _library_tags(info.get("tags")) or _library_tags(meta.get("tags"))
        author = info.get("author") if isinstance(info.get("author"), dict) else {}
        if not author:
            author = meta.get("author") if isinstance(meta.get("author"), dict) else {}
        images = _library_images(current, work_id, files)
        if not images:
            continue
        downloaded_at = str(info.get("downloaded_at") or meta.get("checked_at") or "")
        if not downloaded_at:
            try:
                downloaded_at = time.strftime(
                    "%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(current))
                )
            except OSError:
                downloaded_at = ""
        # 索引里已经算好体积就别再 stat 每一张图；没有索引才逐个统计
        total_bytes = _int(work.get("size_bytes"), 0)
        if not total_bytes:
            for image in images:
                try:
                    total_bytes += os.path.getsize(os.path.join(current, image["name"]))
                except OSError:
                    pass
        declared = _int(info.get("page_count"), 0)
        item = {
            "id": work_id,
            "title": str(info.get("title") or meta.get("title") or f"作品 {work_id}"),
            "type": str(info.get("type") or meta.get("type") or "illust"),
            "page_count": max(1, len(images)),
            "declared_page_count": declared,
            # 没 info.json 或页数不够：目录是半成品，界面上要能区分
            "incomplete": (not info) or (declared > len(images)),
            "x_restrict": _int(info.get("x_restrict"), 0),
            "bookmarks": _int(info.get("total_bookmarks"), 0),
            "tags": tags,
            "author": {
                "id": _int(author.get("id"), 0),
                "name": str(author.get("name") or ""),
                "account": str(author.get("account") or ""),
            },
            "create_date": str(info.get("create_date") or ""),
            "downloaded_at": downloaded_at,
            "source": source,
            "session": session,
            "batch": batch,
            "hit": is_hit,
            "exposure": exposure,
            "field_count": _int(exposure.get("field_count"), 0),
            "dir": rel_dir,
            "images": images,
            "cover": images[0]["thumb"],
            "bytes": total_bytes,
        }
        items.append(item)
        facets["sources"][source] = facets["sources"].get(source, 0) + 1
        facets["types"][item["type"]] = facets["types"].get(item["type"], 0) + 1
        if session:
            facets["sessions"][session] = facets["sessions"].get(session, 0) + 1
        facets["r18"]["yes" if item["x_restrict"] > 0 else "no"] += 1
        facets["hit"]["yes" if is_hit else "no"] += 1
        for tag in tags:
            facets["tags"][tag] = facets["tags"].get(tag, 0) + 1
        author_name = item["author"]["name"] or "未知作者"
        facets["authors"][author_name] = facets["authors"].get(author_name, 0) + 1

    items.sort(key=lambda item: (item.get("downloaded_at") or "", item["id"]), reverse=True)
    for key in ("tags", "authors"):
        ordered = sorted(facets[key].items(), key=lambda pair: (-pair[1], pair[0]))
        facets[key] = [{"name": name, "count": count} for name, count in ordered[:60]]
    with _library_lock:
        # 用"扫描结束时间"当缓存时间：以前用开始时间，扫描超过 8 秒的话
        # 缓存一写好就算过期，之后每次筛选都要重扫全库
        _library_cache["at"] = time.time()
        _library_cache["items"] = items
        _library_cache["facets"] = facets
    return items, facets


def api_library(query):
    items, facets = _library_scan(force=_bool((query.get("refresh") or ["0"])[0], False))
    q = str((query.get("q") or [""])[0] or "").strip().lower()
    source = str((query.get("source") or [""])[0] or "").strip().lower()
    work_type = str((query.get("type") or [""])[0] or "").strip().lower()
    r18 = str((query.get("r18") or [""])[0] or "").strip().lower()
    hit = str((query.get("hit") or [""])[0] or "").strip().lower()
    tag = str((query.get("tag") or [""])[0] or "").strip().lower()
    tags = [str(t).strip().lower() for t in (query.get("tag") or []) if str(t).strip()]
    author = str((query.get("author") or [""])[0] or "").strip().lower()
    session = str((query.get("session") or [""])[0] or "").strip()
    sort = str((query.get("sort") or ["newest"])[0] or "newest").strip().lower()
    offset = _clamp_int((query.get("offset") or ["0"])[0], 0, 100000, 0)
    limit = _clamp_int((query.get("limit") or ["60"])[0], 1, 200, 60)

    filtered = []
    for item in items:
        if q:
            blob = " ".join([
                item["title"], str(item["id"]), " ".join(item["tags"]),
                item["author"]["name"], item["author"]["account"],
            ]).lower()
            if q not in blob:
                continue
        if source and source != "all" and item["source"] != source:
            continue
        if work_type and work_type != "all" and item["type"] != work_type:
            continue
        if r18 == "yes" and item["x_restrict"] <= 0:
            continue
        if r18 == "no" and item["x_restrict"] > 0:
            continue
        if hit == "yes" and not item["hit"]:
            continue
        if hit == "no" and item["hit"]:
            continue
        if tag and not any(tag == t.lower() for t in item["tags"]):
            continue
        if tags and not all(any(tag == t.lower() for t in item["tags"]) for tag in tags):
            continue
        if author and author not in item["author"]["name"].lower():
            continue
        if session and item["session"] != session:
            continue
        filtered.append(item)

    if sort == "oldest":
        filtered.sort(key=lambda item: (item.get("downloaded_at") or "", item["id"]))
    elif sort == "title":
        filtered.sort(key=lambda item: (item["title"].lower(), item["id"]))
    elif sort == "pages":
        filtered.sort(key=lambda item: (-item["page_count"], item["id"]))
    elif sort == "bookmarks":
        filtered.sort(key=lambda item: (-item["bookmarks"], item["id"]))
    elif sort == "size":
        filtered.sort(key=lambda item: (-item["bytes"], item["id"]))
    else:
        filtered.sort(key=lambda item: (item.get("downloaded_at") or "", item["id"]), reverse=True)

    total = len(filtered)
    page = filtered[offset:offset + limit]
    return {
        "ok": True,
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": page,
        "facets": facets,
        "output_dir": STATE.output_dir,
        "scanned_at": int(time.time()),
    }


def _resolve_library_path(rel_path):
    rel_path = str(rel_path or "").replace("\\", "/").strip()
    if not rel_path or rel_path.startswith("/") or ".." in rel_path.split("/"):
        raise PixivError("非法的文件路径", 400)
    # realpath 而不是 abspath：abspath 只做字符串规范化，不跟随符号链接/junction，
    # output 下任何一个指向根外的链接都能让前缀检查失效
    root = os.path.realpath(STATE.output_dir)
    target = os.path.realpath(os.path.join(root, rel_path))
    if not (target == root or target.lower().startswith(root.lower() + os.sep)):
        raise PixivError("非法的文件路径", 400)
    if not os.path.isfile(target):
        raise PixivError("文件不存在", 404)
    if os.path.splitext(target)[1].lower() not in LIBRARY_IMAGE_EXTS:
        raise PixivError("只允许读取图片文件", 400)
    return target


def _thumb_fallback(target):
    """没有 Pillow（或图片解不开）时的退路：原图当缩略图返回，但要设上限。

    图库一屏几十张，没上限的话一次浏览就是几十次整文件读取 + 几十 MB 出站，
    还会把缩略图缓存预算瞬间挤爆，下一次请求又得重新读盘。
    """
    size = os.path.getsize(target)
    if size > LIBRARY_THUMB_FALLBACK_MAX:
        raise PixivError(
            f"图片 {format_bytes(size)} 过大且未安装 Pillow，无法生成缩略图"
            "（pip install pillow 后重试）",
            413,
        )
    with open(target, "rb") as handle:
        return handle.read(), MIME_TYPES.get(os.path.splitext(target)[1].lower(), "image/jpeg")


def _library_thumb(target):
    key = (target, os.path.getmtime(target), os.path.getsize(target))
    with _library_thumb_lock:
        if key in _library_thumbs:
            data, content_type = _library_thumbs.pop(key)
            _library_thumbs[key] = (data, content_type)
            return data, content_type
    try:
        from PIL import Image  # noqa: PLC0415 - 可选依赖
    except Exception:  # noqa: BLE001
        return _thumb_fallback(target)
    try:
        with Image.open(target) as image:
            image.seek(0)
            if image.mode in ("RGBA", "LA", "P"):
                image = image.convert("RGBA")
                background = Image.new("RGB", image.size, (246, 242, 233))
                background.paste(image, mask=image.split()[-1])
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail((520, 520), Image.Resampling.LANCZOS)
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=84, optimize=True)
            data = output.getvalue()
    except Exception:  # noqa: BLE001
        return _thumb_fallback(target)
    content_type = "image/jpeg"
    with _library_thumb_lock:
        global _library_thumb_bytes
        _library_thumbs[key] = (data, content_type)
        _library_thumb_bytes += len(data)
        while _library_thumbs and (
            len(_library_thumbs) > LIBRARY_THUMB_MAX_ITEMS
            or _library_thumb_bytes > LIBRARY_THUMB_MAX_BYTES
        ):
            _old_key, (old_data, _old_type) = _library_thumbs.popitem(last=False)
            _library_thumb_bytes -= len(old_data)
    return data, content_type


def api_library_file(rel_path, thumb=False):
    target = _resolve_library_path(rel_path)
    if thumb:
        data, content_type = _library_thumb(target)
        return data, content_type
    size = os.path.getsize(target)
    if size > LIBRARY_FILE_MAX:
        raise PixivError(f"图片 {format_bytes(size)} 超过单文件读取上限", 413)
    ext = os.path.splitext(target)[1].lower()
    content_type = MIME_TYPES.get(ext) or mimetypes.guess_type(target)[0] or "application/octet-stream"
    with open(target, "rb") as handle:
        return handle.read(), content_type


def _resolve_library_work_dir(rel_path):
    rel_path = str(rel_path or "").replace("\\", "/").strip("/")
    if not rel_path or ".." in rel_path.split("/"):
        raise PixivError("非法的作品目录", 400)
    root = os.path.realpath(STATE.output_dir)
    target = os.path.realpath(os.path.join(root, rel_path))
    if not target.lower().startswith(root.lower() + os.sep):
        raise PixivError("非法的作品目录", 400)
    if not os.path.isdir(target):
        raise PixivError("作品目录不存在", 404)
    if not os.path.isfile(os.path.join(target, "info.json")):
        raise PixivError("不是可管理的作品目录", 400)
    return target


def api_library_detail(rel_path):
    target = _resolve_library_work_dir(rel_path)
    info = {}
    try:
        with open(os.path.join(target, "info.json"), encoding="utf-8") as handle:
            info = json.load(handle)
    except (OSError, ValueError):
        info = {}
    metadata = None
    meta_path = os.path.join(target, "metadata_scan.json")
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as handle:
                metadata = json.load(handle)
        except (OSError, ValueError):
            metadata = None
    files = []
    try:
        for name in os.listdir(target):
            if os.path.splitext(name)[1].lower() in LIBRARY_IMAGE_EXTS:
                files.append(name)
    except OSError:
        pass
    return {
        "ok": True,
        "dir": os.path.relpath(target, STATE.output_dir).replace("\\", "/"),
        "info": info if isinstance(info, dict) else {},
        "metadata": metadata if isinstance(metadata, dict) else None,
        "files": files,
    }


def api_library_delete(payload):
    dirs = payload.get("dirs") if isinstance(payload, dict) else None
    if not isinstance(dirs, list) or not dirs:
        raise PixivError("请选择要删除的作品", 400)
    if len(dirs) > 100:
        raise PixivError("一次最多删除 100 个作品", 400)
    root = os.path.abspath(STATE.output_dir)
    deleted = []
    errors = []
    deleted_ids = []
    for rel_path in dirs:
        try:
            target = _resolve_library_work_dir(rel_path)
            # 只允许删真正的作品目录：目录名必须是 {id} 或 {id}_{标题}，
            # 且里面有页文件或 info.json。不再用"是不是 output 的直接子目录"来猜。
            work_id = library_index.is_work_dir(target)
            if target == root or work_id is None:
                raise PixivError("拒绝删除非作品目录", 400)
            shutil.rmtree(target)
            deleted.append(os.path.relpath(target, root).replace("\\", "/"))
            _forget_work_dir(work_id)
            deleted_ids.append(work_id)
            # 清理变空的 batch 目录
            parent = os.path.dirname(target)
            while parent != root and os.path.basename(parent).startswith("batch_"):
                try:
                    if not os.listdir(parent):
                        os.rmdir(parent)
                        parent = os.path.dirname(parent)
                    else:
                        break
                except OSError:
                    break
        except Exception as exc:  # noqa: BLE001
            errors.append({"dir": str(rel_path), "error": str(exc)})
    with _library_lock:
        _library_cache["at"] = 0
        _library_cache["items"] = []
        _library_cache["facets"] = {}
    pruned = _prune_scan_reports(deleted_ids)
    if pruned:
        safe_print(f"[库] 已从 {pruned} 份扫描报告里移除被删作品", flush=True)
    return {"ok": True, "deleted": deleted, "errors": errors, "pruned_reports": pruned}



class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def map_pixiv_status(exc):
    status = _int(getattr(exc, "status", 0), 0)
    if status in (401, 403):
        return 401
    if status in (400, 404, 409, 429):
        return status
    return 502


class Handler(BaseHTTPRequestHandler):
    server_version = f"PixivCollector/{APP_VERSION}"
    protocol_version = "HTTP/1.1"
    # 没有这个超时，只发半行请求的连接会永久占住一个工作线程
    timeout = 30

    # -- 基础响应 ----------------------------------------------------------

    def log_message(self, fmt, *args):  # noqa: A003 - 覆写基类方法
        # 静音默认访问日志（前端轮询很频繁），仅保留任务自身的日志
        pass

    def _common_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")

    def _request_token(self):
        """从请求里取 API Token：优先 header，图片请求退回 ?k= 查询参数。

        `<img>` 发不了自定义 header，所以图库文件接口必须允许查询参数；
        但完全免鉴权时，任何网页都能用 `<img src="http://127.0.0.1:.../api/library/file?path=...">`
        猜文件是否存在、也能让本机任意进程直接把整库图片拉走。
        """
        token = self.headers.get("X-API-Token") or ""
        if token:
            return token
        try:
            query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path or "").query)
        except ValueError:
            return ""
        return (query.get("k") or [""])[0]

    def _guard_api(self, path):
        """校验 Host / Origin / 一次性 API Token，避免其它网页调用本地接口。"""
        port = self.server.server_port
        allowed_hosts = {
            f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}",
        }
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in allowed_hosts:
            raise ApiError(403, "非法的 Host，只允许本机访问")
        origin = (self.headers.get("Origin") or "").strip().lower()
        allowed_origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        if origin and origin not in allowed_origins:
            raise ApiError(403, "非法的来源")
        # /api/config 是引导接口（只回 api_token / 布尔值，不含任何凭据），
        # /api/thumb 代理的是公开图床图片，这两个可以免 token
        if path in ("/api/config", "/api/thumb"):
            return
        token = self._request_token()
        if not secrets.compare_digest(token, STATE.api_token):
            raise ApiError(403, "API Token 无效，请刷新页面")

    def _send_json(self, payload, status=200):
        try:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        except (TypeError, ValueError, UnicodeEncodeError):
            body = b'{"ok":false,"error":"\\u54cd\\u5e94\\u5e8f\\u5217\\u5316\\u5931\\u8d25"}'
            status = 500
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._common_headers()
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _send_bytes(self, body, content_type, status=200, cache="no-cache"):
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self._common_headers()
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _read_raw(self, limit):
        """读原始请求体（本地图片上传用），超限或长度为 0 时报错。"""
        raw_length = (self.headers.get("Content-Length") or "").strip()
        try:
            length = int(raw_length)
        except ValueError:
            self.close_connection = True
            raise ApiError(400, "Content-Length 非法") from None
        if length <= 0:
            raise ApiError(400, "没有收到内容")
        if length > limit:
            self.close_connection = True
            raise ApiError(413, "内容过大")
        data = self.rfile.read(length)
        if len(data) < length:
            self.close_connection = True
            raise ApiError(400, "内容不完整")
        return data

    def _read_json(self):
        raw_length = (self.headers.get("Content-Length") or "").strip()
        if not raw_length:
            return {}
        try:
            length = int(raw_length)
        except ValueError:
            # 长度说不清就别猜，直接断连接
            self.close_connection = True
            raise ApiError(400, "Content-Length 非法") from None
        if length <= 0:
            return {}
        if length > MAX_REQUEST_BODY:
            # 一个字节都没读就报错，请求体会留在 socket 里被当成下一条请求解析。
            # 直接放弃这条连接，比让 keep-alive 协议错位干净。
            self.close_connection = True
            raise ApiError(413, "请求体过大")
        raw = self.rfile.read(length)
        if len(raw) < length:
            self.close_connection = True
            raise ApiError(400, "请求体不完整")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ApiError(400, f"请求体不是合法 JSON：{exc}") from exc
        if not isinstance(data, dict):
            raise ApiError(400, "请求体必须是 JSON 对象")
        return data

    # -- 分发 --------------------------------------------------------------

    def do_OPTIONS(self):  # noqa: N802 - BaseHTTPRequestHandler 命名约定
        self.send_response(204)
        self._common_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        try:
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            query = urllib.parse.parse_qs(parsed.query)
            if path == "/mcp":
                self.send_response(405)
                self._common_headers()
                self.send_header("Allow", "POST, DELETE")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if path.startswith("/api/"):
                self._guard_api(path)
                self._handle_api_get(path, query)
            else:
                self._serve_static(path)
        except ApiError as exc:
            self._send_json({"ok": False, "error": exc.message}, exc.status)
        except PixivError as exc:
            self._send_json({"ok": False, "error": exc.message}, map_pixiv_status(exc))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._send_json({"ok": False, "error": f"服务器内部错误：{exc}"}, 500)

    def do_POST(self):  # noqa: N802
        try:
            parsed = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parsed.path)
            query = urllib.parse.parse_qs(parsed.query)
            if path == "/mcp":
                self._handle_mcp_post(query)
                return
            if not path.startswith("/api/"):
                raise ApiError(404, "接口不存在")
            self._guard_api(path)
            self._handle_api_post(path)
        except ApiError as exc:
            self._send_json({"ok": False, "error": exc.message}, exc.status)
        except PixivError as exc:
            self._send_json({"ok": False, "error": exc.message}, map_pixiv_status(exc))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._send_json({"ok": False, "error": f"服务器内部错误：{exc}"}, 500)

    def do_DELETE(self):  # noqa: N802
        try:
            path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
            if path == "/mcp":
                self.send_response(204)
                self._common_headers()
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._send_json({"ok": False, "error": "接口不存在"}, 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _handle_mcp_post(self, query):
        """MCP Streamable HTTP 入口：自己校验 MCP Token，不复用网页 api_token。"""
        try:
            message = self._read_json()
        except ApiError as exc:
            self._send_json({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": exc.message}}, 400)
            return
        try:
            status, payload = mcp_http.handle_message(
                sys.modules[__name__], message, self.headers, query, self.server.server_port
            )
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            status, payload = 500, {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None,
                                    "error": {"code": -32603, "message": f"服务器内部错误：{exc}"}}
        if payload is None:
            self._send_bytes(b"", "application/json; charset=utf-8", status)
        else:
            self._send_json(payload, status)

    # -- API ---------------------------------------------------------------

    def _handle_api_get(self, path, query):
        if path == "/api/config":
            self._send_json(api_config())
            return
        if path == "/api/mcp/info":
            self._send_json(api_mcp_info(self.server.server_port))
            return
        if path == "/api/thumb":
            url = (query.get("u") or [""])[0].strip()
            if not url:
                raise ApiError(400, "缺少 u 参数")
            try:
                content_type, body = fetch_thumb(url)
            except PixivError as exc:
                raise ApiError(404 if exc.status in (404, 502, 500) else 400, exc.message) from exc
            self._send_bytes(body, content_type, cache="public, max-age=86400")
            return
        if path == "/api/output":
            self._send_json(api_output_stats())
            return
        if path == "/api/trending-tags":
            force = _bool((query.get("refresh") or ["0"])[0], False)
            self._send_json(api_trending_tags(force=force))
            return
        if path == "/api/capabilities":
            self._send_json(api_capabilities())
            return
        if path == "/api/input/scan":
            force = _bool((query.get("force") or ["0"])[0], False)
            deep = _bool((query.get("deep") or ["0"])[0], False)
            limit_raw = (query.get("limit") or [""])[0]
            limit = _int(limit_raw, INPUT_SCAN_MAX_FILES) if limit_raw else INPUT_SCAN_MAX_FILES
            self._send_json(api_input_scan(force=force, deep=deep, limit=limit))
            return
        if path == "/api/input/detail":
            self._send_json(api_input_detail((query.get("p") or [""])[0]))
            return
        if path == "/api/input/thumb":
            body, ctype = api_input_thumb((query.get("p") or [""])[0])
            self._send_bytes(body, ctype, cache="private, max-age=120")
            return
        if path == "/api/ui/background":
            target = find_ui_background()
            if not target:
                self._send_json({"ok": False, "error": "还没有设置背景图"}, 404)
                return
            ext = os.path.splitext(target)[1].lower()
            with open(target, "rb") as handle:
                body = handle.read()
            self._send_bytes(body, BACKGROUND_EXT_TYPES.get(ext, "application/octet-stream"), cache="no-store")
            return
        if path == "/api/ui/presets":
            self._send_json(api_ui_presets_list())
            return
        if path == "/api/input/file":
            body, ctype = api_input_file((query.get("p") or [""])[0])
            self._send_bytes(body, ctype, cache="private, max-age=600")
            return
        match_deps = re.fullmatch(r"/api/deps/status/([A-Za-z0-9_-]+)", path)
        if match_deps:
            self._send_json(api_deps_status(match_deps.group(1)))
            return
        match_raw = re.fullmatch(r"/api/illust/(\d+)/raw", path)
        if match_raw:
            self._send_json(api_illust_raw(match_raw.group(1)))
            return
        match_illust = re.fullmatch(r"/api/illust/(\d+)", path)
        if match_illust:
            self._send_json(api_illust_peek(match_illust.group(1)))
            return
        if path == "/api/library":
            self._send_json(api_library(query))
            return
        if path == "/api/library/detail":
            self._send_json(api_library_detail((query.get("dir") or [""])[0]))
            return
        if path == "/api/library/file":
            rel_path = (query.get("path") or [""])[0]
            thumb = _bool((query.get("thumb") or ["0"])[0], False)
            try:
                body, content_type = api_library_file(rel_path, thumb=thumb)
            except PixivError as exc:
                raise ApiError(404 if exc.status in (404, 502, 500) else 400, exc.message) from exc
            # 私有内容，别让浏览器把整库图片存进共享缓存
            self._send_bytes(body, content_type, cache="private, max-age=3600")
            return
        if path == "/api/settings":
            self._send_json(api_get_settings())
            return
        if path == "/api/token/extract/auto/status":
            self._send_json(api_token_extract_auto_status((query.get("session_id") or [""])[0]))
            return
        if path == "/api/token/sources":
            self._send_json(api_token_sources())
            return
        if path == "/api/scan/active":
            self._send_json(api_scan_active())
            return
        if path == "/api/jobs/active":
            self._send_json(api_job_active())
            return
        if path == "/api/scan/history":
            self._send_json(api_scan_history())
            return
        m = re.fullmatch(r"/api/scan/history/([A-Za-z0-9_-]+)/hits", path)
        if m:
            self._send_json(api_scan_history_hits(
                m.group(1),
                (query.get("q") or [""])[0],
                _clamp_int((query.get("offset") or ["0"])[0], 0, 100000, 0),
                _clamp_int((query.get("limit") or ["20"])[0], 1, 100, 20),
                (query.get("level") or [""])[0],
            ))
            return
        m = re.fullmatch(r"/api/scan/history/([A-Za-z0-9_-]+)/hit/(\d+)", path)
        if m:
            self._send_json(api_scan_history_hit(m.group(1), int(m.group(2))))
            return
        m = re.fullmatch(r"/api/scan/history/([A-Za-z0-9_-]+)/export", path)
        if m:
            self._send_json(api_scan_history_export(m.group(1), (query.get("format") or ["csv"])[0]))
            return
        m = re.fullmatch(r"/api/scan/([A-Za-z0-9_-]+)/hit/(\d+)", path)
        if m:
            self._send_json(api_scan_hit(m.group(1), int(m.group(2))))
            return
        m = re.fullmatch(r"/api/scan/([A-Za-z0-9_-]+)", path)
        if m:
            self._send_json(api_scan_snapshot(m.group(1)))
            return
        m = re.fullmatch(r"/api/jobs/([A-Za-z0-9_-]+)", path)
        if m:
            self._send_json(api_job_snapshot(m.group(1)))
            return
        raise ApiError(404, f"接口不存在：GET {path}")

    def _handle_api_post(self, path):
        if path == "/api/connect":
            self._send_json(api_connect(self._read_json()))
            return
        if path == "/api/token/extract/start":
            self._send_json(api_token_extract_start(self._read_json()))
            return
        if path == "/api/token/extract/finish":
            self._send_json(api_token_extract_finish(self._read_json()))
            return
        if path == "/api/token/extract/auto/start":
            self._send_json(api_token_extract_auto_start(self._read_json()))
            return
        if path == "/api/token/extract/auto/cancel":
            self._send_json(api_token_extract_auto_cancel((self._read_json().get("session_id") or "")))
            return
        if path == "/api/preview":
            self._send_json(do_preview(self._read_json()))
            return
        if path == "/api/browse/scan":
            self._send_json(api_browse_scan(self._read_json()))
            return
        if path == "/api/bookmark":
            self._send_json(api_bookmark(self._read_json()))
            return
        if path == "/api/memo":
            self._send_json({"ok": True, "memo": dlq.recall(sys.modules[__name__], self._read_json().get("ids") or [])})
            return
        if path == "/api/export":
            self._send_json(dlq.export(sys.modules[__name__], self._read_json().get("ids") or []))
            return
        if path == "/api/memo/local":
            self._send_json(dlq.local_scan(sys.modules[__name__], self._read_json().get("action")))
            return
        if path == "/api/pbm":
            self._send_json(api_pbm(self._read_json()))
            return
        if path == "/api/dl":
            self._send_json(dlq.api(sys.modules[__name__], self._read_json()))
            return
        if path == "/api/store":
            self._send_json(dlq.store(sys.modules[__name__], self._read_json()))
            return
        if path == "/api/user/profile":
            self._send_json(api_user_profile(self._read_json()))
            return
        if path == "/api/user/follow":
            self._send_json(api_user_follow(self._read_json()))
            return
        if path == "/api/ui/background":
            raw = self._read_raw(BACKGROUND_MAX_BYTES)
            raw_name = urllib.parse.unquote(self.headers.get("X-File-Name") or "background")
            self._send_json(api_ui_background_set(raw, raw_name))
            return
        if path == "/api/ui/background/clear":
            self._send_json(api_ui_background_clear())
            return
        if path == "/api/ui/presets/save":
            self._send_json(api_ui_presets_save(self._read_json()))
            return
        if path == "/api/ui/presets/apply":
            self._send_json(api_ui_presets_apply(self._read_json()))
            return
        if path == "/api/ui/presets/delete":
            self._send_json(api_ui_presets_delete(self._read_json()))
            return
        if path == "/api/stop-all":
            self._send_json(api_stop_all())
            return
        if path == "/api/deps/install":
            self._send_json(api_deps_install(self._read_json()))
            return
        if path == "/api/inspect/local":
            raw = self._read_raw(MAX_LOCAL_UPLOAD)
            raw_name = urllib.parse.unquote(self.headers.get("X-File-Name") or "image")
            self._send_json(api_inspect_local(raw_name, raw))
            return
        if path == "/api/related/start":
            self._send_json(api_related_start(self._read_json()))
            return
        if path == "/api/related/next":
            self._send_json(api_related_next(self._read_json()))
            return
        if path == "/api/lookup":
            self._send_json(api_lookup(self._read_json()))
            return
        if path == "/api/download":
            self._send_json(api_download(self._read_json()))
            return
        if path == "/api/open-output":
            self._send_json(api_open_output(self._read_json()))
            return
        if path == "/api/scan/start":
            self._send_json(api_scan_start(self._read_json()))
            return
        if path == "/api/library/delete":
            self._send_json(api_library_delete(self._read_json()))
            return
        if path == "/api/mcp/enabled":
            self._send_json(api_mcp_enabled(self._read_json(), self.server.server_port))
            return
        if path == "/api/mcp/rotate":
            self._send_json(api_mcp_rotate(self._read_json(), self.server.server_port))
            return
        if path == "/api/settings":
            self._send_json(api_save_settings(self._read_json()))
            return
        if path == "/api/network/speedtest":
            self._send_json(api_network_speedtest(self._read_json()))
            return
        m = re.fullmatch(r"/api/jobs/([A-Za-z0-9_-]+)/retry", path)
        if m:
            self._read_json()
            self._send_json(api_job_retry(m.group(1)))
            return
        m = re.fullmatch(r"/api/scan/([A-Za-z0-9_-]+)/stop", path)
        if m:
            self._read_json()  # 消费请求体，避免 keep-alive 下残留到下一个请求
            self._send_json(api_scan_stop(m.group(1)))
            return
        m = re.fullmatch(r"/api/jobs/([A-Za-z0-9_-]+)/cancel", path)
        if m:
            self._read_json()
            self._send_json(api_job_cancel(m.group(1)))
            return
        raise ApiError(404, f"接口不存在：POST {path}")

    # -- 静态文件 ----------------------------------------------------------

    def _serve_static(self, path):
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        if rel.endswith("/"):
            rel += "index.html"
        root = os.path.abspath(WEB_DIR)
        full = os.path.abspath(os.path.join(root, rel.replace("/", os.sep)))
        # 防目录穿越
        if not (full == root or full.lower().startswith(root.lower() + os.sep)):
            raise ApiError(404, "文件不存在")
        if os.path.isdir(full):
            full = os.path.join(full, "index.html")
        if not os.path.isfile(full):
            if path in ("", "/"):
                # web/index.html 尚未就绪时给一个提示页，方便前端联调
                placeholder = (
                    "<!doctype html><html lang=\"zh-CN\"><meta charset=\"utf-8\">"
                    "<title>Pixiv 漫画采集器</title>"
                    "<body style=\"font-family:system-ui,Segoe UI;padding:40px;color:#333\">"
                    "<h2>后端已启动</h2>"
                    "<p>web/index.html 尚未就绪：请把前端文件放到 <code>web/</code> 目录。</p>"
                    "<p>API 健康检查：<a href=\"/api/config\">/api/config</a></p>"
                    "</body></html>"
                )
                self._send_bytes(placeholder.encode("utf-8"), "text/html; charset=utf-8")
                return
            raise ApiError(404, "文件不存在")
        try:
            with open(full, "rb") as handle:
                body = handle.read()
        except OSError as exc:
            raise ApiError(404, f"读取文件失败：{exc}") from exc
        ext = os.path.splitext(full)[1].lower()
        content_type = MIME_TYPES.get(ext) or mimetypes.guess_type(full)[0] or "application/octet-stream"
        self._send_bytes(body, content_type, cache="no-cache")


# ---------------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------------

def load_key_file(cli_key_file=None):
    """按约定顺序查找密钥文件并载入内存。"""
    candidates = []
    if cli_key_file:
        candidates.append(os.path.abspath(cli_key_file))
    candidates.append(KEY_FILE_IN_DIR)
    candidates.append(DESKTOP_KEY_PATH)
    candidates.append(CONFIG_FILE_IN_DIR)

    for path in candidates:
        if not os.path.isfile(path):
            continue
        data = read_key_file(path)
        if not data.get("refresh_token"):
            continue
        STATE.key_path = path
        STATE.key_data = data
        STATE.client.refresh_token = data["refresh_token"]
        return path, data

    # 一个都没找到：记住“将要保存”的位置，供 config 展示
    STATE.key_path = os.path.abspath(cli_key_file) if cli_key_file else KEY_FILE_IN_DIR
    STATE.key_data = {}
    return None, {}


class QuietThreadingHTTPServer(ThreadingHTTPServer):
    """浏览器刷新/关闭连接时不要往控制台打印无意义的 ConnectionResetError。"""

    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


# ---------------------------------------------------------------------------
# 可选组件：状态检测 + 一键安装
# ---------------------------------------------------------------------------

# 允许在这个页面里自动安装的包（别的包不认，避免变成任意命令执行）
INSTALLABLE_PACKAGES = {
    "pywebview": {
        "name": "一键登录组件（pywebview）",
        "why": "缺了它就只能手动粘贴授权码，不能弹出内置登录窗口",
    },
    "pillow": {
        "name": "图片处理组件（Pillow）",
        "why": "缺了它缩略图会退回原图，LSB 隐写深扫和动图转 gif 也用不了",
    },
}


def _module_available(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _webview2_runtime_available():
    """Windows 上检查 WebView2 运行时；其它平台返回 None（不适用）。"""
    if os.name != "nt":
        return None
    candidates = [
        os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "EdgeWebView", "Application"),
        os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "EdgeWebView", "Application"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "EdgeWebView", "Application"),
    ]
    for path in candidates:
        if path and os.path.isdir(path):
            return True
    try:
        import winreg  # noqa: PLC0415 - 仅 Windows

        key = r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            winreg.QueryValueEx(handle, "pv")
        return True
    except Exception:  # noqa: BLE001
        return False


def _pip_available():
    if _module_available("pip"):
        return True
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "--version"],
            capture_output=True, timeout=10,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def api_capabilities():
    """页面要用的能力探测：缺什么组件、能不能自动装。"""
    webview = _module_available("webview")
    runtime = _webview2_runtime_available()
    pillow = _module_available("PIL")
    pip_ok = _pip_available()
    items = [
        {
            "key": "pywebview",
            "name": INSTALLABLE_PACKAGES["pywebview"]["name"],
            "why": INSTALLABLE_PACKAGES["pywebview"]["why"],
            "installed": webview,
            "installable": pip_ok,
            # Windows 上 pywebview 还依赖 WebView2 运行时
            "needs": "WebView2 运行时" if os.name == "nt" and runtime is False else "",
        },
        {
            "key": "pillow",
            "name": INSTALLABLE_PACKAGES["pillow"]["name"],
            "why": INSTALLABLE_PACKAGES["pillow"]["why"],
            "installed": pillow,
            "installable": pip_ok,
            "needs": "",
        },
    ]
    return {
        "ok": True,
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "pip": pip_ok,
        "webview2": runtime,
        "items": items,
        # 一键登录能不能用：pywebview 装了，且（Windows 下）WebView2 运行时在
        "auto_login_ready": bool(webview and (runtime is not False)),
    }


def _drain_dep_task(task_id, proc):
    record = None
    with STATE.dep_tasks_lock:
        record = STATE.dep_tasks.get(task_id)
    if record is None:
        return
    try:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = str(raw).rstrip()
            if not line:
                continue
            with STATE.dep_tasks_lock:
                if task_id in STATE.dep_tasks:
                    STATE.dep_tasks[task_id]["log"].append(line[:300])
                    if len(STATE.dep_tasks[task_id]["log"]) > 400:
                        STATE.dep_tasks[task_id]["log"] = STATE.dep_tasks[task_id]["log"][-200:]
        code = proc.wait(timeout=600)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except OSError:
            pass
        code = -1
    with STATE.dep_tasks_lock:
        record = STATE.dep_tasks.get(task_id)
        if record is None:
            return
        record["state"] = "done" if code == 0 else "fail"
        record["exit_code"] = code
        record["finished_at"] = time.time()


def api_deps_install(payload):
    """自动安装可选组件（只允许白名单里的包）。"""
    package = str(payload.get("package") or "").strip().lower()
    if package not in INSTALLABLE_PACKAGES:
        raise PixivError(f"不支持自动安装 {package or '（空）'}", 400)
    if not _pip_available():
        raise PixivError("当前环境没有 pip，无法自动安装；请参考 README 手动安装", 400)
    if _module_available("webview" if package == "pywebview" else "PIL"):
        return {"ok": True, "already": True, "package": package}
    with STATE.dep_tasks_lock:
        for task_id, record in list(STATE.dep_tasks.items()):
            if record.get("package") == package and record.get("state") == "running":
                return {"ok": True, "task_id": task_id, "package": package, "reused": True}
    command = [
        sys.executable, "-m", "pip", "install", "--upgrade",
        "--disable-pip-version-check", package,
    ]
    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
    except OSError as exc:
        raise PixivError(f"启动 pip 失败：{exc}", 500) from exc
    task_id = uuid.uuid4().hex[:12]
    with STATE.dep_tasks_lock:
        STATE.dep_tasks[task_id] = {
            "package": package,
            "proc": proc,
            "state": "running",
            "log": [],
            "started_at": time.time(),
            "finished_at": None,
        }
    threading.Thread(
        target=_drain_dep_task, args=(task_id, proc), name=f"pip-{package}", daemon=True
    ).start()
    safe_print(f"[组件] 开始安装 {package}", flush=True)
    return {"ok": True, "task_id": task_id, "package": package}


def api_deps_status(task_id):
    task_id = str(task_id or "").strip()
    with STATE.dep_tasks_lock:
        record = STATE.dep_tasks.get(task_id)
        if record is None:
            raise PixivError("安装任务不存在", 404)
        state = record["state"]
        log = list(record["log"][-40:])
        package = record["package"]
    if state == "running" and time.time() - record.get("started_at", 0) > 900:
        try:
            record["proc"].kill()
        except OSError:
            pass
        state = "fail"
    installed = _module_available("webview" if package == "pywebview" else "PIL")
    return {
        "ok": True,
        "task_id": task_id,
        "package": package,
        "state": state,
        "installed": installed,
        "log": log,
    }


# ---------------------------------------------------------------------------
# 本地图片检查（不限于 Pixiv 下载的图）
# ---------------------------------------------------------------------------

MAX_LOCAL_UPLOAD = 64 * 1024 * 1024
ALLOWED_UPLOAD_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif"}


def api_inspect_local(filename, data):
    """检查任意一张本地图片的元数据，不需要登录、不联网、不落盘到 output。"""
    if _inspect_image is None:
        raise PixivError("metadata_inspect.py 未加载，无法检查图片", 500)
    if not data:
        raise PixivError("没有收到图片内容", 400)
    if len(data) > MAX_LOCAL_UPLOAD:
        raise PixivError(f"图片超过 {MAX_LOCAL_UPLOAD // (1024 * 1024)} MB，暂不支持", 413)
    name = str(filename or "image").strip().replace("\\", "/").split("/")[-1][:120] or "image"
    suffix = os.path.splitext(name)[1].lower()
    if suffix not in ALLOWED_UPLOAD_EXT:
        raise PixivError(f"不支持的图片格式：{suffix or '未知'}", 400)
    fd, temp_path = tempfile.mkstemp(prefix="inspect-", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        result = _inspect_image(temp_path)
    finally:
        _silent_remove(temp_path)
    result = dict(result or {})
    result["filename"] = name
    result["bytes"] = len(data)
    return result


# ---------------------------------------------------------------------------
# 输入文件夹：扫描本地图片，快速标出有没有 AI 痕迹
# ---------------------------------------------------------------------------

INPUT_SCAN_MAX_FILES = 400
INPUT_SCAN_MAX_DEPTH = 4
_INPUT_CACHE = {}          # rel -> (mtime, size, entry)
_INPUT_CACHE_LOCK = threading.RLock()
_INPUT_THUMB_CACHE = {}
_INPUT_THUMB_LOCK = threading.RLock()
INPUT_THUMB_SIZE = 360


def input_root():
    return os.path.abspath(INPUT_DIR)


def _input_resolve(rel):
    """把页面给的相对路径锁死在输入文件夹内。"""
    text = str(rel or "").replace("\\", "/").strip().lstrip("/")
    if not text:
        raise PixivError("缺少文件路径", 400)
    root = input_root()
    full = os.path.abspath(os.path.join(root, text.replace("/", os.sep)))
    if full != root and not full.lower().startswith(root.lower() + os.sep):
        raise PixivError("路径越界", 400)
    return full


def _input_walk(limit=INPUT_SCAN_MAX_FILES):
    """递归列出输入文件夹里的图片；深度、数量、隐藏文件都有上限。"""
    root = input_root()
    found = []
    if not os.path.isdir(root):
        return found
    root_depth = root.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(root):
        depth = dirpath.rstrip(os.sep).count(os.sep) - root_depth
        if depth >= INPUT_SCAN_MAX_DEPTH:
            dirnames[:] = []
        dirnames[:] = sorted(d for d in dirnames if not d.startswith("."))
        for name in sorted(filenames):
            if name.startswith("."):
                continue
            if os.path.splitext(name)[1].lower() not in ALLOWED_UPLOAD_EXT:
                continue
            full = os.path.join(dirpath, name)
            found.append((os.path.relpath(full, root).replace(os.sep, "/"), full))
            if len(found) >= limit:
                return found
    return found


def _input_media_url(kind, rel):
    """给 <img> 用的地址：带 ?k= 一过性 token（img 发不了自定义 header）。"""
    return f"/api/input/{kind}?p=" + urllib.parse.quote(str(rel), safe="") + "&k=" + STATE.api_token


def _input_entry(rel, full, deep):
    """单个文件的检查结果（扫描列表用的精简版 + 详情用的完整版共用）。"""
    try:
        stat_info = os.stat(full)
    except OSError as exc:
        return {
            "rel": rel,
            "name": os.path.basename(rel),
            "ok": False,
            "error": f"无法访问：{exc}",
            "has_ai": False,
            "format": "",
            "size": 0,
        }
    key = (stat_info.st_mtime, stat_info.st_size)
    with _INPUT_CACHE_LOCK:
        cached = _INPUT_CACHE.get(rel)
    if cached and cached[0] == key and (cached[1].get("_deep") or not deep):
        entry = dict(cached[1])
        entry["cached"] = True
        entry.pop("_deep", None)
        return entry

    result = _inspect_image(full, deep=deep) if _inspect_image else {}
    result = dict(result or {})
    entry = {
        "rel": rel,
        "name": os.path.basename(rel),
        "dir": os.path.dirname(rel),
        "size": int(stat_info.st_size),
        "mtime": int(stat_info.st_mtime),
        "thumb": _input_media_url("thumb", rel),
        "file": _input_media_url("file", rel),
        "ok": bool(result.get("ok")),
        "error": str(result.get("error") or ""),
        "format": str(result.get("format") or ""),
        "has_ai": bool(result.get("has_ai_markers")),
        "has_meta": bool(result.get("has_metadata")),
        "damaged": bool(result.get("damaged")),
        "markers": [str(m) for m in (result.get("generation_markers") or [])][:12],
        "field_count": len(result.get("fields") or {}),
        "evidence": str(result.get("evidence") or "")[:300],
        "notes": [str(n) for n in (result.get("notes") or [])][:3],
        "_deep": deep,
    }
    with _INPUT_CACHE_LOCK:
        if len(_INPUT_CACHE) > 2000:
            _INPUT_CACHE.clear()
        _INPUT_CACHE[rel] = (key, dict(entry))
    entry.pop("_deep", None)
    return entry


def api_input_scan(force=False, deep=False, limit=INPUT_SCAN_MAX_FILES):
    """扫描输入文件夹：先快速标出哪些有 AI 痕迹，详情再按需深扫。"""
    root = input_root()
    if not os.path.isdir(root):
        try:
            os.makedirs(root, exist_ok=True)
        except OSError as exc:
            raise PixivError(f"无法创建输入文件夹：{exc}", 500) from exc
    limit = _clamp_int(limit, 1, INPUT_SCAN_MAX_FILES, INPUT_SCAN_MAX_FILES)
    started = time.time()
    if force:
        with _INPUT_CACHE_LOCK:
            _INPUT_CACHE.clear()
    files = _input_walk(limit + 1)
    truncated = len(files) > limit
    files = files[:limit]
    items = [_input_entry(rel, full, deep) for rel, full in files]
    # 有 AI 痕迹的排最前，其次是正常但无痕迹，最后是解析失败的
    def sort_key(entry):
        if not entry.get("ok"):
            tier = 2
        elif entry.get("has_ai"):
            tier = 0
        else:
            tier = 1
        return (tier, -int(entry.get("mtime") or 0), entry.get("rel") or "")
    items.sort(key=sort_key)
    ai_count = sum(1 for item in items if item.get("has_ai"))
    return {
        "ok": True,
        "root": root,
        "count": len(items),
        "ai_count": ai_count,
        "failed_count": sum(1 for item in items if not item.get("ok")),
        "truncated": truncated,
        "deep": bool(deep),
        "elapsed_ms": int((time.time() - started) * 1000),
        "items": items,
    }


def api_input_detail(rel):
    """单个文件的完整数据（含 LSB 深扫、全部字段与提示）。"""
    if _inspect_image is None:
        raise PixivError("metadata_inspect.py 未加载，无法检查图片", 500)
    full = _input_resolve(rel)
    if not os.path.isfile(full):
        raise PixivError("文件不存在", 404)
    if os.path.getsize(full) > MAX_LOCAL_UPLOAD:
        raise PixivError(
            f"文件超过 {MAX_LOCAL_UPLOAD // (1024 * 1024)} MB，暂不支持深扫", 413
        )
    started = time.time()
    result = dict(_inspect_image(full) or {})
    result.update({
        "rel": str(rel).replace("\\", "/").lstrip("/"),
        "filename": os.path.basename(full),
        "bytes": os.path.getsize(full),
        "thumb": _input_media_url("thumb", str(rel)),
        "file": _input_media_url("file", str(rel)),
        "elapsed_ms": int((time.time() - started) * 1000),
    })
    return result


def _input_thumb_path(full):
    return (full, os.path.getmtime(full), os.path.getsize(full))


def _load_pillow():
    """Pillow 是可选依赖，用到时再导入。"""
    try:
        from PIL import Image  # noqa: PLC0415

        return Image
    except Exception:  # noqa: BLE001
        return None


def api_input_thumb(rel):
    """输入文件夹里的图片缩略图；没有 Pillow 就直接返回原图。"""
    full = _input_resolve(rel)
    if not os.path.isfile(full):
        raise PixivError("文件不存在", 404)
    try:
        key = _input_thumb_path(full)
    except OSError as exc:
        raise PixivError(f"无法读取：{exc}", 404) from exc
    with _INPUT_THUMB_LOCK:
        cached = _INPUT_THUMB_CACHE.get(key)
    if cached:
        return cached
    payload = None
    Image = _load_pillow()
    if Image is not None:
        try:
            with Image.open(full) as image:
                image.thumbnail((INPUT_THUMB_SIZE, INPUT_THUMB_SIZE))
                buffer = io.BytesIO()
                image.convert("RGB").save(buffer, format="JPEG", quality=82)
                payload = (buffer.getvalue(), "image/jpeg")
        except Exception:  # noqa: BLE001 - 缩略图失败退回原图
            payload = None
    if payload is None:
        try:
            with open(full, "rb") as handle:
                payload = (
                    handle.read(),
                    MIME_TYPES.get(os.path.splitext(full)[1].lower()) or "application/octet-stream",
                )
        except OSError as exc:
            raise PixivError(f"无法读取：{exc}", 404) from exc
    with _INPUT_THUMB_LOCK:
        if len(_INPUT_THUMB_CACHE) > 400:
            _INPUT_THUMB_CACHE.clear()
        _INPUT_THUMB_CACHE[key] = payload
    return payload


def api_input_file(rel):
    """原图字节（大图查看用）。"""
    full = _input_resolve(rel)
    if not os.path.isfile(full):
        raise PixivError("文件不存在", 404)
    if os.path.getsize(full) > MAX_LOCAL_UPLOAD:
        raise PixivError("文件过大", 413)
    try:
        with open(full, "rb") as handle:
            body = handle.read()
    except OSError as exc:
        raise PixivError(f"无法读取：{exc}", 404) from exc
    ext = os.path.splitext(full)[1].lower()
    return body, (MIME_TYPES.get(ext) or "application/octet-stream")


def _probe_existing_instance(url):
    """探测端口上跑的是不是本程序；是就返回版本号，否则返回空字符串。"""
    try:
        resp = requests.get(url + "/api/config", timeout=2)
        if resp.status_code != 200:
            return ""
        data = resp.json()
    except Exception:  # noqa: BLE001
        return ""
    if isinstance(data, dict) and data.get("ok") and data.get("api_token"):
        return str(data.get("version") or "未知版本")
    return ""


def _auto_login_with_saved_key(key_data):
    """启动时用保存的 refresh_token 直接登录，省掉"每次打开点一下连接账号"。

    放在后台线程里做：网络慢或者 Pixiv 抽风时不能拖住服务启动。
    """
    token = str((key_data or {}).get("refresh_token") or "").strip()
    if not token:
        STATE.auto_login = {"state": "none", "message": "没有找到保存的密钥"}
        return
    STATE.auto_login = {"state": "running", "message": "正在用保存的密钥自动连接…"}
    try:
        user = STATE.client.login(token)
    except Exception as exc:  # noqa: BLE001 - 自动连接失败不致命，页面上还能手动连
        STATE.auto_login = {"state": "fail", "message": str(exc)}
        safe_print(f"[自动连接] 失败：{exc}", flush=True)
        safe_print("           可以在页面上手动点「连接账号」", flush=True)
        return
    display = user.get("name") or user.get("account") or ""
    STATE.auto_login = {"state": "ok", "message": f"已自动连接 {display}".strip()}
    safe_print(f"[自动连接] 成功：{display}", flush=True)


def main(argv=None):
    try:
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass

    parser = argparse.ArgumentParser(description=f"{APP_NAME} 本地后端服务 v{APP_VERSION}")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    parser.add_argument("--key-file", default=None, help="通行密钥文件路径（默认自动查找）")
    parser.add_argument("--open", action="store_true", dest="open_browser", help="启动后自动打开浏览器")
    args = parser.parse_args(argv)

    os.makedirs(WEB_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(INPUT_DIR, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)
    STATE.output_dir = OUTPUT_DIR
    STATE.settings = load_settings()
    apply_current_network()
    _init_library_index()
    # 每次启动都清空逛逛的扫描结果，避免看到上次的旧标记
    cleared_scans = clear_browse_scan_cache()
    safe_print(f"[逛逛] 已清空上次的扫描缓存（{cleared_scans} 条）", flush=True)

    key_path, key_data = load_key_file(args.key_file)
    url = f"http://127.0.0.1:{args.port}"
    safe_print("=" * 62)
    safe_print(f"  {APP_NAME}  v{APP_VERSION}  （后端服务）")
    safe_print("=" * 62)
    safe_print(f"  本地地址 : {url}")
    safe_print(f"  静态目录 : {WEB_DIR}")
    safe_print(f"  输出目录 : {OUTPUT_DIR}")
    safe_print(f"  网络模式 : {STATE.settings.get('proxy_mode')} {STATE.settings.get('proxy_url') or ''}".rstrip())
    safe_print(f"  日志文件 : {os.path.join(LOG_DIR, 'app.log')}")
    if key_path:
        account = key_data.get("account") or "未标注账号"
        safe_print(f"  密钥文件 : {key_path}  （{account}）")
    else:
        safe_print(f"  密钥文件 : 未找到，可在页面中手动填写 refresh_token（将保存到 {STATE.key_path}）")
    safe_print("  按 Ctrl+C 停止服务")
    safe_print("=" * 62)

    try:
        httpd = QuietThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as exc:
        # 端口被占最常见的原因是"上一个实例没退干净"（朋友反馈的"只能重启电脑"）。
        # 如果占着端口的其实是我们自己，就别报错让人去换端口，直接打开页面。
        existing = _probe_existing_instance(url)
        if existing:
            safe_print(f"[提示] {url} 上已经有一个本程序在运行（{existing}）")
            safe_print("       直接使用它即可；要重启请先关掉旧窗口。")
            if args.open_browser:
                try:
                    webbrowser.open(url)
                except Exception:  # noqa: BLE001
                    pass
            return 0
        safe_print(f"[错误] 端口 {args.port} 无法监听：{exc}")
        safe_print("       请换一个端口：python server.py --port 8766")
        return 1
    httpd.daemon_threads = True

    threading.Thread(
        target=_auto_login_with_saved_key, args=(key_data,), name="auto-login", daemon=True
    ).start()

    if args.open_browser:
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        safe_print("\n[停止] 正在关闭服务…")
    finally:
        try:
            httpd.server_close()
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
