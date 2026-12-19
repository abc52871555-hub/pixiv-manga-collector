"""下载排队：并行数可设、暂停继续、重启后保留未完成任务。"""
import json, os, re, shutil, sqlite3, threading
from contextlib import nullcontext

PARALLEL = [2]
_lock = threading.RLock()
_loaded = [False]


def _path(S, name):
    folder = os.path.join(S.STATE.output_dir, ".ui")
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, name)


def _jobs(S):
    lock = getattr(S.STATE, "jobs_lock", None)
    with (lock or nullcontext()):
        return [j for j in list(S.STATE.jobs.values()) if hasattr(j, "works")]


def _save(S):
    data = [{"id": j.id, "works": j.works, "opts": j.opts} for j in _jobs(S)
            if j.paused or j.state == "running"]
    with open(_path(S, "queue.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def make(S, job_id, works, opts):
    job = S.DownloadJob(job_id, works, **opts)
    job.works, job.opts, job.waiting, job.paused = works, opts, True, False
    job.phase = "queued"
    lock = getattr(S.STATE, "jobs_lock", None)
    with (lock or nullcontext()):
        S.STATE.jobs[job_id] = job
    return job


def pump(S):
    with _lock:
        jobs = _jobs(S)
        busy = sum(1 for j in jobs if j.state == "running" and not j.waiting)
        for job in jobs:
            if busy >= PARALLEL[0]:
                break
            if job.waiting and not job.paused:
                job.waiting = False
                S.STATE.active_job = job

                def run(job=job):
                    job.run()
                    pump(S)
                threading.Thread(target=run, daemon=True).start()
                busy += 1
        _save(S)


def load(S):
    """上次没下完的任务以暂停状态放回列表，等用户点继续。"""
    with _lock:
        if _loaded[0]:
            return
        _loaded[0] = True
        try:
            with open(_path(S, "queue.json"), encoding="utf-8") as f:
                for e in json.load(f):
                    if e["id"] not in S.STATE.jobs:
                        make(S, e["id"], e["works"], e["opts"]).paused = True
        except (OSError, ValueError, KeyError):
            pass


def api(S, payload):
    load(S)
    action, job = payload.get("action"), S.STATE.jobs.get(str(payload.get("id")))
    if action == "parallel":
        PARALLEL[0] = max(1, min(5, int(payload.get("n") or 2)))
    elif action == "clear":
        with (getattr(S.STATE, "jobs_lock", None) or nullcontext()):
            for j in _jobs(S):
                if not j.paused and j.state != "running":
                    S.STATE.jobs.pop(j.id, None)
    elif job is not None and hasattr(job, "works"):
        if action == "pause" and job.state == "running":
            job.paused = True
            if not job.waiting:
                job.cancel_event.set()
        elif action in ("resume", "retry"):
            if job.state == "running" and not job.waiting:
                if job.paused:
                    return {"ok": False, "error": "正在暂停，请稍后再点"}
            else:
                make(S, job.id, job.works, dict(job.opts, skip_existing=True))
        elif action == "delete":
            job.cancel_event.set()
            job.paused = False
            with (getattr(S.STATE, "jobs_lock", None) or nullcontext()):
                S.STATE.jobs.pop(job.id, None)
    pump(S)
    rows = []
    for j in _jobs(S):
        state = "paused" if j.paused else "queued" if j.waiting else j.state
        rows.append({"id": j.id, "state": state, "title": j.works[0].get("title") or str(j.works[0].get("id")),
                     "count": j.total_works, "done": j.done_works + j.skipped_works, "failed": j.failed_works,
                     "speed": j.speed_bps, "pages": j.done_pages, "total_pages": j.total_pages})
    return {"ok": True, "parallel": PARALLEL[0], "threads": PARALLEL[0] * 4, "jobs": rows}


def stop_all(S):
    for job in _jobs(S):
        if job.state == "running":
            job.paused = True
            job.cancel_event.set()
    _save(S)


def store(S, payload):
    """书签和收藏存在 输出/.ui/ 下，换版本不丢。"""
    key = payload.get("key")
    if key not in ("marks", "favs", "ai"):
        return {"ok": False, "error": "未知存储项"}
    path = _path(S, key + ".json")
    with _lock:
        if "value" in payload:
            with open(path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(payload["value"], f, ensure_ascii=False)
            os.replace(path + ".tmp", path)
        try:
            with open(path, encoding="utf-8") as f:
                return {"ok": True, "value": json.load(f)}
        except (OSError, ValueError):
            return {"ok": True, "value": None}


def _db(S):
    path = _path(S, "memo.db")
    fresh = not os.path.exists(path)
    con = sqlite3.connect(path, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS memo (id INTEGER PRIMARY KEY, residue INTEGER, depth INTEGER)")
    old = _path(S, "ai.json")
    if fresh and os.path.exists(old):  # 导入旧的 JSON 记忆
        try:
            with open(old, encoding="utf-8") as f:
                con.executemany("INSERT OR REPLACE INTO memo VALUES (?,?,0)", [(int(k), int(bool(v))) for k, v in json.load(f).items()])
            con.commit()
            os.replace(old, old + ".done")
        except (OSError, ValueError):
            pass
    return con


def remember(S, found, depth=0):
    """记住扫描结论：residue 有数据残留；depth 0=只看过文件头，1=完整检查过。"""
    if not found:
        return
    with _lock:
        con = _db(S)
        for key, value in found.items():
            row = con.execute("SELECT residue, depth FROM memo WHERE id=?", (int(key),)).fetchone()
            if row and row[1] > depth and not value:
                continue  # 完整检查的结论不被快速检查覆盖
            con.execute("INSERT OR REPLACE INTO memo VALUES (?,?,?)", (int(key), int(bool(value)), max(depth, row[1] if row and value == bool(row[0]) else depth)))
        con.commit()
        con.close()


def recall(S, ids):
    ids = [int(i) for i in ids if str(i).isdigit()][:500]
    if not ids:
        return {}
    with _lock:
        con = _db(S)
        rows = con.execute(f"SELECT id, residue, depth FROM memo WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall()
        con.close()
    return {str(r[0]): [r[1], r[2]] for r in rows}


def live_ids(S):
    """正在下载、排队、暂停中的作品 ID。"""
    return {int(w["id"]) for j in _jobs(S) if j.state == "running" or j.paused for w in j.works}


def export(S, ids):
    """把已下载作品的图片平铺复制到 输出/导出；目标已存在且大小一致就跳过。"""
    dest = os.path.join(S.STATE.output_dir, "导出")
    os.makedirs(dest, exist_ok=True)
    copied = skipped = 0
    missing = []
    for wid in ids:
        folder = S.find_work_dir(int(wid))
        names = [n for n in os.listdir(folder) if re.match(rf"^{int(wid)}_p\d+\.", n)] if folder else []
        if not names:
            missing.append(int(wid))
            continue
        for name in names:
            src, dst = os.path.join(folder, name), os.path.join(dest, name)
            if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src):
                skipped += 1
            else:
                shutil.copy2(src, dst)
                copied += 1
    return {"ok": True, "copied": copied, "skipped": skipped, "missing": missing, "dir": dest}


_local = {"running": False, "total": 0, "done": 0}


def local_scan(S, action):
    """检查本地已下载的作品（完整检查），结果写进记忆。"""
    if action == "start" and not _local["running"]:
        root = S.STATE.output_dir
        found = {}
        for base, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in (".ui", "导出")]
            for n in files:
                m = re.match(r"^(\d{5,})_p0\.(png|jpe?g|webp)$", n, re.I)
                if m:
                    found[int(m[1])] = base
        known = recall(S, list(found))
        todo = [(i, d) for i, d in found.items() if str(i) not in known or known[str(i)][1] < 1]
        _local.update(running=True, total=len(todo), done=0)

        def work():
            try:
                for wid, folder in todo:
                    try:
                        remember(S, {wid: bool(S._inspect_work_dir(folder).get("markers"))}, 1)
                    except Exception:  # noqa: BLE001
                        pass
                    _local["done"] += 1
            finally:
                _local["running"] = False
        threading.Thread(target=work, daemon=True).start()
    return dict(_local, ok=True)
