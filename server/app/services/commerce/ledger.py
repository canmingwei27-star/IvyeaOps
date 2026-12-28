"""预览冻结在服务端。事务只包状态变更，不跨网络。"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3

from app.core import mysql_store
import time
from contextlib import closing, contextmanager

from app.core.config import settings
from app.core.errors import ServiceError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS orders(
  id TEXT PRIMARY KEY, kind TEXT, scope TEXT, actor TEXT, subject TEXT,
  status TEXT, created REAL, expires REAL, updated REAL, payload TEXT,
  receipt TEXT DEFAULT '{}', follow_at REAL DEFAULT 0, checks INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS by_scope ON orders(kind,scope,created);
CREATE INDEX IF NOT EXISTS by_subject ON orders(kind,subject,status);
CREATE INDEX IF NOT EXISTS by_due ON orders(follow_at);
CREATE TABLE IF NOT EXISTS circuits(
  channel TEXT, sid TEXT, errors INTEGER, blocked REAL, reason TEXT, updated REAL, PRIMARY KEY(channel,sid)
);
CREATE TABLE IF NOT EXISTS assets(
  digest TEXT PRIMARY KEY, source TEXT, sha TEXT, expires REAL, owner TEXT
);
"""


def _path():
    return settings.data_dir / "commerce.sqlite3"


_MYSQL_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS orders (
        `id` VARCHAR(191) NOT NULL,
        `kind` VARCHAR(191),
        `scope` VARCHAR(191),
        `actor` LONGTEXT,
        `subject` VARCHAR(191),
        `status` VARCHAR(191),
        `created` DOUBLE,
        `expires` DOUBLE,
        `updated` DOUBLE,
        `payload` LONGTEXT,
        `receipt` LONGTEXT DEFAULT ('{}'),
        `follow_at` DOUBLE DEFAULT 0,
        `checks` BIGINT DEFAULT 0,
        PRIMARY KEY (id),
        INDEX by_due (follow_at),
        INDEX by_subject (kind, subject, status),
        INDEX by_scope (kind, scope, created)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS circuits (
        `channel` VARCHAR(191) NOT NULL,
        `sid` VARCHAR(191) NOT NULL,
        `errors` BIGINT,
        `blocked` DOUBLE,
        `reason` LONGTEXT,
        `updated` DOUBLE,
        PRIMARY KEY (channel, sid)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS assets (
        `digest` VARCHAR(191) NOT NULL,
        `source` LONGTEXT,
        `sha` LONGTEXT,
        `expires` DOUBLE,
        `owner` LONGTEXT,
        PRIMARY KEY (digest)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_watch (
        `sid` VARCHAR(191) NOT NULL,
        `active` BIGINT,
        `permitted` BIGINT,
        `locks` LONGTEXT,
        `since` LONGTEXT,
        `error` LONGTEXT,
        `synced` DOUBLE DEFAULT 0,
        `promo` BIGINT DEFAULT 1,
        `last_try` DOUBLE DEFAULT 0,
        PRIMARY KEY (sid)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_observed (
        `sid` VARCHAR(191) NOT NULL,
        `day` VARCHAR(191) NOT NULL,
        `run` LONGTEXT,
        PRIMARY KEY (sid, day)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_reports (
        `sid` VARCHAR(191) NOT NULL,
        `day` VARCHAR(191) NOT NULL,
        `totals` LONGTEXT,
        `stats` LONGTEXT,
        PRIMARY KEY (sid, day)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_actions (
        `id` VARCHAR(191) NOT NULL,
        `sid` VARCHAR(191),
        `day` VARCHAR(191),
        `rule` LONGTEXT,
        `entity` LONGTEXT,
        `target` DOUBLE,
        `actor` LONGTEXT,
        `verified` BIGINT DEFAULT 0,
        `rolled` BIGINT DEFAULT 0,
        PRIMARY KEY (id),
        INDEX by_ad_day (sid, day)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_reviews (
        `id` VARCHAR(191) NOT NULL,
        `sid` LONGTEXT,
        `rule` LONGTEXT,
        `day` LONGTEXT,
        `score` LONGTEXT,
        PRIMARY KEY (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_reserved (
        `id` VARCHAR(191) NOT NULL,
        `sid` LONGTEXT,
        `day` LONGTEXT,
        `cents` BIGINT,
        `entity` LONGTEXT,
        PRIMARY KEY (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_state (
        `sid` VARCHAR(191) NOT NULL,
        `rule` VARCHAR(191) NOT NULL,
        `tier` LONGTEXT,
        PRIMARY KEY (sid, rule)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS ad_changes (
        `sid` LONGTEXT,
        `rule` LONGTEXT,
        `tier` LONGTEXT,
        `ts` DOUBLE,
        `reason` LONGTEXT
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS staff_checks (
        `day` VARCHAR(191) NOT NULL,
        `role` VARCHAR(191) NOT NULL,
        `pid` VARCHAR(191) NOT NULL,
        `checked` DOUBLE,
        `summary` LONGTEXT,
        `notes` LONGTEXT,
        PRIMARY KEY (day, role, pid)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
    """CREATE TABLE IF NOT EXISTS staff_schedule (
        `id` BIGINT NOT NULL,
        `enabled` BIGINT,
        PRIMARY KEY (id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin""",
)


@contextmanager
def db(write=False):
    if mysql_store.enabled():
        mysql_store.ensure_schema(_MYSQL_SCHEMA)
        with mysql_store.module_transaction("commerce" if write else "") as connection:
            yield connection
        return
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(path), timeout=10)) as conn, conn:
        conn.row_factory = sqlite3.Row
        if not conn.execute("PRAGMA user_version").fetchone()[0]:
            conn.executescript(_SCHEMA + "PRAGMA user_version=1;")
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn


def dump(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()


def unpack(row):
    if not row:
        raise ServiceError(404, "没有这张工单")
    data = dict(row)
    for k in ("payload", "receipt"):
        data[k] = json.loads(data[k])
    if data["status"] == "preview" and data["expires"] < time.time():
        data["status"] = "expired"
    return data


def get(oid, kind, scope):
    with db() as c:
        return unpack(c.execute("SELECT * FROM orders WHERE id=? AND kind=? AND scope=?", (oid, kind, scope)).fetchone())


def recent(kind, scope, limit=8):
    with db() as c:
        rows = c.execute("SELECT * FROM orders WHERE kind=? AND scope=? ORDER BY created DESC LIMIT ?",
                         (kind, scope, limit)).fetchall()
    return [unpack(r) for r in rows]


def save(kind, scope, actor, subject, payload, ready, *, ttl=900):
    now = time.time()
    oid = "co_" + secrets.token_hex(12)
    with db(True) as c:
        # 同一对象第二次预览，上一份待确认失效。其他活动或其他 SKU 各自独立。
        c.execute("UPDATE orders SET status='superseded',updated=? WHERE kind=? AND subject=? AND status='preview'",
                  (now, kind, subject))
        c.execute("INSERT INTO orders(id,kind,scope,actor,subject,status,created,expires,updated,payload) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (oid, kind, scope, actor, subject, "preview" if ready else "blocked",
                   now, now + ttl, now, dump(payload)))
    return get(oid, kind, scope)


def claim(oid, kind, scope, actor, confirmation, *, guard=None):
    now = time.time()
    with db(True) as c:
        order = unpack(c.execute("SELECT * FROM orders WHERE id=? AND kind=? AND scope=?", (oid, kind, scope)).fetchone())
        if order["actor"] != actor or not actor:
            raise ServiceError(403, "请由预览人本人确认")
        if not confirmation or confirmation != order["payload"]["confirm_text"]:
            raise ServiceError(400, "请输入本次预览显示的确认文字")
        if order["status"] != "preview":
            raise ServiceError(409, "工单已处理、已过期或校验未通过，请先查回执")
        if guard:
            guard(c, order)
        conflict = c.execute("SELECT id FROM orders WHERE kind=? AND subject=? "
                             "AND status IN ('sending','queued','uncertain','accepted','processing','partial','paused') AND id<>?",
                             (kind, order["subject"], oid)).fetchone()
        if conflict:
            raise ServiceError(409, "相同对象还有未核对的操作，请先回查原工单")
        c.execute("UPDATE orders SET status='sending',updated=? WHERE id=?", (now, oid))
        return order


def finish(order, status, receipt, *, follow=0, checked=False):
    with db(True) as c:
        now = time.time()
        expected = order["status"] if checked else "sending"
        n = c.execute("UPDATE orders SET status=?,updated=?,receipt=?,follow_at=?,checks=checks+? "
                      "WHERE id=? AND status=? AND checks=?",
                      (status, now, dump(receipt), now + follow if follow else 0, int(checked),
                       order["id"], expected, order["checks"])).rowcount
        if not n:
            raise ServiceError(409, "回执已由另一请求更新，请刷新")
    return get(order["id"], order["kind"], order["scope"])


def due():
    now = time.time()
    if not (mysql_store.enabled() or _path().exists()):
        return []
    with db(True) as c:
        c.execute("DELETE FROM assets WHERE expires<?", (now,))
        c.execute("UPDATE orders SET status='uncertain',updated=? WHERE status='sending' AND updated<?",
                  (now, now - 900))
        rows = c.execute("SELECT * FROM orders WHERE follow_at>0 AND follow_at<=? ORDER BY follow_at LIMIT 8",
                         (now,)).fetchall()
    return [unpack(r) for r in rows]
