"""Per-user research reports on MySQL."""
import json

from app.core import mysql_store
from app.core.security import ADMIN_ID, current_user


def _owner():
    user = current_user.get()
    if not user or user.get("role") == "admin" or user.get("id") in (None, ADMIN_ID):
        return "admin"
    return f"user:{user['id']}"


def init_db():
    with mysql_store.transaction() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS research_history (
                owner_id VARCHAR(96) NOT NULL,
                category VARCHAR(32) NOT NULL,
                id VARCHAR(255) NOT NULL,
                ts BIGINT NOT NULL,
                document JSON NOT NULL,
                PRIMARY KEY (owner_id, category, id),
                INDEX recent (owner_id, category, ts DESC, id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_bin
        """)


def save(category, item, maximum):
    owner = _owner()
    with mysql_store.transaction() as conn:
        conn.execute(
            "REPLACE INTO research_history (owner_id,category,id,ts,document) VALUES (?,?,?,?,?)",
            (owner, category, item["id"], item["ts"], json.dumps(item, ensure_ascii=False)),
        )
        expired = conn.execute(
            "SELECT id FROM research_history WHERE owner_id=? AND category=?"
            " ORDER BY ts DESC,id LIMIT 18446744073709551615 OFFSET ? FOR UPDATE",
            (owner, category, maximum),
        ).fetchall()
        if expired:
            conn.executemany(
                "DELETE FROM research_history WHERE owner_id=? AND category=? AND id=?",
                [(owner, category, row["id"]) for row in expired],
            )
    return item["id"]


def recent(category, maximum):
    with mysql_store.transaction() as conn:
        rows = conn.execute(
            "SELECT document FROM research_history WHERE owner_id=? AND category=?"
            " ORDER BY ts DESC,id LIMIT ?", (_owner(), category, maximum),
        ).fetchall()
    return [json.loads(row["document"]) for row in rows]


def delete(category, entry_id=None):
    with mysql_store.transaction() as conn:
        if entry_id is None:
            conn.execute("DELETE FROM research_history WHERE owner_id=? AND category=?", (_owner(), category))
        else:
            conn.execute("DELETE FROM research_history WHERE owner_id=? AND category=? AND id=?",
                         (_owner(), category, entry_id))
    return {"ok": True}
