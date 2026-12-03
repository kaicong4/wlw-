# -*- coding: utf-8 -*-
"""
repository.py —— 统一数据访问层（远程 MySQL 优先 + 本地 SQLite 兜底）
《物联网信息安全技术》课程设计 · 四层联动门禁系统

用户卡片、角色权限、有效期与审计记录全部存在远程 MySQL 的 wlw 库中。
四层核心通过本模块读数据，界面保存后立即作用于 L1 与 L4 的判定。

设计要点：
  1. 启动时连远程 MySQL（连接参数见 db_config.py），自动建表，空库时用原有 cards.json /
     policies.json 作为种子导入（保证 TC01~TC08 结果不变）；
  2. 远程库不可达时自动回退 data/wlw_local.db，功能等价，界面显式标注数据源；
  3. 内存缓存 + 写穿透，界面保存后立即生效，且不产生每次刷卡的远程往返；
  4. 恢复后可一键重连，回退期间的数据全量回迁到 MySQL。

表：
  cards(uid, owner, role, seed, status, valid_from, valid_until,
        doors, hour_start, hour_end, min_trust, updated_at)
  policies(role, doors, allow_start, allow_end, min_trust, updated_at)
  access_logs(id, ts, uid, door_id, decision, trust_after, blocked_by, reason, source)

依赖：pymysql；缺失或未授权时用标准库 sqlite3。
"""
import json
import os
import sqlite3
import threading
import time
import uuid
from datetime import date, datetime

import config
import db_config

_LOCK = threading.RLock()
_MODE = "init"                 # init / mysql / sqlite
_ERROR = ""
_INITED = False
_CACHE = {"cards": {}, "policies": {}}
_LOCAL_DB = os.path.join(config.DATA_DIR, "wlw_local.db")

DEFAULT_VALID_FROM = "2020-01-01"
DEFAULT_VALID_UNTIL = "2035-12-31"


# ---------------------------------------------------------------- SQL 定义
# 统一用 ? 占位符，MySQL 后端在 _adapt() 中换成 %s。

_DDL = {
    "mysql": [
        """CREATE TABLE IF NOT EXISTS cards (
               uid VARCHAR(64) NOT NULL PRIMARY KEY,
               owner VARCHAR(64) NOT NULL, role VARCHAR(32) NOT NULL,
               seed VARCHAR(64) NOT NULL,
               status VARCHAR(16) NOT NULL DEFAULT 'active',
               valid_from VARCHAR(10) NOT NULL DEFAULT '2020-01-01',
               valid_until VARCHAR(10) NOT NULL DEFAULT '2035-12-31',
               doors TEXT, hour_start INT NULL, hour_end INT NULL,
               min_trust DOUBLE NULL, updated_at VARCHAR(32) NOT NULL
           ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        """CREATE TABLE IF NOT EXISTS policies (
               role VARCHAR(32) NOT NULL PRIMARY KEY,
               doors TEXT NOT NULL, allow_start INT NOT NULL,
               allow_end INT NOT NULL, min_trust DOUBLE NOT NULL,
               updated_at VARCHAR(32) NOT NULL
           ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        """CREATE TABLE IF NOT EXISTS access_logs (
               id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
               ts VARCHAR(32), uid VARCHAR(64), door_id VARCHAR(32),
               decision VARCHAR(16), trust_after DOUBLE,
               blocked_by VARCHAR(16), reason TEXT, source VARCHAR(16),
               KEY idx_ts (ts)
           ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
    ],
    "sqlite": [
        """CREATE TABLE IF NOT EXISTS cards (
               uid TEXT PRIMARY KEY, owner TEXT NOT NULL, role TEXT NOT NULL,
               seed TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
               valid_from TEXT NOT NULL DEFAULT '2020-01-01',
               valid_until TEXT NOT NULL DEFAULT '2035-12-31',
               doors TEXT, hour_start INTEGER, hour_end INTEGER,
               min_trust REAL, updated_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS policies (
               role TEXT PRIMARY KEY, doors TEXT NOT NULL,
               allow_start INTEGER NOT NULL, allow_end INTEGER NOT NULL,
               min_trust REAL NOT NULL, updated_at TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS access_logs (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               ts TEXT, uid TEXT, door_id TEXT, decision TEXT,
               trust_after REAL, blocked_by TEXT, reason TEXT, source TEXT)""",
    ],
}

SQL = {
    "count_cards": "SELECT COUNT(*) AS n FROM cards",
    "count_policies": "SELECT COUNT(*) AS n FROM policies",
    "all_cards": "SELECT * FROM cards ORDER BY uid",
    "all_policies": "SELECT * FROM policies ORDER BY role",
    "replace_card": (
        "REPLACE INTO cards (uid,owner,role,seed,status,valid_from,valid_until,"
        "doors,hour_start,hour_end,min_trust,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"),
    "replace_policy": (
        "REPLACE INTO policies (role,doors,allow_start,allow_end,min_trust,updated_at) "
        "VALUES (?,?,?,?,?,?)"),
    "delete_card": "DELETE FROM cards WHERE uid=?",
    "delete_policy": "DELETE FROM policies WHERE role=?",
    "insert_log": (
        "INSERT INTO access_logs (ts,uid,door_id,decision,trust_after,"
        "blocked_by,reason,source) VALUES (?,?,?,?,?,?,?,?)"),
    "recent_log": "SELECT * FROM access_logs ORDER BY id DESC LIMIT ?",
}


def _adapt(sql, backend):
    return sql if backend == "sqlite" else sql.replace("?", "%s")


# ---------------------------------------------------------------- 底层执行

def _mysql_conn():
    import pymysql
    return pymysql.connect(
        host=db_config.MYSQL_HOST, port=db_config.MYSQL_PORT,
        user=db_config.MYSQL_USER, password=db_config.MYSQL_PASSWORD,
        database=db_config.MYSQL_DATABASE, charset=db_config.MYSQL_CHARSET,
        connect_timeout=db_config.CONNECT_TIMEOUT,
        read_timeout=db_config.READ_TIMEOUT,
        write_timeout=db_config.WRITE_TIMEOUT,
        cursorclass=pymysql.cursors.DictCursor, autocommit=True,
    )


def _mysql_run(sql, params=(), fetch=False):
    last = None
    for attempt in range(2):
        try:
            conn = _mysql_conn()
            try:
                with conn.cursor() as cur:
                    cur.execute(_adapt(sql, "mysql"), params)
                    return [dict(r) for r in cur.fetchall()] if fetch else []
            finally:
                conn.close()
        except Exception as e:
            last = e
            if attempt == 0:
                time.sleep(0.25)   # 远程网络抖动：重试一次再考虑降级
    raise last


def _sqlite_run(sql, params=(), fetch=False):
    os.makedirs(config.DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(_LOCAL_DB, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(_adapt(sql, "sqlite"), params)
        rows = [dict(r) for r in cur.fetchall()] if fetch else []
        conn.commit()
        return rows
    finally:
        conn.close()


def _run(sql, params=(), fetch=False, backend=None):
    """在指定（或当前）后端执行；当前为 MySQL 且失败时自动降级到 SQLite。"""
    global _MODE, _ERROR
    with _LOCK:
        bk = backend or _MODE
        if bk == "init":
            bk = "sqlite"
        if bk == "mysql":
            try:
                return _mysql_run(sql, params, fetch)
            except Exception as e:
                _ERROR = "%s: %s" % (type(e).__name__, e)
                _MODE = "sqlite"
        return _sqlite_run(sql, params, fetch)


# ---------------------------------------------------------------- 规范化工具

def _ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _to_str(v):
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v)


def _as_list(v):
    if not v:
        return []
    if isinstance(v, (list, tuple)):
        return [str(x).strip() for x in v if str(x).strip()]
    try:
        out = json.loads(v)
        return [str(x).strip() for x in out if str(x).strip()] if isinstance(out, list) else []
    except (ValueError, TypeError):
        return [x.strip() for x in str(v).split(",") if x.strip()]


def _num(v):
    if v is None or v == "":
        return None
    try:
        return int(v)
    except (ValueError, TypeError):
        return None


def _float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


def new_seed():
    """生成 8 字节十六进制卡片种子（与原有 cards.json 格式一致）。"""
    return uuid.uuid4().hex[:8].upper()


def _norm_card(r):
    return {
        "uid": str(r.get("uid", "")),
        "owner": str(r.get("owner", "")),
        "role": str(r.get("role", "student")),
        "seed": str(r.get("seed", "")),
        "status": str(r.get("status", "active")),
        "valid_from": _to_str(r.get("valid_from")) or DEFAULT_VALID_FROM,
        "valid_until": _to_str(r.get("valid_until")) or DEFAULT_VALID_UNTIL,
        "doors": _as_list(r.get("doors")),
        "hour_start": _num(r.get("hour_start")),
        "hour_end": _num(r.get("hour_end")),
        "min_trust": _float(r.get("min_trust")),
        "updated_at": _to_str(r.get("updated_at")) or "",
    }


def _norm_policy(r):
    lo = _num(r.get("allow_start"))
    hi = _num(r.get("allow_end"))
    return {
        "role": str(r.get("role", "")),
        "doors": _as_list(r.get("doors")),
        "allow_hours": [0 if lo is None else lo, 23 if hi is None else hi],
        "min_trust": 0.55 if _float(r.get("min_trust")) is None else _float(r.get("min_trust")),
        "updated_at": _to_str(r.get("updated_at")) or "",
    }


def _card_params(c):
    return (c["uid"], c["owner"], c["role"], c["seed"], c["status"],
            c["valid_from"], c["valid_until"],
            json.dumps(c["doors"], ensure_ascii=False) if c["doors"] else None,
            c["hour_start"], c["hour_end"], c["min_trust"], _ts())


def _policy_params(p):
    lo, hi = p["allow_hours"]
    return (p["role"], json.dumps(p["doors"], ensure_ascii=False),
            int(lo), int(hi), float(p["min_trust"]), _ts())


# ---------------------------------------------------------------- 种子与初始化

def _seed_rows():
    """用原有 JSON 演示数据作初始内容，保证 TC01~TC08 结果不变。"""
    with open(config.CARD_DB, "r", encoding="utf-8") as f:
        raw_cards = json.load(f)["cards"]
    with open(config.POLICY_DB, "r", encoding="utf-8") as f:
        raw_policies = json.load(f)["policies"]
    cards = [dict(uid=c["uid"], owner=c["owner"], role=c["role"],
                  seed=c["seed"], status=c["status"],
                  valid_from=DEFAULT_VALID_FROM, valid_until=DEFAULT_VALID_UNTIL,
                  doors=[], hour_start=None, hour_end=None, min_trust=None,
                  updated_at="") for c in raw_cards]
    policies = [dict(role=p["role"], doors=list(p["doors"]),
                     allow_hours=list(p["allow_hours"]),
                     min_trust=float(p["min_trust"]), updated_at="")
                for p in raw_policies]
    return cards, policies


def _prepare(backend):
    # 这里必须走强制后端：若借用 _run 的自动降级，连接失败会被静默吞掉，
    # 导致 init() 误判远程库可用。失败应由 init() 捕获并切换到本地库。
    runner = _mysql_run if backend == "mysql" else _sqlite_run
    for ddl in _DDL[backend]:
        runner(ddl)
    cards, policies = _seed_rows()
    if not runner(SQL["count_cards"], fetch=True)[0]["n"]:
        for c in cards:
            runner(SQL["replace_card"], _card_params(c))
    if not runner(SQL["count_policies"], fetch=True)[0]["n"]:
        for p in policies:
            runner(SQL["replace_policy"], _policy_params(p))


def _reload_cache():
    _CACHE["cards"] = {r["uid"]: _norm_card(r)
                       for r in _run(SQL["all_cards"], fetch=True)}
    _CACHE["policies"] = {r["role"]: _norm_policy(r)
                          for r in _run(SQL["all_policies"], fetch=True)}


def _ensure():
    if not _INITED:
        init()


def init(force=False):
    """优先远程 MySQL，失败回退本地 SQLite；本地库始终准备着。"""
    global _MODE, _ERROR, _INITED
    with _LOCK:
        if _INITED and not force:
            return status()
        _INITED = True
        _ERROR = ""
        try:
            _prepare("sqlite")
        except Exception as e:
            _ERROR = "本地库初始化失败: %s: %s" % (type(e).__name__, e)
        try:
            _prepare("mysql")
            _MODE = "mysql"
            _ERROR = ""
        except Exception as e:
            _MODE = "sqlite"
            _ERROR = "%s: %s" % (type(e).__name__, e)
        _reload_cache()
        return status()


def status():
    """界面用的数据源状态（不含密码）。"""
    _ensure()
    with _LOCK:
        return {
            "mode": _MODE, "remote": _MODE == "mysql",
            "host": "%s:%d" % (db_config.MYSQL_HOST, db_config.MYSQL_PORT),
            "database": db_config.MYSQL_DATABASE, "user": db_config.MYSQL_USER,
            "local_db": os.path.basename(_LOCAL_DB),
            "cards": len(_CACHE["cards"]), "policies": len(_CACHE["policies"]),
            "error": _ERROR,
        }


def retry_mysql():
    """一键重连远程库，并把内存缓存全量回迁，保证回退期间的数据不丢。"""
    global _MODE, _ERROR
    with _LOCK:
        try:
            for ddl in _DDL["mysql"]:
                _mysql_run(ddl)
            for c in _CACHE["cards"].values():
                _mysql_run(SQL["replace_card"], _card_params(c))
            for p in _CACHE["policies"].values():
                _mysql_run(SQL["replace_policy"], _policy_params(p))
            _MODE = "mysql"
            _ERROR = ""
            _reload_cache()
        except Exception as e:
            _MODE = "sqlite"
            _ERROR = "%s: %s" % (type(e).__name__, e)
        return status()


def reload():
    """从当前后端重新拉取全量数据到缓存。"""
    _ensure()
    with _LOCK:
        _reload_cache()
        return status()


# ---------------------------------------------------------------- 对外 CRUD

def all_cards():
    _ensure()
    with _LOCK:
        return {k: dict(v) for k, v in _CACHE["cards"].items()}


def all_policies():
    _ensure()
    with _LOCK:
        return {k: dict(v) for k, v in _CACHE["policies"].items()}


def card(uid):
    return all_cards().get(uid)


def policy(role):
    return all_policies().get(role)


def save_card(rec):
    """新增或更新一张卡片。缺字段时用默认值补齐，返回规范化后的记录。"""
    _ensure()
    base = {"uid": "", "owner": "", "role": "student", "seed": new_seed(),
            "status": "active", "valid_from": DEFAULT_VALID_FROM,
            "valid_until": DEFAULT_VALID_UNTIL, "doors": [],
            "hour_start": None, "hour_end": None, "min_trust": None,
            "updated_at": ""}
    base.update({k: v for k, v in (rec or {}).items() if v is not None})
    c = {
        "uid": str(base["uid"]).strip(),
        "owner": str(base["owner"]).strip(),
        "role": str(base["role"]).strip() or "student",
        "seed": str(base["seed"]).strip() or new_seed(),
        "status": str(base["status"]).strip() or "active",
        "valid_from": str(base["valid_from"]).strip() or DEFAULT_VALID_FROM,
        "valid_until": str(base["valid_until"]).strip() or DEFAULT_VALID_UNTIL,
        "doors": _as_list(base["doors"]),
        "hour_start": _num(base["hour_start"]),
        "hour_end": _num(base["hour_end"]),
        "min_trust": _float(base["min_trust"]),
        "updated_at": _ts(),
    }
    if not c["uid"]:
        raise ValueError("卡号不能为空")
    with _LOCK:
        _run(SQL["replace_card"], _card_params(c))
        _CACHE["cards"][c["uid"]] = c
    return dict(c)


def delete_card(uid):
    _ensure()
    with _LOCK:
        _run(SQL["delete_card"], (uid,))
        _CACHE["cards"].pop(uid, None)


def save_policy(rec):
    """新增或更新一条角色权限策略。"""
    _ensure()
    p = {
        "role": str((rec or {}).get("role", "")).strip(),
        "doors": _as_list((rec or {}).get("doors")),
        "allow_hours": list((rec or {}).get("allow_hours") or [0, 23]),
        "min_trust": _float((rec or {}).get("min_trust")),
        "updated_at": _ts(),
    }
    if not p["role"]:
        raise ValueError("角色名不能为空")
    if p["min_trust"] is None:
        p["min_trust"] = config.TRUST_THRESHOLD
    lo, hi = int(p["allow_hours"][0]), int(p["allow_hours"][-1])
    p["allow_hours"] = [lo, hi]
    with _LOCK:
        _run(SQL["replace_policy"], _policy_params(p))
        _CACHE["policies"][p["role"]] = p
    return dict(p)


def delete_policy(role):
    _ensure()
    with _LOCK:
        _run(SQL["delete_policy"], (role,))
        _CACHE["policies"].pop(role, None)


def log_access(record, source="demo"):
    """一次真实刷卡的结果同步写库；失败静默，绝不影响门禁判定。"""
    try:
        _ensure()
        l4 = record.get("l4") or {}
        l3 = record.get("l3") or {}
        reason = l4.get("reason") or ""
        blocked = "L4"
        for key, layer in (("L3检测到", "L3"), ("L2双向", "L2"),
                           ("L1认证", "L1"), ("L4授权", "L4"),
                           ("卡片已注销", "L4"), ("L3信任值", "L3")):
            if key in reason:
                blocked = layer
                break
        _run(SQL["insert_log"], (
            _ts(), record.get("uid", ""), record.get("door_id", ""),
            l4.get("decision", ""), _float(l3.get("trust_after")) or 0.0,
            blocked, reason, source,
        ))
    except Exception:
        pass


def recent_access(limit=20):
    try:
        _ensure()
        rows = _run(SQL["recent_log"], (int(limit),), fetch=True)
        return [{"ts": _to_str(r.get("ts")) or "", "uid": r.get("uid", ""),
                 "door_id": r.get("door_id", ""), "decision": r.get("decision", ""),
                 "trust": _float(r.get("trust_after")),
                 "blocked_by": r.get("blocked_by", ""),
                 "reason": r.get("reason", ""), "source": r.get("source", "")}
                for r in rows]
    except Exception:
        return []


if __name__ == "__main__":
    print(json.dumps(init(force=True), ensure_ascii=False, indent=2))
    print("cards:", len(all_cards()), "policies:", len(all_policies()))
