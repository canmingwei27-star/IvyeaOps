"""JSON documents on the shared MySQL instance, isolated by application database."""

from __future__ import annotations

from contextlib import closing
import json
import os


def enabled():
    return os.getenv("WEB1_MYSQL_SETTINGS") == "1"


def _connect():
    import pymysql

    return pymysql.connect(
        host=os.environ["DB_HOST"],
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"],
        charset="utf8mb4",
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
    )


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
    with closing(_connect()) as conn, conn.cursor() as cur:
        _seed(cur, key, load_seed)
        cur.execute("SELECT document FROM web1_kv WHERE document_key=%s", (key,))
        document = json.loads(cur.fetchone()[0])
        conn.commit()
        return document


def update(key, load_seed, change):
    with closing(_connect()) as conn, conn.cursor() as cur:
        _seed(cur, key, load_seed)
        cur.execute("SELECT document FROM web1_kv WHERE document_key=%s FOR UPDATE", (key,))
        document, result = change(json.loads(cur.fetchone()[0]))
        cur.execute(
            "UPDATE web1_kv SET document=%s WHERE document_key=%s",
            (json.dumps(document, ensure_ascii=False), key),
        )
        conn.commit()
        return result
