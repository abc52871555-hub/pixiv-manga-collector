"""作品目录布局：把散落在扫描批次里的作品收拢到一处。

现状问题
--------
扫描任务为了"边下载边检查"，直接把作品下进了批次目录：

    output/AI元数据扫描/{session}/batch_003/{id}_{标题}/{id}_p00.jpg

结果同一个作品会因为"从哪个任务下来的"出现在完全不同的位置，
浏览时要跨四个层级翻，去重也只能靠猜（这正是之前 0 个 id 那个 bug 的根源）。
而扫描真正需要长期保留的只有 ``report.json``，图片本身没必要跟着会话走。

目标布局
--------
::

    output/作品/{id}_{标题}/{id}_p00.jpg     ← 所有作品，一层
    output/AI元数据扫描/{session}/report.json       ← 只留报告
    output/AI元数据扫描/{session}/命中作品/…        ← 命中副本保持原样，不动

本模块只做规划和执行，**不删任何非空目录**：

* 迁移 = 同盘 rename，不复制数据，5 GB 也是秒级；
* 合并重复 = 只搬目标里没有的文件，同名文件一律保留目标那份，冲突写进报告；
* 先出计划（dry-run）给你看，确认了再执行；
* 执行后写 ``作品/_迁移记录-<时间>.json``，每条源→目标都可回溯。

命令行
------
    python library_layout.py --root output --plan          # 只看计划
    python library_layout.py --root output --apply         # 真的迁移
    python library_layout.py --root output --apply --merge # 顺带合并重复副本
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from typing import Dict, List, Optional, Tuple

import library_index
from library_index import is_work_dir, iter_work_dirs, normalize_rel

# 统一作品货架
WORKS_DIR_NAME = "作品"
# 扫描产物目录（与 server.py 保持一致）
SCAN_DIR_NAME = "AI元数据扫描"
# 命中副本：每个会话里单独收藏的副本，不参与迁移
HIT_DIR_NAME = "命中作品"
# 扫描记录文件名（与 server.py 保持一致）
SCAN_NAME = "metadata_scan.json"
# 迁移记录文件名前缀（以 _ 开头，不会被当成作品目录）
MANIFEST_PREFIX = "_迁移记录-"


def _rel(path: str, root: str) -> str:
    return normalize_rel(os.path.relpath(path, root))


def _origin_of(rel: str) -> dict:
    """从当前路径推出作品来源：会话、批次、是否命中副本。

    迁移之后路径里就没有这些信息了，所以必须在搬之前记下来。
    """
    parts = rel.split("/") if rel else []
    if not parts:
        return {}
    if parts[0] != SCAN_DIR_NAME:
        return {"source": "download", "path": rel}
    session = parts[1] if len(parts) > 1 else ""
    batch = ""
    hit = False
    if len(parts) > 2 and parts[2] == HIT_DIR_NAME:
        hit = True
    elif len(parts) > 2 and str(parts[2]).startswith("batch_"):
        batch = parts[2]
    return {
        "source": "hit" if hit else "scan",
        "session": session,
        "batch": batch,
        "path_before_migration": rel,
    }


def _stamp_origin(work_dir: str, rel: str, dry_run: bool) -> bool:
    """把来源写进 info.json，路径变了以后作品库仍然知道它从哪来。"""
    if dry_run:
        return True
    info_path = os.path.join(work_dir, "info.json")
    info = {}
    if os.path.isfile(info_path):
        try:
            with open(info_path, encoding="utf-8") as handle:
                info = json.load(handle)
        except (OSError, ValueError):
            info = {}
    if not isinstance(info, dict):
        info = {}
    info["origin"] = _origin_of(rel)
    info["origin"]["migrated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())
    try:
        tmp = info_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(info, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, info_path)
        return True
    except OSError:
        return False


def _rewrite_json_dir(path: str, mapping: dict, dry_run: bool) -> bool:
    """把 JSON 里的 dir 字段从旧路径改到新路径（报告和 metadata_scan.json 都有）。"""
    if not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return False
    changed = False

    def fix(entry):
        nonlocal changed
        if not isinstance(entry, dict):
            return
        old = str(entry.get("dir") or "")
        if old in mapping:
            entry["dir"] = mapping[old]
            changed = True

    if isinstance(data, dict):
        fix(data)
        works = data.get("works")
        if isinstance(works, list):
            for work in works:
                fix(work)
        batches = data.get("batches")
        if isinstance(batches, list):
            for batch in batches:
                fix(batch)
    if not changed or dry_run:
        return changed
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def _sync_references(root: str, mapping: dict, moved_dirs, dry_run: bool) -> int:
    """迁移后同步所有引用旧路径的 JSON：会话报告 + 作品自己的 metadata_scan.json。"""
    changed = 0
    for work_dir in moved_dirs:
        if _rewrite_json_dir(os.path.join(work_dir, SCAN_NAME), mapping, dry_run):
            changed += 1
    scan_root = os.path.join(root, SCAN_DIR_NAME)
    if os.path.isdir(scan_root):
        for entry in os.scandir(scan_root):
            if not entry.is_dir():
                continue
            if _rewrite_json_dir(os.path.join(entry.path, "report.json"), mapping, dry_run):
                changed += 1
    return changed


def _classify(rel: str) -> str:
    """按相对路径判断来源：already / parked / hit / scan / download。"""
    parts = rel.split("/") if rel else []
    if not parts:
        return "download"
    if parts[0] == DUPLICATE_DIR_NAME:
        return "parked"
    if parts[0] == WORKS_DIR_NAME:
        return "already"
    if parts[0] != SCAN_DIR_NAME:
        return "download"
    if len(parts) > 2 and parts[2] == HIT_DIR_NAME:
        return "hit"
    return "scan"


def plan(root: str, target: str = WORKS_DIR_NAME) -> dict:
    """算出迁移计划，不碰磁盘。"""
    root = os.path.abspath(root)
    target = target or WORKS_DIR_NAME
    shelf = os.path.join(root, target)

    moves: List[dict] = []
    already: List[dict] = []
    skipped: List[dict] = []
    by_id: Dict[int, List[dict]] = {}

    for work_id, path, depth in iter_work_dirs(root):
        rel = _rel(path, root)
        kind = _classify(rel)
        entry = {
            "work_id": work_id,
            "src_rel": rel,
            "dir_name": os.path.basename(path),
            "depth": depth,
            "source": kind,
        }
        if kind == "hit":
            skipped.append({**entry, "reason": "命中作品副本，保持原位"})
            continue
        if kind == "parked":
            # 我们自己的归档目录：已经处理过的副本，别再参与规划和合并
            skipped.append({**entry, "reason": "已归档的重复副本"})
            continue
        dst_rel = f"{target}/{entry['dir_name']}"
        if kind == "already":
            already.append({**entry, "dst_rel": dst_rel})
            by_id.setdefault(work_id, []).append({**entry, "dst_rel": dst_rel, "keep": True})
            continue
        entry["dst_rel"] = dst_rel
        moves.append(entry)
        by_id.setdefault(work_id, []).append({**entry, "keep": False})

    # 同 id 多份目录：决定谁留在货架上，谁是待合并的副本
    groups = []
    for work_id, items in sorted(by_id.items()):
        if len(items) < 2:
            continue
        # 按"最全"降序：page_files 多的当主目录，页数少的当待合并副本
        ranked = sorted(items, key=lambda item: _rank(item, root), reverse=True)
        primary = ranked[0]
        extras = ranked[1:]
        groups.append({
            "work_id": work_id,
            "keep": primary,
            # 预演时必须拿主目录"现在的位置"比对；dst_rel 这时候还不存在
            "extras": [{**item, "extra_files": _missing_files(item, primary, root)} for item in extras],
        })

    # 目标已存在同名目录：不是同一 id 就是异常，单独列出来
    # 重复组的非主目录不能也搬过去 —— 它们和主目录同名，两个 move 会撞同一个目标。
    # 这些副本留在原处，需要时用 --merge 把主目录缺的文件补过去。
    extra_rels = {item["src_rel"] for group in groups for item in group["extras"]}
    moves = [move for move in moves if move["src_rel"] not in extra_rels]

    conflicts = []
    for move in moves:
        dst_abs = os.path.join(root, move["dst_rel"].replace("/", os.sep))
        if os.path.exists(dst_abs):
            conflicts.append({
                "src_rel": move["src_rel"],
                "dst_rel": move["dst_rel"],
                "reason": "目标已存在",
            })

    return {
        "root": root,
        "shelf": shelf,
        "target": target,
        "moves": moves,
        "already": already,
        "skipped": skipped,
        "duplicates": groups,
        "conflicts": conflicts,
        "summary": {
            "待迁移": len(moves),
            "已在货架": len(already),
            "不动": len(skipped),            "重复组": len(groups),
            "重复目录": sum(len(g["extras"]) for g in groups),
            "可合并文件": sum(len(e["extra_files"]) for g in groups for e in g["extras"]),
            "冲突": len(conflicts),
        },    }


def _rank(item: dict, root: str) -> tuple:
    """同一 id 谁当主目录：页文件多 > 有 scan 记录 > 有 info > 路径浅。"""
    path = os.path.join(root, item["src_rel"].replace("/", os.sep))
    page_files = 0
    has_scan = 0
    has_info = 0
    try:
        with os.scandir(path) as it:
            for entry in it:
                if not entry.is_file():
                    continue
                name = entry.name
                if name == "info.json":
                    has_info = 1
                elif name == "metadata_scan.json":
                    has_scan = 1
                elif library_index.PAGE_NAME_RE.match(name):
                    page_files += 1
    except OSError:
        pass
    return (page_files, has_scan, has_info, -item.get("depth", 99))


def _missing_files(extra: dict, primary: dict, root: str) -> List[str]:
    """副本里有、主目录里没有的文件名清单（只搬这些，绝不覆盖）。

    注意用主目录**当前**的 src_rel 比对：规划阶段 dst_rel 还没建出来，
    拿它去比会把副本所有文件都算成可合并。
    """
    src = os.path.join(root, extra["src_rel"].replace("/", os.sep))
    dst = os.path.join(root, str(primary.get("src_rel") or "").replace("/", os.sep))
    try:
        src_names = {entry.name for entry in os.scandir(src) if entry.is_file()}
    except OSError:
        return []
    try:
        dst_names = {entry.name for entry in os.scandir(dst) if entry.is_file()}
    except OSError:
        dst_names = set()
    return sorted(src_names - dst_names)


def _cleanup_empty(parent: str, root: str, stop_at: str = "") -> List[str]:
    """删掉迁移后变空的 batch_ 目录，但不越过扫描根目录，也不动会话目录本身。

    会话目录里可能已经没有作品了（都搬走了），但它是历史记录的载体；
    连它一起删掉的话，会话会从历史里消失，只能靠 repair_reports 重建。
    """
    removed = []
    guard = os.path.abspath(stop_at or root).rstrip(os.sep) + os.sep
    parent = os.path.abspath(parent)
    while (parent + os.sep).startswith(guard) and parent != os.path.abspath(stop_at or root):
        if not os.path.basename(parent).startswith("batch_"):
            break
        try:
            if os.listdir(parent):
                break
            os.rmdir(parent)
        except OSError:
            break
        removed.append(_rel(parent, root))
        parent = os.path.dirname(parent)
    return removed


def _merge_files(extra_rel: str, primary_rel: str, root: str, dry_run: bool) -> int:
    """把副本里主目录缺的文件搬过去，返回搬了几个。同名文件不动。"""
    src = os.path.join(root, extra_rel.replace("/", os.sep))
    dst = os.path.join(root, primary_rel.replace("/", os.sep))
    if not os.path.isdir(src) or not os.path.isdir(dst):
        return 0
    moved = 0
    for name in _missing_files({"src_rel": extra_rel}, {"src_rel": primary_rel}, root):
        try:
            if not dry_run:
                shutil.move(os.path.join(src, name), os.path.join(dst, name))
            moved += 1
        except OSError:
            pass
    return moved


DUPLICATE_DIR_NAME = "_重复副本"


def park_duplicates(plan_data: dict, root: str, dry_run: bool = True) -> dict:
    """把重复组的非主目录挪到 output/_重复副本/，让货架保持"一件作品一个目录"。

    为什么不直接删：这些副本里可能有主目录没有的页（合并只搬缺失文件），
    删掉就真没了。挪到一边既不占货架、也随时能回头看。
    """
    root = os.path.abspath(root)
    park_root = os.path.join(root, DUPLICATE_DIR_NAME)
    actions = []
    errors = []
    for group in plan_data.get("duplicates", []):
        for extra in group["extras"]:
            src = os.path.join(root, extra["src_rel"].replace("/", os.sep))
            if not os.path.isdir(src):
                continue
            dst = os.path.join(park_root, extra["dir_name"])
            suffix = 1
            while os.path.exists(dst):
                suffix += 1
                dst = os.path.join(park_root, f"{extra['dir_name']}_{suffix}")
            record = {"action": "park", "from": extra["src_rel"],
                      "to": _rel(dst, root), "work_id": group["work_id"]}
            if dry_run:
                actions.append({**record, "ok": True})
                continue
            try:
                os.makedirs(park_root, exist_ok=True)
                os.replace(src, dst)
                actions.append({**record, "ok": True})
                # 挪走后原来的批次目录可能空了，顺手清掉
                for removed in _cleanup_empty(
                    os.path.dirname(src), root, stop_at=os.path.join(root, SCAN_DIR_NAME)
                ):
                    actions.append({"action": "rmdir", "path": removed, "ok": True})
            except OSError as exc:
                errors.append({**record, "error": str(exc)})
    return {
        "actions": actions,
        "errors": errors,
        "parked": sum(1 for item in actions if item["action"] == "park"),
    }


def repair_reports(root: str, dry_run: bool = True) -> dict:
    """给没有 report.json 的会话重建一份报告。

    扫描进程被强杀时整批都没写报告：会话从历史里消失，里面的作品也会被
    下一次扫描重新下载。作品目录里现在有 origin（会话/批次）和 metadata_scan.json，
    足够把报告补回来，并标记 synthesized 以免被误当成原始记录。
    """
    root = os.path.abspath(root)
    scan_root = os.path.join(root, SCAN_DIR_NAME)
    if not os.path.isdir(scan_root):
        return {"created": [], "skipped": []}

    # 直接遍历作品目录而不是查索引：同一 id 可能有多份目录，索引只留最全的一份，
    # 但每份目录的 info.json 里都可能带着自己的会话来源
    by_session = {}
    for work_id, work_dir, _depth in library_index.iter_work_dirs(root):
        info = {}
        try:
            with open(os.path.join(work_dir, "info.json"), encoding="utf-8") as handle:
                info = json.load(handle)
        except (OSError, ValueError):
            info = {}
        origin = info.get("origin") if isinstance(info.get("origin"), dict) else {}
        session = str(origin.get("session") or "")
        if not session:
            continue
        rel = normalize_rel(os.path.relpath(work_dir, root))
        by_session.setdefault(session, []).append({
            "id": work_id,
            "dir": rel,
            "batch": str(origin.get("batch") or ""),
            "title": str(info.get("title") or ""),
            "has_metadata": os.path.isfile(os.path.join(work_dir, SCAN_NAME)),
        })

    created = []
    skipped = []
    for session, entries in by_session.items():
        # 会话名来自 info.json 的 origin，必须是单个目录名，别让它跑出扫描根目录
        if not session or session in (".", "..") or "/" in session or "\\" in session:
            continue
        session_dir = os.path.join(scan_root, session)
        report_path = os.path.join(session_dir, "report.json")
        if os.path.isfile(report_path):
            skipped.append(session)
            continue
        records = []
        hits = 0
        for entry in entries:
            record = {
                "id": entry["id"],
                "title": entry.get("title") or "",
                "dir": entry["dir"],
                "batch": entry.get("batch") or "",
                "has_metadata": bool(entry.get("has_metadata")),
            }
            if record["has_metadata"]:
                hits += 1
            records.append(record)
        payload = {
            "session": session,
            "synthesized": True,
            "synthesized_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()),
            "note": "原报告缺失（进程可能被中断），按作品目录里的 origin 与扫描记录重建",
            "works": records,
            "stats": {"inspected": len(records), "hits": hits},
        }
        if dry_run:
            created.append(session)
            continue
        try:
            os.makedirs(session_dir, exist_ok=True)
            with open(report_path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
            created.append(session)
        except OSError:
            pass
    return {"created": created, "skipped": skipped}


def apply(plan_data: dict, dry_run: bool = True, merge: bool = False,
          park: bool = False) -> dict:
    """按计划执行。dry_run=True 时只返回会做什么，不动磁盘。"""
    root = plan_data["root"]
    shelf = plan_data["shelf"]
    actions: List[dict] = []
    errors: List[dict] = []

    if not dry_run:
        os.makedirs(shelf, exist_ok=True)

    # 1) 把作品搬到货架
    mapping = {}          # 旧相对路径 -> 新相对路径
    moved_dirs = []
    stamped = 0
    for move in plan_data["moves"]:
        src = os.path.join(root, move["src_rel"].replace("/", os.sep))
        dst = os.path.join(root, move["dst_rel"].replace("/", os.sep))
        record = {"action": "move", "from": move["src_rel"], "to": move["dst_rel"],
                  "work_id": move["work_id"]}
        # 搬之前先把来源写进 info.json：路径一变，会话/批次/命中这几项就查不出来了
        if _stamp_origin(src, move["src_rel"], dry_run):
            stamped += 1
        if dry_run:
            mapping[move["src_rel"]] = move["dst_rel"]
            actions.append({**record, "ok": True})
            continue
        try:
            if os.path.exists(dst):
                errors.append({**record, "error": "目标已存在"})
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                os.replace(src, dst)          # 同盘重命名，5 GB 也是瞬间
            except OSError:
                shutil.move(src, dst)          # 跨盘才走复制
            mapping[move["src_rel"]] = move["dst_rel"]
            moved_dirs.append(dst)
            actions.append({**record, "ok": True})
        except OSError as exc:
            errors.append({**record, "error": str(exc)})

    # 2) 合并重复副本（可选）
    if merge:
        for group in plan_data["duplicates"]:
            keep = group["keep"]
            primary_rel = keep.get("dst_rel") or keep["src_rel"]
            for extra in group["extras"]:
                extra_rel = extra["src_rel"]
                if extra_rel == primary_rel:
                    continue
                moved = _merge_files(extra_rel, primary_rel, root, dry_run)
                actions.append({
                    "action": "merge", "from": extra_rel, "to": primary_rel,
                    "work_id": group["work_id"], "files": moved, "ok": True,
                })

    # 3) 把重复副本挪走（可选）
    parked = 0
    if park:
        park_result = park_duplicates(plan_data, root, dry_run)
        actions.extend(park_result["actions"])
        errors.extend(park_result["errors"])
        parked = park_result["parked"]

    # 4) 同步所有还指着旧路径的 JSON（会话报告里的 dir、作品自己的 metadata_scan.json）
    synced = _sync_references(root, mapping, moved_dirs, dry_run) if mapping else 0

    # 5) 清理迁移后变空的批次/会话目录
    if not dry_run:
        scan_root = os.path.join(root, SCAN_DIR_NAME)
        for move in plan_data["moves"]:
            parent = os.path.dirname(os.path.join(root, move["src_rel"].replace("/", os.sep)))
            for removed in _cleanup_empty(parent, root, stop_at=scan_root):
                actions.append({"action": "rmdir", "path": removed, "ok": True})

    result = {
        "dry_run": dry_run,
        "merge": merge,
        "park": park,
        "actions": actions,
        "errors": errors,
        "moved": sum(1 for item in actions if item["action"] == "move"),
        "merged_files": sum(item.get("files", 0) for item in actions if item["action"] == "merge"),
        "removed_dirs": sum(1 for item in actions if item["action"] == "rmdir"),
        "parked": parked,
        "stamped": stamped,
        "synced_json": synced,
    }

    if not dry_run:
        result["manifest"] = _write_manifest(root, result)
    return result


def _write_manifest(root: str, result: dict) -> str:
    """把这次迁移写进作品货架下的记录文件，出问题能照着往回搬。"""
    shelf = os.path.join(root, WORKS_DIR_NAME)
    try:
        os.makedirs(shelf, exist_ok=True)
        name = f"{MANIFEST_PREFIX}{time.strftime('%Y%m%d-%H%M%S')}.json"
        path = os.path.join(shelf, name)
        payload = {
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime()),
            "root": root,
            "moved": result["moved"],
            "merged_files": result["merged_files"],
            "actions": result["actions"],
            "errors": result["errors"],
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        return path
    except OSError:
        return ""


def verify(root: str) -> dict:
    """迁移后自检：索引里的作品数应与迁移前一致，且不应再有散落作品。"""
    idx = library_index.LibraryIndex(root)
    try:
        idx.refresh(force=True)
        stats = idx.summary()
        scattered = []
        for work_id, path, _depth in iter_work_dirs(root):
            rel = _rel(path, root)
            if _classify(rel) in ("scan",):
                scattered.append({"work_id": work_id, "dir_rel": rel})
    finally:
        idx.close()
    return {"works": stats["works"], "pages": stats["pages"], "dupes": stats["dupes"],
            "scattered": scattered}


# ---------------------------------------------------------------------------
# 命令行
# ---------------------------------------------------------------------------

def _main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="作品目录布局迁移（默认只看不动）")
    parser.add_argument("--root", default="output", help="输出目录（默认 output）")
    parser.add_argument("--plan", action="store_true", help="打印计划（默认行为）")
    parser.add_argument("--apply", action="store_true", help="真的执行迁移")
    parser.add_argument("--merge", action="store_true", help="顺带合并同 id 重复副本里的文件")
    parser.add_argument("--park", action="store_true",
                        help="把重复组的非主目录挪到 _重复副本/（不删数据）")
    parser.add_argument("--repair-reports", action="store_true",
                        help="给缺 report.json 的会话按作品 origin 重建报告")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    parser.add_argument("--verify", action="store_true", help="迁移后自检")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"目录不存在：{root}")
        return 2

    plan_data = plan(root)
    dry_run = not args.apply

    if args.json and not args.apply:
        print(json.dumps({
            "summary": plan_data["summary"],
            "moves": plan_data["moves"][:20],
            "duplicates": plan_data["duplicates"],
            "conflicts": plan_data["conflicts"],
        }, ensure_ascii=False, indent=2))
        return 0

    print(f"根目录：{root}")
    for key, value in plan_data["summary"].items():
        print(f"  {key:>10}: {value}")

    if plan_data["moves"]:
        print("\n迁移示例（前 10 条）：")
        for move in plan_data["moves"][:10]:
            print(f"  {move['src_rel']}\n    -> {move['dst_rel']}")
    if plan_data["duplicates"]:
        print("\n重复组示例（迁移后会落到同一个货架路径）：")
        for group in plan_data["duplicates"][:5]:
            keep = group["keep"]
            print(f"  id {group['work_id']}  保留 {keep['src_rel']}")
            print(f"        -> {keep.get('dst_rel')}")
            for extra in group["extras"][:3]:
                print(f"      副本 {extra['src_rel']}（可合并 {len(extra['extra_files'])} 个文件）")
    if plan_data["conflicts"]:
        print("\n冲突：")
        for conflict in plan_data["conflicts"][:5]:
            print(f"  {conflict['src_rel']} -> {conflict['dst_rel']}：{conflict['reason']}")

    if dry_run:
        print("\n这是计划，磁盘没有改动。加 --apply 执行。")
        return 0

    print("\n开始执行……")
    result = apply(plan_data, dry_run=False, merge=args.merge, park=args.park)
    print(f"  移动 {result['moved']} 个目录，合并 {result['merged_files']} 个文件，"
          f"挪走副本 {result['parked']} 个，清理 {result['removed_dirs']} 个空目录，"
          f"错误 {len(result['errors'])} 条")
    if result.get("manifest"):
        print(f"  迁移记录：{result['manifest']}")
    for error in result["errors"][:10]:
        print(f"  错误：{error}")

    if args.repair_reports:
        repaired = repair_reports(root, dry_run=False)
        if repaired["created"]:
            print(f"\n重建报告：{', '.join(repaired['created'])}")
        else:
            print("\n重建报告：没有缺失报告.json 的会话")

    if args.verify:
        check = verify(root)
        print(f"\n自检：作品 {check['works']} 个，页文件 {check['pages']} 个，"
              f"副本 {check['dupes']} 个，散落 {len(check['scattered'])} 个")
        for item in check["scattered"][:5]:
            print(f"  散落：{item['dir_rel']}")
    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    sys.exit(_main())
