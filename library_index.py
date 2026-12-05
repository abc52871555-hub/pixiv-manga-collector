"""作品库索引（SQLite）：把"有哪些作品"从扫目录名改成查索引。

为什么需要它
------------
旧逻辑用 ``os.scandir(OUTPUT_DIR)`` 只看顶层，判断"这个作品下过没有"。
一旦作品被写进扫描批次目录（``output/AI元数据扫描/{session}/batch_xxx/{id}_标题/``），
顶层就一个都看不见 —— 已下载的作品会被当成新的重下一遍。

索引把三件事解耦：

1. **目录摆在哪** 由索引记录，去重不再依赖"作品必须在 output 第一层"。
2. **标题变了** 不影响判断：目录名 ``{id}_{标题}`` 里的标题可以变，
   同一 id 出现多份目录时只记一条主记录，其余进 ``dupes`` 表备查。
3. **同一 id 多份副本** 从隐患变成可查询的数据（库里真会出现，比如"命中作品"里留的副本）。

索引是派生数据，删掉能重建，所以放在 ``output/.library.db``；
写不了就退到 ``:memory:``（进程内可用，重启重建），不会拖垮主程序。

用法
----
    from library_index import index

    index.configure(output_dir)          # 绑定输出目录（可重复调用）
    index.refresh()                       # 增量刷新，TTL 内直接返回
    index.downloaded_ids()                # -> set[int]
    index.work_dir(123456)                # -> "D:\\...\\output\\...\\123456_标题" 或 None

命令行自查：

    python library_index.py --root output --stats
    python library_index.py --root output --verify      # 和暴力扫盘比对
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import threading
import time
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple

SCHEMA_VERSION = 1

# 作品目录名：{id} 或 {id}_{标题}
WORK_NAME_RE = re.compile(r"^(\d+)(?:_(.*))?$")
# 页文件名：{id}_p{两位以上序号}.{ext}
PAGE_NAME_RE = re.compile(r"^(\d+)_p(\d+)\.([A-Za-z0-9]+)$")
PAGE_EXTS = {"jpg", "jpeg", "png", "webp", "gif", "avif"}

INFO_NAME = "info.json"
SCAN_NAME = "metadata_scan.json"
DB_NAME = ".library.db"

# 默认刷新节流：1.5 秒内的重复调用直接复用上次结果。
DEFAULT_TTL = 1.5
# 增量判定用的 mtime 容差（FAT/网络盘的 mtime 精度只有 2 秒）
MTIME_EPS = 2.0

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS works (
    work_id    INTEGER PRIMARY KEY,
    dir_rel    TEXT    NOT NULL,
    dir_name   TEXT    NOT NULL,
    title      TEXT    NOT NULL DEFAULT '',
    pages      INTEGER NOT NULL DEFAULT 0,   -- 最大页序 + 1
    page_files INTEGER NOT NULL DEFAULT 0,   -- 实际页文件数
    has_info   INTEGER NOT NULL DEFAULT 0,
    has_scan   INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    depth      INTEGER NOT NULL DEFAULT 0,
    dir_mtime  REAL    NOT NULL DEFAULT 0,
    indexed_at REAL    NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_works_dir ON works(dir_rel);
CREATE TABLE IF NOT EXISTS dupes (
    work_id    INTEGER NOT NULL,
    dir_rel    TEXT    NOT NULL,
    dir_name   TEXT    NOT NULL,
    page_files INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    seen_at    REAL    NOT NULL DEFAULT 0,
    PRIMARY KEY (work_id, dir_rel)
);
"""


# ---------------------------------------------------------------------------
# 扫描
# ---------------------------------------------------------------------------

def normalize_rel(rel: str) -> str:
    """统一成 posix 风格相对路径，避免 Windows 反斜杠混进库和接口。"""
    return str(rel or "").replace("\\", "/").strip("/")


def _relpath(path: str, root: str) -> str:
    return normalize_rel(os.path.relpath(path, root))


def _probe_work_dir(path: str, work_id: int) -> Optional[dict]:
    """看一个候选目录里到底有什么。不是作品目录就返回 None。"""
    page_files = 0
    pages = 0
    size_bytes = 0
    has_info = False
    has_scan = False
    try:
        with os.scandir(path) as it:
            for entry in it:
                name = entry.name
                try:
                    is_file = entry.is_file()
                except OSError:
                    continue
                if not is_file:
                    continue
                if name == INFO_NAME:
                    has_info = True
                    continue
                if name == SCAN_NAME:
                    has_scan = True
                    continue
                m = PAGE_NAME_RE.match(name)
                if not m:
                    continue
                if int(m.group(1)) != work_id:
                    continue
                if m.group(3).lower() not in PAGE_EXTS:
                    continue
                page_files += 1
                index_no = int(m.group(2))
                if index_no + 1 > pages:
                    pages = index_no + 1
                try:
                    size_bytes += entry.stat().st_size
                except OSError:
                    pass
    except OSError:
        return None

    # 一个既没有页文件也没有 info.json 的目录，不当作作品
    if page_files == 0 and not has_info and not has_scan:
        return None

    return {
        "pages": pages,
        "page_files": page_files,
        "has_info": 1 if has_info else 0,
        "has_scan": 1 if has_scan else 0,
        "size_bytes": size_bytes,
    }


def iter_work_dirs(root: str) -> Iterator[Tuple[int, str, int]]:
    """递归找出 root 下所有作品目录，产出 (work_id, 绝对路径, 深度)。

    作品目录不会被继续下钻（里面只有图片），所以不会把页文件当目录看，
    也不会把作品目录里再套的目录误判成新作品。
    """
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        return
    stack = [(root, 0)]
    while stack:
        current, depth = stack.pop()
        try:
            with os.scandir(current) as it:
                entries = list(it)
        except OSError:
            continue
        for entry in entries:
            try:
                if not entry.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            m = WORK_NAME_RE.match(entry.name)
            if not m:
                stack.append((entry.path, depth + 1))
                continue
            work_id = int(m.group(1))
            probe = _probe_work_dir(entry.path, work_id)
            if probe is None:
                # 看着像但不是作品，继续下钻，别漏掉里面的东西
                stack.append((entry.path, depth + 1))
                continue
            yield work_id, entry.path, depth + 1


def brute_force_ids(root: str) -> Set[int]:
    """不依赖索引的兜底实现：直接扫盘。用于校验和索引不可用时。"""
    return {work_id for work_id, _path, _depth in iter_work_dirs(root)}


def is_work_dir(path: str) -> Optional[int]:
    """判断一个目录是不是作品目录，是则返回作品 id。

    判定标准和索引一致（目录名 ``{id}_{标题}`` 且里面有页文件或 info.json），
    所以删除操作可以拿它当守卫，不再靠"是不是 output 的直接子目录"猜。
    """
    path = os.path.abspath(path or "")
    name = os.path.basename(path)
    m = WORK_NAME_RE.match(name)
    if not m:
        return None
    work_id = int(m.group(1))
    return work_id if _probe_work_dir(path, work_id) is not None else None


# ---------------------------------------------------------------------------
# 索引
# ---------------------------------------------------------------------------

def _row_rank(row: dict) -> tuple:
    """同一 id 有多份目录时，谁当主记录：页文件多 > 有 scan > 有 info > 路径浅 > 体积大。"""
    return (
        row.get("page_files", 0),
        row.get("has_scan", 0),
        row.get("has_info", 0),
        -row.get("depth", 99),
        row.get("size_bytes", 0),
    )


class LibraryIndex:
    """output 目录的作品索引。线程安全：连接加锁串行使用。"""

    def __init__(self, root: str, db_path: Optional[str] = None, ttl: float = DEFAULT_TTL):
        self._lock = threading.RLock()
        self._ttl = ttl
        self._last_refresh = 0.0
        self._dirty = True
        self._db_path = ""
        self._in_memory = False
        self.root = ""
        self.conn: Optional[sqlite3.Connection] = None
        self.configure(root, db_path)

    # -- 生命周期 ----------------------------------------------------------

    def configure(self, root: str, db_path: Optional[str] = None):
        """绑定输出目录。目录或 db 路径变化时重建连接。"""
        with self._lock:
            root = os.path.abspath(root)
            path = db_path or os.path.join(root, DB_NAME)
            if root == self.root and path == self._db_path and self.conn is not None:
                return self
            self.close()
            self.root = root
            self._db_path = path
            self.conn = self._connect(path)
            self._in_memory = self.conn is not None and self._db_path == ":memory:"
            self._dirty = True
            self._last_refresh = 0.0
            return self

    def _connect(self, path: str) -> sqlite3.Connection:
        candidates = [path]
        if path != ":memory:":
            candidates.append(os.path.join(self.root, ".cache", "library.db"))
            candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".cache", "library.db"))
        fallback: Optional[sqlite3.Connection] = None
        for candidate in candidates:
            try:
                if candidate != ":memory:":
                    os.makedirs(os.path.dirname(os.path.abspath(candidate)), exist_ok=True)
                conn = sqlite3.connect(candidate, timeout=5.0, check_same_thread=False)
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA busy_timeout=5000")
                conn.executescript(_SCHEMA)
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES('schema', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(SCHEMA_VERSION),),
                )
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES('root', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (self.root,),
                )
                conn.commit()
                self._db_path = candidate
                return conn
            except (sqlite3.Error, OSError):
                if fallback is not None:
                    try:
                        fallback.close()
                    except sqlite3.Error:
                        pass
                fallback = None
                continue
        # 全都不行：退到内存库，功能不受影响，只是每次启动重建
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.executescript(_SCHEMA)
        conn.commit()
        self._db_path = ":memory:"
        return conn

    def close(self):
        with self._lock:
            if self.conn is not None:
                try:
                    self.conn.close()
                except sqlite3.Error:
                    pass
            self.conn = None
            self._dirty = True
            self._last_refresh = 0.0

    @property
    def db_path(self) -> str:
        return self._db_path

    @property
    def in_memory(self) -> bool:
        return self._in_memory

    # -- 刷新 --------------------------------------------------------------

    def invalidate(self):
        """外部改了磁盘（下载完、删除后）调用，下次访问强制重扫。"""
        with self._lock:
            self._dirty = True
            self._last_refresh = 0.0

    def refresh(self, force: bool = False) -> dict:
        """重扫 root，更新索引。TTL 内且未失效时直接返回缓存结果。"""
        with self._lock:
            now = time.time()
            if not force and not self._dirty and (now - self._last_refresh) < self._ttl:
                return self.summary()
            if not os.path.isdir(self.root):
                # 输出目录还不存在：清空索引，别报错
                self._replace_all({})
                self._last_refresh = time.time()
                self._dirty = False
                return self.summary()

            known = self._load_mtimes()
            seen: Dict[int, dict] = {}
            dupes: Dict[int, List[dict]] = {}
            complete = True
            try:
                for work_id, path, depth in iter_work_dirs(self.root):
                    rel = _relpath(path, self.root)
                    dir_name = os.path.basename(path)
                    try:
                        dir_mtime = os.stat(path).st_mtime
                    except OSError:
                        dir_mtime = 0.0
                    cached = known.get(rel)
                    # 目录 mtime 没变就复用上次的文件统计，省掉 2684 次 stat
                    if (
                        not force
                        and cached
                        and cached["work_id"] == work_id
                        and abs(cached["dir_mtime"] - dir_mtime) <= MTIME_EPS
                    ):
                        row = dict(cached)
                    else:
                        probe = _probe_work_dir(path, work_id)
                        if probe is None:
                            continue
                        row = {
                            "work_id": work_id,
                            "dir_rel": rel,
                            "dir_name": dir_name,
                            "title": (WORK_NAME_RE.match(dir_name).group(2) or "") if WORK_NAME_RE.match(dir_name) else "",
                            "depth": depth,
                            "dir_mtime": dir_mtime,
                            **probe,
                        }
                    row["indexed_at"] = now
                    old = seen.get(work_id)
                    if old is None or _row_rank(row) > _row_rank(old):
                        if old is not None:
                            dupes.setdefault(work_id, []).append(old)
                        seen[work_id] = row
                    else:
                        dupes.setdefault(work_id, []).append(row)
            except OSError:
                complete = False

            # 只有走完了才允许删记录，避免中途出错把索引清空
            self._replace_all(seen if complete or not seen else {**self._load_rows(), **seen}, dupes)
            self._last_refresh = time.time()
            self._dirty = False
            return self.summary()

    def _load_mtimes(self) -> Dict[str, dict]:
        if self.conn is None:
            return {}
        try:
            cur = self.conn.execute(
                "SELECT work_id, dir_rel, dir_name, title, pages, page_files, has_info, "
                "has_scan, size_bytes, depth, dir_mtime FROM works"
            )
        except sqlite3.Error:
            return {}
        keys = ["work_id", "dir_rel", "dir_name", "title", "pages", "page_files",
                "has_info", "has_scan", "size_bytes", "depth", "dir_mtime"]
        return {row["dir_rel"]: row for row in (dict(zip(keys, r)) for r in cur.fetchall())}

    def _load_rows(self) -> Dict[int, dict]:
        if self.conn is None:
            return {}
        try:
            cur = self.conn.execute(
                "SELECT work_id, dir_rel, dir_name, title, pages, page_files, has_info, "
                "has_scan, size_bytes, depth, dir_mtime FROM works"
            )
        except sqlite3.Error:
            return {}
        keys = ["work_id", "dir_rel", "dir_name", "title", "pages", "page_files",
                "has_info", "has_scan", "size_bytes", "depth", "dir_mtime"]
        return {row["work_id"]: row for row in (dict(zip(keys, r)) for r in cur.fetchall())}

    def _replace_all(self, rows: Dict[int, dict], dupes: Optional[Dict[int, List[dict]]] = None):
        if self.conn is None:
            return
        try:
            with self.conn:
                self.conn.execute("DELETE FROM works")
                self.conn.executemany(
                    "INSERT OR REPLACE INTO works(work_id, dir_rel, dir_name, title, pages, "
                    "page_files, has_info, has_scan, size_bytes, depth, dir_mtime, indexed_at) "
                    "VALUES(:work_id, :dir_rel, :dir_name, :title, :pages, :page_files, "
                    ":has_info, :has_scan, :size_bytes, :depth, :dir_mtime, :indexed_at)",
                    [self._fill_defaults(row) for row in rows.values()],
                )
                self.conn.execute("DELETE FROM dupes")
                flat = []
                for work_id, items in (dupes or {}).items():
                    for item in items:
                        flat.append({
                            "work_id": work_id,
                            "dir_rel": item.get("dir_rel", ""),
                            "dir_name": item.get("dir_name", ""),
                            "page_files": item.get("page_files", 0),
                            "size_bytes": item.get("size_bytes", 0),
                            "seen_at": time.time(),
                        })
                if flat:
                    self.conn.executemany(
                        "INSERT OR REPLACE INTO dupes(work_id, dir_rel, dir_name, page_files, "
                        "size_bytes, seen_at) VALUES(:work_id, :dir_rel, :dir_name, :page_files, "
                        ":size_bytes, :seen_at)",
                        flat,
                    )
        except sqlite3.Error:
            pass

    @staticmethod
    def _fill_defaults(row: dict) -> dict:
        return {
            "work_id": int(row.get("work_id", 0)),
            "dir_rel": str(row.get("dir_rel", "")),
            "dir_name": str(row.get("dir_name", "")),
            "title": str(row.get("title", "")),
            "pages": int(row.get("pages", 0) or 0),
            "page_files": int(row.get("page_files", 0) or 0),
            "has_info": int(row.get("has_info", 0) or 0),
            "has_scan": int(row.get("has_scan", 0) or 0),
            "size_bytes": int(row.get("size_bytes", 0) or 0),
            "depth": int(row.get("depth", 0) or 0),
            "dir_mtime": float(row.get("dir_mtime", 0.0) or 0.0),
            "indexed_at": float(row.get("indexed_at", time.time()) or time.time()),
        }

    # -- 查询 --------------------------------------------------------------

    def downloaded_ids(self) -> Set[int]:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return set()
            try:
                return {row[0] for row in self.conn.execute("SELECT work_id FROM works")}
            except sqlite3.Error:
                return set()

    def work_dir(self, work_id: int) -> Optional[str]:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return None
            try:
                row = self.conn.execute(
                    "SELECT dir_rel FROM works WHERE work_id = ?", (int(work_id),)
                ).fetchone()
            except (sqlite3.Error, ValueError):
                return None
        if not row:
            return None
        path = os.path.join(self.root, row[0].replace("/", os.sep))
        return path if os.path.isdir(path) else None

    def page_files(self, work_id: int) -> int:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return 0
            try:
                row = self.conn.execute(
                    "SELECT page_files FROM works WHERE work_id = ?", (int(work_id),)
                ).fetchone()
            except (sqlite3.Error, ValueError):
                return 0
        return int(row[0]) if row else 0

    def get(self, work_id: int) -> Optional[dict]:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return None
            try:
                row = self.conn.execute(
                    "SELECT work_id, dir_rel, dir_name, title, pages, page_files, has_info, "
                    "has_scan, size_bytes, depth, dir_mtime FROM works WHERE work_id = ?",
                    (int(work_id),),
                ).fetchone()
            except (sqlite3.Error, ValueError):
                return None
        if not row:
            return None
        keys = ["work_id", "dir_rel", "dir_name", "title", "pages", "page_files",
                "has_info", "has_scan", "size_bytes", "depth", "dir_mtime"]
        result = dict(zip(keys, row))
        result["path"] = os.path.join(self.root, result["dir_rel"].replace("/", os.sep))
        return result

    def all_works(self) -> List[dict]:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return []
            try:
                cur = self.conn.execute(
                    "SELECT work_id, dir_rel, dir_name, title, pages, page_files, has_info, "
                    "has_scan, size_bytes, depth FROM works ORDER BY work_id"
                )
                rows = cur.fetchall()
            except sqlite3.Error:
                return []
        keys = ["work_id", "dir_rel", "dir_name", "title", "pages", "page_files",
                "has_info", "has_scan", "size_bytes", "depth"]
        return [dict(zip(keys, row)) for row in rows]

    def duplicates(self) -> List[dict]:
        self.refresh()
        with self._lock:
            if self.conn is None:
                return []
            try:
                cur = self.conn.execute(
                    "SELECT work_id, dir_rel, dir_name, page_files, size_bytes FROM dupes "
                    "ORDER BY work_id"
                )
                rows = cur.fetchall()
            except sqlite3.Error:
                return []
        keys = ["work_id", "dir_rel", "dir_name", "page_files", "size_bytes"]
        return [dict(zip(keys, row)) for row in rows]

    def add_dir(self, path: str) -> Optional[int]:
        """单个作品目录写进索引，下载完立刻可用，不用为它重扫全库。"""
        path = os.path.abspath(path or "")
        name = os.path.basename(path)
        m = WORK_NAME_RE.match(name)
        if not m:
            return None
        work_id = int(m.group(1))
        probe = _probe_work_dir(path, work_id)
        if probe is None:
            return None
        rel = _relpath(path, self.root)
        try:
            dir_mtime = os.stat(path).st_mtime
        except OSError:
            dir_mtime = 0.0
        row = {
            "work_id": work_id,
            "dir_rel": rel,
            "dir_name": name,
            "title": m.group(2) or "",
            "depth": rel.count("/") if rel else 0,
            "dir_mtime": dir_mtime,
            "indexed_at": time.time(),
            **probe,
        }
        with self._lock:
            if self.conn is None:
                return None
            try:
                with self.conn:
                    # 同一 id 之前指向别的目录（标题变了）：把旧主记录降级成副本
                    old = self.conn.execute(
                        "SELECT dir_rel, dir_name, page_files, size_bytes FROM works WHERE work_id = ?",
                        (work_id,),
                    ).fetchone()
                    if old and old[0] != rel:
                        self.conn.execute(
                            "INSERT OR REPLACE INTO dupes(work_id, dir_rel, dir_name, page_files, "
                            "size_bytes, seen_at) VALUES(?,?,?,?,?,?)",
                            (work_id, old[0], old[1], old[2], old[3], time.time()),
                        )
                    self.conn.execute(
                        "INSERT OR REPLACE INTO works(work_id, dir_rel, dir_name, title, pages, "
                        "page_files, has_info, has_scan, size_bytes, depth, dir_mtime, indexed_at) "
                        "VALUES(:work_id, :dir_rel, :dir_name, :title, :pages, :page_files, "
                        ":has_info, :has_scan, :size_bytes, :depth, :dir_mtime, :indexed_at)",
                        self._fill_defaults(row),
                    )
            except sqlite3.Error:
                return None
        return work_id

    def forget(self, work_id: int) -> None:
        """立刻删掉某作品的索引记录，让调用方拿到"刚删完"的一致视图。

        注意：这**不是**永久忽略。目录若还在磁盘上，下一次真正重扫会把它加回来 ——
        磁盘是事实来源，索引只是缓存。
        """
        with self._lock:
            if self.conn is None:
                return
            try:
                with self.conn:
                    self.conn.execute("DELETE FROM works WHERE work_id = ?", (int(work_id),))
                    self.conn.execute("DELETE FROM dupes WHERE work_id = ?", (int(work_id),))
            except sqlite3.Error:
                pass

    def summary(self) -> dict:
        with self._lock:
            if self.conn is None:
                return {"works": 0, "pages": 0, "bytes": 0, "dupes": 0, "db": "", "root": self.root}
            try:
                row = self.conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(page_files),0), COALESCE(SUM(size_bytes),0) FROM works"
                ).fetchone()
                dupes = self.conn.execute("SELECT COUNT(*) FROM dupes").fetchone()[0]
            except sqlite3.Error:
                return {"works": 0, "pages": 0, "bytes": 0, "dupes": 0, "db": self._db_path, "root": self.root}
        return {
            "works": int(row[0] or 0),
            "pages": int(row[1] or 0),
            "bytes": int(row[2] or 0),
            "dupes": int(dupes or 0),
            "db": self._db_path,
            "root": self.root,
            "in_memory": self._in_memory,
        }


# ---------------------------------------------------------------------------
# 进程级单例
# ---------------------------------------------------------------------------

_index: Optional[LibraryIndex] = None
_index_lock = threading.Lock()


def index(root: Optional[str] = None, db_path: Optional[str] = None) -> LibraryIndex:
    """取全局索引；传 root 时顺带绑定（服务器启动和改输出目录时调用）。"""
    global _index
    with _index_lock:
        if _index is None:
            if root is None:
                raise RuntimeError("首次使用需要提供 output 目录")
            _index = LibraryIndex(root, db_path)
        elif root:
            _index.configure(root, db_path)
        return _index


def close_index():
    global _index
    with _index_lock:
        if _index is not None:
            _index.close()
            _index = None


# ---------------------------------------------------------------------------
# 命令行自查
# ---------------------------------------------------------------------------

def _main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="作品库索引自查工具")
    parser.add_argument("--root", default="output", help="输出目录（默认 output）")
    parser.add_argument("--stats", action="store_true", help="打印索引统计")
    parser.add_argument("--verify", action="store_true", help="与暴力扫盘比对")
    parser.add_argument("--dupes", action="store_true", help="列出同 id 多份副本")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    parser.add_argument("--rebuild", action="store_true", help="强制全量重建")
    args = parser.parse_args(argv)

    if not os.path.isdir(args.root):
        print(f"目录不存在：{args.root}")
        return 2

    started = time.time()
    idx = LibraryIndex(args.root)
    stats = idx.refresh(force=args.rebuild)
    elapsed = time.time() - started

    if args.json:
        payload = {"stats": stats, "seconds": round(elapsed, 3)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"索引库：{stats['db']}")
        print(f"作品数：{stats['works']}   页文件：{stats['pages']}   "
              f"体积：{stats['bytes'] / 1024 / 1024:.1f} MB   副本：{stats['dupes']}")
        print(f"耗时：{elapsed * 1000:.0f} ms")

    if args.dupes:
        items = idx.duplicates()
        print(f"\n同 id 多份副本 {len(items)} 条：")
        for item in items[:50]:
            print(f"  {item['work_id']}  页 {item['page_files']:>3}  {item['dir_rel']}")

    if args.verify:
        brute = brute_force_ids(args.root)
        fast = idx.downloaded_ids()
        print(f"\n暴力扫盘：{len(brute)} 个 id")
        print(f"索引结果：{len(fast)} 个 id")
        only_brute = sorted(brute - fast)
        only_fast = sorted(fast - brute)
        print(f"索引漏掉：{len(only_brute)} {only_brute[:10]}")
        print(f"索引多出：{len(only_fast)} {only_fast[:10]}")
        idx.close()
        return 0 if not only_brute and not only_fast else 1

    idx.close()
    return 0


if __name__ == "__main__":
    sys.exit(_main())
