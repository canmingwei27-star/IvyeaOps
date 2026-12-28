"""JSON documents on the shared MySQL instance, isolated by application database."""

from __future__ import annotations

from contextlib import closing
import json
import os
import threading
import time
from copy import deepcopy

from app.core import mysql_store

_read_cache = {}
_cache_lock = threading.Lock()
_cache_seconds = 2.0


def enabled():
    return mysql_store.enabled() or os.getenv("WEB1_MYSQL_SETTINGS") == "1"


def _seed(cur, key, load_seed):
    from pymysql.err import ProgrammingError

    lookup = "SELECT 1 FROM web1_kv WHERE document_key=%s"
    try:
        cur.execute(lookup, (key,))
    except ProgrammingError as exc:
        if exc.args[0] != 1146:
            raise
        cur.execute(
            "CREATE TABLE IF NOT EXISTS web1_kv ("
            "document_key VARBINARY(191) PRIMARY KEY, document JSON NOT NULL) ENGINE=InnoDB"
        )
        cur.execute(lookup, (key,))
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO web1_kv (document_key,document) VALUES (%s,%s) "
            "ON DUPLICATE KEY UPDATE document_key=document_key",
            (key, json.dumps(load_seed(), ensure_ascii=False)),
        )


def read(key, load_seed):
    with _cache_lock:
        cached = _read_cache.get(key)
        if cached and time.monotonic() - cached[0] < _cache_seconds:
            return deepcopy(cached[1])
    with closing(mysql_store.connect()) as conn, conn.cursor() as cur:
        _seed(cur, key, load_seed)
        cur.execute("SELECT document FROM web1_kv WHERE document_key=%s", (key,))
        document = json.loads(cur.fetchone()[0])
        conn.commit()
        with _cache_lock:
            _read_cache[key] = (time.monotonic(), deepcopy(document))
        return document


def update(key, load_seed, change):
    with closing(mysql_store.connect()) as conn, conn.cursor() as cur:
        _seed(cur, key, load_seed)
        cur.execute("SELECT document FROM web1_kv WHERE document_key=%s FOR UPDATE", (key,))
        document, result = change(json.loads(cur.fetchone()[0]))
        cur.execute(
            "UPDATE web1_kv SET document=%s WHERE document_key=%s",
            (json.dumps(document, ensure_ascii=False), key),
        )
        conn.commit()
        with _cache_lock:
            _read_cache.pop(key, None)
        return result
